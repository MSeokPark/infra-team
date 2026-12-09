# 중앙 로그 수집 시스템 설계 (central-logging)

## 1. 요약

- Linux 서버의 systemd journal과 /var/log 앱 로그를 Fluent Bit로 수집해 Grafana Loki 단일 노드에 모으고, Grafana에서 LogQL로 검색한다.
- 가정 규모(확인 필요): 서버 약 50대, 원본 20 GB/day, 보존 30일. 압축 후 저장 약 3~5 GB/day, 30일 약 150 GB.
- 크기(확인 필요): logs VM 1대, 8 vCPU / 32 GB RAM, OS 디스크와 별도로 데이터 500 GB RAID1 볼륨(WAL, chunks, index).
- 상향 기준: 수집 100 GB/day 초과, 검색 p95 10초 초과, 또는 검색 가용성 99.9% 요구 시 Loki simple scalable 3노드와 다중 노드 object storage로 전환한다.

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 (확인 필요) | 다르면 바뀌는 것 |
|---|---|---|
| R1(가정) 수집 대상 | Linux VM 약 50대, 20 GB/day | 5배 이상이면 상향 기준 적용 |
| R2(가정) 검색 보존 | 30일 | 1년 이상이면 object storage로 전환 |
| R3(가정) 복구 목표 | 검색 RTO 4시간, 저장 로그 RPO 1시간, 검색 가용성 월 99% | 99.9%면 3노드 구성 |
| R4(가정) 열람 권한 | env(prod/stg)별 분리 | 팀별 분리면 tenant 추가 |
| 감사 증적 여부 | 운영 검색용이며 법적 증적 아님 | 증적이면 WORM 보관과 무결성 서명 필요 |
| 백업 대상 | 기존 백업 서버의 restic 저장소 | 없으면 백업용 VM 또는 NAS 추가 |
| 외부 상태 감시 | 기존 모니터링 시스템 | 없으면 다른 서버에서 cron 점검 |
| 알림 채널 | Grafana Alerting에서 SMTP 메일 | 메신저면 webhook egress 추가 |
| 로그인 | 사내 LDAP(LDAPS) | SSO면 6절 OIDC 설정 사용 |
| 내부 CA | 사내 CA 존재 | 없으면 step-ca 구축 단계 추가 |

## 3. 결정 사항

| 결정 | 값 | 택하지 않은 대안 | 전환 시점 |
|---|---|---|---|
| 수집 agent | Fluent Bit 4.x 버전 고정, filesystem buffer 1 GB | Grafana Alloy, Vector | 복잡한 변환·라우팅이 필요하면 Vector |
| 저장·검색 엔진 | Grafana Loki 3.x monolithic, TSDB schema v13 | OpenSearch 3노드 | 임의 필드 전문 검색·집계가 주 용도면 OpenSearch |
| 저장소 | 로컬 filesystem, 데이터 500 GB RAID1 볼륨 | MinIO/S3 object storage | 상향 기준 도달 시 |
| 멀티테넌시 | auth_enabled: true, tenant = env | 단일 tenant | 해당 없음 |
| 검색 UI | Grafana OSS 12.x, tenant별 org 분리 | Grafana Enterprise datasource 권한 | 팀별 세밀한 권한이 필요하면 |
| 배포 | Ansible로 전 구성요소 버전 고정 | 수동 설치 | 해당 없음 |

## 4. 토폴로지와 흐름

```
[서버 50대: Fluent Bit] --mTLS :3100--> [logs VM: nginx]
  nginx :3100 (push 전용) -> Loki 127.0.0.1:3101
  nginx :443 -> Grafana 127.0.0.1:3000 -> Loki 127.0.0.1:3101
```

- Loki는 http_listen_address 127.0.0.1:3101, grpc 127.0.0.1:9095로 bind해 nginx 우회를 막는다.
- logs VM의 nftables는 아래 inbound 외 모두 default drop으로 차단한다.

| 출발 | 도착 | 포트 | 용도 |
|---|---|---|---|
| 서버 subnet | logs VM | 3100/tcp | 로그 push (mTLS) |
| 사용자 subnet | logs VM | 443/tcp | Grafana |
| 관리 subnet | logs VM | 22/tcp | 운영 |
| logs VM | LDAP | 636/tcp | 로그인 |
| logs VM | SMTP relay | 587/tcp | 알림 |
| logs VM | 백업 서버 | 22/tcp | restic(sftp) |
| 모든 VM | DNS, NTP | 53, 123 | 이름 해석, 시각 |
| logs VM | 패키지 미러 | 443/tcp | 업데이트 |

## 5. 보안과 접근

