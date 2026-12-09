# RabbitMQ 서비스 간 비동기 메시징 설계

> 상태: 초안. "(기본값)"으로 표시한 값은 환경에 맞춰 확인이 필요하다.

## 1. 요약

- 목적: 내부 서비스 간 이벤트·작업을 비동기로 전달하기 위해 RabbitMQ를 처음 도입한다.
- 가정 규모(기본값): 서비스 약 10개, 피크 2,000 msg/s, 메시지 평균 8 KB·최대 128 KB, 큐 전체 백로그 합계 상한 120 GiB.
- 구성: RabbitMQ 4.1.x 3노드 클러스터를 기존 Kubernetes에 RabbitMQ Cluster Operator로 배포, quorum queue 전용, 노드당 PVC 300 GiB SSD.
- 전달 보장: at-least-once. 송신은 outbox + publisher confirms, 수신은 manual ack + 멱등 처리.
- 상향 기준: 지속 10,000 msg/s 초과, 백로그 120 GiB 초과, 이벤트 재생(replay) 요구가 생기면 5노드 증설 또는 Streams/Kafka를 검토한다.

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 배포 위치 | 기존 Kubernetes, 워커 노드가 3개 zone에 분산 | zone이 1개면 zone 장애 시 전체 중단. VM 3대나 매니지드 broker 검토 |
| 메시지 크기·백로그 | 평균 8 KB, 큐 합산 상한 120 GiB | PVC 크기와 큐별 x-max-length-bytes 재산정 |
| 가용성 목표(가정) | 월 publish 성공률 99.9%, zone 1개 장애 허용 | 더 높으면 다중 클러스터 필요 |
| RPO/RTO(가정) | 업무 이벤트 RPO 0(outbox 기준), 클러스터 전체 유실 시 RTO 2시간 | 더 짧으면 상시 대기 클러스터 + Shovel 필요 |
| CNI | NetworkPolicy를 강제하는 CNI(Calico, Cilium 등) | 미지원이면 네트워크 격리 수단을 다시 설계 |
| 관리자 인증 | 사내 OIDC IdP 사용 가능 | 불가하면 개인별 관리자 계정 + Vault 보관 |
| Secret 관리 | External Secrets + Vault | 없으면 K8s Secret + RBAC 제한, 수동 rotation |
| 노드 간 TLS | 미적용(클러스터 내부, NetworkPolicy로 제한) | 전 구간 암호화 규정이 있으면 inter-node TLS 활성화 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 전환 시점 |
|---|---|---|---|
| 브로커 | RabbitMQ 4.1.x | Kafka | 이벤트 재생, 장기 보관, 수만 msg/s 이상이 필요할 때 |
| 운영 형태 | 자체 운영(Cluster Operator) | 매니지드 broker | on-call을 둘 운영 인력이 없을 때 |
| 큐 타입 | quorum queue(복제 3) 전용 | classic queue(4.0에서 미러링 제거), Streams | 재생이나 대량 팬아웃이 필요하면 Streams |
| 토폴로지 | 도메인별 topic exchange, 소비 서비스별 queue | 서비스별 direct exchange | 라우팅이 1:1뿐일 때 |
| 실패 처리 | DLX → 지연 retry queue → parking-lot queue | 즉시 requeue | 없음(무한 재시도 루프 방지) |
| 설정 관리 | Messaging Topology Operator CR을 Git 단일 source로 사용 | 관리 UI에서 수동 변경 | 없음(UI 변경 금지) |

## 4. 토폴로지와 흐름

- 네임스페이스 `rabbitmq`: RabbitmqCluster replicas 3, zone 기준 pod anti-affinity, PDB maxUnavailable=1.
- 리소스(기본값): 노드당 CPU 2, 메모리 requests=limits 8Gi, memory high watermark 0.6, disk_free_limit 10 GiB.
- 스토리지(기본값): PVC 300 GiB, zonal SSD StorageClass, allowVolumeExpansion=true, local PV 사용 금지.
- vhost: 환경별 1개(예: `prod`).
- exchange `<domain>.events`(topic) → queue `<consumer>.<domain>`(quorum, 큐별 x-max-length-bytes를 할당해 합계 120 GiB 이하, overflow=reject-publish).
- 실패 경로: DLX `<consumer>.dlx` → retry queue(TTL 10초, 1분, 10분) → 3회 초과 시 parking-lot queue.