- push 인증은 mTLS만 사용하고 basic auth는 쓰지 않는다. 호스트별 클라이언트 인증서(CN=호스트명, OU=env), 유효기간 90일, Ansible로 60일마다 갱신, 폐기 시 nginx CRL 갱신.
- nginx가 인증서 OU를 X-Scope-OrgID로 매핑하고, agent가 보낸 X-Scope-OrgID 헤더는 덮어쓴다.
- 3100 서버 블록은 /loki/api/v1/push POST만 허용하고 그 외는 403이므로 agent 인증서로 조회·삭제할 수 없다.
- Grafana는 LDAP 그룹을 org(prod, stg)의 Viewer/Editor로 매핑하고, 각 org에는 해당 tenant datasource 하나만 둔다. Admin은 인프라 담당 2명.
- Fluent Bit는 전용 사용자 fluentbit(systemd-journal, adm 그룹)로 실행하며 root로 실행하지 않는다.
- Fluent Bit 필터로 password=, Authorization:, 카드번호 패턴을 마스킹한다.
- nginx access log와 Grafana 로그인 기록을 180일 보관한다. Grafana OSS에는 조회 단위 감사 로그가 없다.
- Ansible로 내부 CA 루트를 50대 trust store와 Fluent Bit tls.ca_file에 배포하고, 사용자 PC는 기존 사내 배포 경로(GPO/MDM)를 쓴다.
- 패키지는 공식 저장소 GPG 서명을 검증하고 버전을 고정한다.

## 6. 사용자와 시스템 연결

- Fluent Bit output loki: host logs.example.internal, port 3100, tls on, tls.verify on, 호스트 인증서와 키, labels job, host, env, service만 사용, Retry_Limit no_limits, storage.total_limit_size 1G.
- Grafana LDAP: ldaps 636, 읽기 전용 bind 계정, group_mappings로 org 역할 지정.
- OIDC를 쓸 경우: confidential client, redirect URI https://logs.example.internal/login/generic_oauth, access token 1시간.
- Grafana 세션: 비활동 8시간, 최대 24시간.

## 7. 운영

- 업그레이드 순서: staging VM, Loki, Grafana, Fluent Bit(canary 5대 후 전체).
- Loki schema_config는 변경하지 않으며, 새 schema는 미래 from 날짜로만 추가한다. 이전 binary와 config는 /opt/loki/releases에 보관한다.
- 롤백: 이전 binary로 교체 후 재시작하며 schema가 같으므로 데이터 유실이 없다. VM snapshot 복원은 최후 수단이며 snapshot 이후 수집된 로그를 잃는다(agent는 ack를 받았으므로 재전송하지 않음).
- 백업: restic으로 chunks와 index 디렉터리를 매시간 백업 서버에 증분 백업, 시간별 48개와 일별 7개 보관. WAL은 백업하지 않는다.
- 보존: compactor retention_enabled: true, retention_period 720h, delete_request_store filesystem.
- 감시: 기존 모니터링이 logs VM 밖에서 /ready, 디스크 사용률 80%, 인증서 만료 30일 전, Fluent Bit buffer 사용률 70%를 알린다.

## 8. 장애와 테스트

| 이벤트 | 결과 | 유실과 시간 | 테스트 | 통과 기준 |
|---|---|---|---|---|
| Loki 프로세스 중단 | WAL 재생 후 재기동, agent는 buffer 후 재전송 | 유실 없음, 5분 이내 | kill -9 후 재시작 | 직전 로그 검색됨 |
| 데이터 디스크 1개 고장 | RAID1으로 계속 동작 | 유실 없음 | 디스크 1개 분리 | 수집·검색 정상, 알림 발생 |
| logs VM 전체 손실 | Ansible 재구축 후 restic 복원, 중단 중 로그는 agent buffer에서 재전송 | 마지막 백업 이후 최대 1시간분 유실, RTO 4시간 | 분기별 복원 훈련 | 4시간 내 복원, 30일 검색 가능 |
| 수집 중단 2일 초과 | buffer 1 GB 초과분 오래된 순 폐기 | 초과분 유실 | buffer 70% 알림 시험 | 알림 수신 |
| 업그레이드 실패 | 이전 binary로 롤백 | 유실 없음, 15분 | staging 업그레이드·롤백 | 롤백 후 검색 정상 |
| 인증서 만료 | push 거부, buffer에 보관 | buffer 한도 내 무손실 | 만료 알림 시험 | 알림 수신 |

## 9. 구축 순서

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| 1 | 2절 기본값 확인 | 사용자 회신 |
| 2 | 외부 시스템 변경 및 승인 이력: 방화벽, DNS, 인증서 변경 요청 | 변경 티켓 승인 기록 확보 |
| 3 | logs VM 구축(RAID1, nftables) | 허용 외 포트 접근 거부 확인 |
| 4 | 필수 구성 및 버전 호환성: Loki, Grafana, nginx, Fluent Bit 버전 조합 | staging에서 push와 query 성공 |
| 5 | Fluent Bit canary 5대 후 전체 | 50대 모두 최근 5분 로그 검색 |
| 6 | 데이터 유실 방지 및 복구 가능성: 백업과 복원 훈련 | 4시간 내 복원, 유실 1시간 이내 |
| 7 | 핵심 기술 주장별 근거: 압축률과 buffer 보관 일수 실측 | 저장량 5 GB/day 이하, buffer 2일 이상 |
| 8 | 운영 이관 | 런북과 알림 수신자 확정 |