| 흐름 | 출발 | 도착 포트 |
|---|---|---|
| 서비스 → 브로커 | label `rabbitmq-client=true`인 namespace | 5671 AMQPS |
| 노드 간 클러스터링 | rabbitmq pod ↔ pod | 4369, 25672, 35672-35682 |
| 메트릭 | monitoring namespace의 Prometheus | 15692 |
| 관리 UI·API | admin ingress controller, Topology Operator | 15671 |
| DNS | rabbitmq pod → kube-dns | 53 UDP/TCP |
| OIDC 토큰 검증 | rabbitmq pod → IdP(JWKS) | 443 |
| Operator | operator → Kubernetes API server | 443 |

- 평문 5672는 `disableNonTLSListeners: true`로 닫는다.
- `rabbitmq` namespace에 ingress/egress default-deny를 적용하고 위 표의 흐름만 허용한다. 로그 수집 에이전트 흐름은 기존 로깅 구성에 맞춰 추가한다.
- 외부(클러스터 밖) 노출은 없다. 관리 UI는 내부 admin ingress로만 연다.

## 5. 보안과 접근

- TLS: cert-manager 내부 CA가 서버 인증서를 발급하고, SAN에 service FQDN과 headless pod FQDN을 넣는다. CA 번들은 trust-manager로 각 서비스 namespace에 배포하고, 클라이언트는 서버 인증서와 호스트명 검증(verify_peer)을 반드시 켠다.
- 서비스 계정: 서비스마다 user 1개, 자기 vhost만 접근. producer는 configure `^$`, write `^<domain>\.events$`, read `^$`. consumer는 configure `^$`, write `^$`, read `^<consumer>\..*$`.
- exchange·queue 생성은 Topology Operator 전용 user만 한다.
- Operator가 만드는 default-user는 bootstrap 직후 Topology Operator 전용 user로 대체하고 비활성화한다. guest는 삭제한다.
- 관리 UI 로그인은 rabbitmq_auth_backend_oauth2(OIDC)로 하고, 운영자 그룹을 administrator, 개발자 그룹을 monitoring 태그에 매핑한다.
- 비밀번호는 Vault + External Secrets로 주입하고 90일마다 rotation한다. `rabbitmq` namespace의 Secret get 권한은 operator ServiceAccount와 플랫폼 관리자로 한정한다.
- 감사: rabbitmq_event_exchange의 user·permission·connection 이벤트와 broker 로그를 기존 로그 파이프라인으로 보내 1년 보관한다(기본값).

## 6. 클라이언트 연결 설정

| 항목 | 값 |
|---|---|
| 접속 주소 | `amqps://<cluster>.rabbitmq.svc:5671/prod` |
| heartbeat | 60초 |
| 재연결 | 지수 backoff 1초→30초, 재연결 후 토폴로지는 passive 확인만 |
| connection name | `<service>-<pod>` |
| producer | publisher confirms + mandatory, nack·5초 timeout이면 outbox에 남겨 재시도 |
| outbox | 발행 확인된 행은 7일 보존 후 삭제, 미발행 행은 보존 기간과 무관하게 삭제하지 않음 |
| consumer | manual ack, prefetch 20, 처리 실패 시 nack(requeue=false)로 DLX 이동 |
| 멱등 처리 | message_id 기반 처리 기록 테이블 7일 보존 |
| 메시지 속성 | message_id, type, correlation_id, content-type JSON, 스키마 버전 헤더 |
| 연결 수 | pod당 connection 1개, publish와 consume channel 분리 |

공통 클라이언트 모듈로 위 설정을 묶어 서비스마다 다르게 구현하지 않게 한다.

## 7. 운영

### 설치와 업그레이드
- 설치 순서(버전 고정): cert-manager → Cluster Operator → Messaging Topology Operator → RabbitmqCluster → Queue/Exchange/User/Permission CR. 버전 조합은 각 operator 릴리스 노트의 지원 범위로 확인한다.
- 업그레이드는 dev → stg → prod 순서, minor는 한 단계씩 올린다.
- 노드 down, quorum-critical, disk·memory 알람이 있으면 업그레이드를 시작하지 않는다.
- 업그레이드 전 definitions export와 stg 리허설을 한다. 새 feature flag는 7일 soak 후 활성화한다.
- 롤백: RabbitMQ는 다운그레이드를 지원하지 않는다. patch 실패는 roll-forward로 고친다. minor 업그레이드는 blue-green으로 한다: 새 클러스터를 옆에 만들고 Shovel로 큐를 옮기며, 문제가 생기면 클라이언트 주소를 기존 클러스터로 되돌린다.
- VolumeSnapshot 복원은 마지막 수단이다. 스냅샷 이후 기록된 메시지를 잃으며, 잃은 메시지는 outbox에서 재발행한다.

### 백업과 복원
- 토폴로지·계정: Git의 Topology CR이 원본이며, definitions export를 일 1회 보관한다.
- 메시지: 브로커 백업 대신 producer outbox 보존과 멱등 소비로 복구한다.
- 분기 1회 restore drill: 빈 클러스터 생성 → CR 적용 → outbox 재발행 → 누락 확인.

### 모니터링
- Prometheus(15692) + Grafana.
- 알림: queue depth와 가장 오래된 메시지 age, unacked 수, parking-lot 메시지 1건 이상, memory·disk alarm, quorum-critical queue, 노드 down, 인증서 만료 14일 전, outbox 미발행 행 수와 가장 오래된 행 age.
- 브로커 소유 팀과 on-call을 지정한다.

## 8. 장애와 시험

| 이벤트 | 결과 | 손실·시간 | 시험 | 통과 기준 |
|---|---|---|---|---|
| 노드(pod) 1개 장애 | 남은 2노드로 leader 재선출, 클라이언트 재연결 | 손실 없음, 수십 초 | pod 강제 삭제 | publish 성공률 99.9% 유지, confirm 받은 메시지 누락 0 |
| zone 1개 장애 | 위와 같음 | 손실 없음, 1분 이내 | 한 zone 노드 cordon·drain | 위와 같음 |
| consumer 장기 장애 | 큐 적재, 상한 도달 시 publish nack, outbox 적체 | 손실 없음, 해당 도메인만 지연 | consumer 중지 후 부하 | disk alarm 없이 nack, 복구 후 outbox 재전송 완료 |
| 디스크 부족 | disk alarm으로 전체 publish 차단 | 손실 없음, 지연 | disk_free_limit 근접 시험 | 5분 내 알림 |
| 클러스터 전체 유실 | 재구축 후 outbox 재발행 | RPO 0, RTO 2시간 | 분기 restore drill | 2시간 내 처리 재개 |
| 업그레이드 실패 | blue-green으로 기존 클러스터 복귀 | 손실 없음 | stg 리허설 | 30분 내 복귀 |
| 독성 메시지 | 3회 재시도 후 parking-lot | 손실 없음 | 잘못된 메시지 주입 | parking-lot 이동과 알림 |
| 필수 구성 및 버전 호환성 | - | - | Kubernetes, cert-manager, operator, RabbitMQ 4.1.x 조합을 릴리스 노트로 확인하고 stg에 설치 | 모든 CR Ready |
| 데이터 유실 방지 및 복구 가능성 | - | - | restore drill 결과 기록 | 재발행 후 누락 0 |
| 핵심 기술 주장별 근거 | - | - | 2,000 msg/s, 128 KB 혼합 부하 시험(PerfTest) | confirm p99 100 ms 이하(기본값) |
| 외부 시스템 변경 및 승인 이력 | - | - | NetworkPolicy, IdP client 등록, Vault 경로 변경 승인 기록 | 승인 티켓 존재 |

## 9. 구축 순서

| 단계 | 작업 | 완료 기준 |
|---|---|---|
| 1 | 2장 기본값 확정 | 질문 답변 반영 |
| 2 | stg에 cert-manager와 두 operator 설치 | CRD와 operator Ready |
| 3 | RabbitmqCluster, NetworkPolicy, TLS | 3노드 Running, 5672 닫힘, 허용 안 된 namespace 접속 실패 |
| 4 | OIDC, Vault, 감사 로그 | UI OIDC 로그인, default-user 비활성 |
| 5 | Topology CR을 Git으로 적용 | exchange, queue, DLX 생성 |
| 6 | 공통 클라이언트 모듈(outbox, confirms, 멱등) | 파일럿 서비스 1쌍 연동 |
| 7 | 8장 부하·장애 시험 | 통과 기준 충족 |
| 8 | prod 구축 후 파일럿 1쌍부터 순차 확대 | 2주 무장애 |
