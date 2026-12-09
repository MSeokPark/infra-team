# 사내 Harbor 컨테이너 레지스트리 설계

> 상태: 초안(plan, standard 자체 검토, 승인 아님). "기본값-확인" 표시는 사용자 환경에 맞춰 확인할 값입니다.

## 1. 요약

- 목적: 사내 전용 컨테이너 이미지 레지스트리. 이미지 저장·배포, 외부 이미지 프록시 캐시, 취약점 스캔, 서명 검증을 한 곳에서 제공.
- 구성: Harbor 오픈소스 최신 지원 minor를 기존 사내 Kubernetes 1.32 이상 클러스터에 공식 Helm 차트(goharbor/harbor-helm)로 설치하고 Argo CD로 관리.
- 상태 저장소는 Harbor 밖에 둔다: PostgreSQL 16 HA(CloudNativePG 3 인스턴스, 동기 복제본 1), Redis Sentinel 3노드, 이미지 blob은 S3 호환 오브젝트 스토리지.
- 가정 규모(기본값-확인): 개발자 약 200명, 프로젝트 약 50개, 이미지 2 TB, 월 100 GB 증가, 배포 피크 100 pulls/s.

| 구성요소 | 이 규모의 크기(기본값-확인) | 상향 기준 |
|---|---|---|
| core | 2 replicas, 1 vCPU/2 GiB | API p95 1초 초과 지속 시 4 replicas |
| registry | HPA 2-6, 1 vCPU/2 GiB | 피크 200 pulls/s 초과 또는 CPU 70% |
| portal | 2 replicas, 0.25 vCPU/256 MiB | 거의 고정 |
| jobservice | 2 replicas, 1 vCPU/1 GiB | 복제·스캔 큐 적체 30분 이상 |
| trivy | 2 replicas, 1 vCPU/2 GiB, DB 캐시 PVC 5 GiB | 스캔 대기 1시간 초과 |
| PostgreSQL | 3 인스턴스, 2 vCPU/4 GiB, 50 GiB | DB 20 GiB 초과 또는 연결 수 70% |
| Redis | Sentinel 3노드, 1 GiB | 메모리 70% |
| 오브젝트 스토리지 | 사용 가능 용량 6 TB(2년 + 여유) | 사용률 70% |
| ingress-nginx | 3 replicas 이상 | 피크 대역폭이 노드 NIC 50% 초과 |

## 2. 가정 및 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 배포 위치 | 기존 사내 Kubernetes 클러스터 | VM이면 docker-compose 설치 + 외부 LB, VM 2대 |
| 규모 | 위 요약의 가정 규모 | 크기 표 재산정 |
| 가용성 목표(가정 R1) | 월 99.9%, zone 하나 손실 허용 | 99.99%면 2사이트 active-active 검토 |
| DR 목표(가정 R2) | RPO DB 15분, blob 1시간, RTO 4시간 | 더 짧으면 동기 복제 스토리지 필요 |
| 인증 | 사내 IdP(Keycloak 또는 AD FS) OIDC | LDAP만 있으면 LDAP 인증으로 변경 |
| 서명 키 | KMS 보관 Cosign 키 | keyless면 사내 Fulcio/Rekor 필요 |
| DR 전환 | 같은 FQDN, DNS TTL 60s 수동 전환 | GSLB가 있으면 헬스체크 자동 전환 |
| 업그레이드 쓰기 중단 | 30분 이내 maintenance window | 무중단이 필요하면 DR Harbor로 전환 후 업그레이드 |
| 감사 로그 보존 | SIEM 1년 | 규제 요구에 맞춰 조정 |
| egress 프록시 포트 | 3128 | 사내 프록시 값으로 변경 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 시점 |
|---|---|---|---|
| 레지스트리 제품 | Harbor 오픈소스(유료 에디션 없음, 전 기능 포함) | 클라우드 관리형 레지스트리(ECR/ACR) | 워크로드가 한 클라우드로 모두 이전할 때 |
| 설치 방식 | Helm 차트 + Argo CD, 차트와 이미지 버전 고정 | docker-compose 설치 | Kubernetes가 없을 때 |
| blob 저장소 | S3 호환 오브젝트 스토리지(MinIO 또는 Ceph RGW), zone 분산 erasure coding | PVC(RWX 파일 스토리지) | 오브젝트 스토리지가 없고 1 TB 이하일 때 |
| 메타데이터 DB | 외부 PostgreSQL 16 HA(CloudNativePG) | 차트 내장 PostgreSQL | 내장 DB는 단일 인스턴스라 PoC에서만 |
| blob 전달 | storage redirect 끔(모든 blob이 Harbor 경유) | redirect 켬(클라이언트가 S3에서 직접 수신) | 모든 노드가 S3에 직접 닿고 ingress 대역폭이 병목일 때 |
| 설정 관리 | 프로젝트·OIDC·정책·robot 계정은 Terraform harbor provider로 코드화 | UI 수동 설정 | 없음(DR 재구성에 필요) |

## 4. 토폴로지와 흐름

- 네임스페이스 harbor, 모든 Deployment에 PodDisruptionBudget minAvailable 1, zone 기준 topologySpreadConstraints.
- 노출: 내부 전용 HTTPS, harbor.corp.internal, 사내 CA 서명 인증서를 cert-manager가 발급. 인터넷에 노출하지 않음.
- ingress 설정: proxy-body-size 0, proxy-read-timeout 900s, proxy-request-buffering off.
- harbor 네임스페이스에 NetworkPolicy default-deny(ingress·egress)를 적용하고 아래 흐름만 허용.

| 출발 | 도착 | 포트 | 용도 |
|---|---|---|---|
| 사내망·클러스터 노드 | ingress-nginx | 443 | push·pull, UI |
| ingress-nginx | core/portal/registry | 8080 | 역방향 프록시 |
| harbor 네임스페이스 내부 Pod 간 | core·jobservice·registry·trivy | 8080, 8443 | 컴포넌트 상호 호출 |
| core, jobservice, registry | PostgreSQL | 5432 | 메타데이터 |
| core, jobservice, registry | Redis | 6379, 26379 | 캐시·작업 큐·Sentinel |
| registry, core | 오브젝트 스토리지 | 443 | blob |
| core | 사내 IdP | 443 | OIDC |
| core, jobservice, trivy | 사내 egress 프록시 | 3128 | proxy cache, Trivy DB 갱신 |
| jobservice | DR Harbor | 443 | 복제 |
| 전 Pod | CoreDNS | 53 TCP/UDP | DNS |
| Prometheus | core/registry/jobservice exporter | 8001 | 메트릭 |
| core | SIEM syslog | 6514 TLS | 감사 로그 |

- egress 프록시는 harbor-helm proxy.httpProxy/httpsProxy로 지정하고, proxy.noProxy에 .svc, .cluster.local, Pod/Service CIDR, PostgreSQL·Redis·S3 호스트를 넣는다.
- DR 사이트는 같은 FQDN과 같은 사내 CA를 쓰고, 전환은 DNS 레코드 변경(TTL 60s)으로 한다.

## 5. 보안과 접근

- 사용자 인증은 OIDC, IdP 그룹을 프로젝트 역할(Developer, Maintainer, Guest)에 매핑. 시스템 관리자 권한은 플랫폼팀 그룹만.
- 로컬 admin은 break-glass 전용, 비밀번호는 Vault 보관, 로그인 시 SIEM 즉시 경보.
- CI는 프로젝트별 push 전용 robot 계정, 만료 30일. 클러스터는 프로젝트별 pull 전용 robot 계정, 만료 90일. 모두 Vault에서 자동 회전.
- 모든 secret(harborAdminPassword, OIDC client secret, DB/Redis/S3 자격증명, core·jobservice·registry secretKey)은 External Secrets와 Vault로 주입하고 차트의 existingSecret으로 참조. Git에는 평문 secret을 두지 않음.
- 공급망: 외부 이미지는 proxy-cache 프로젝트(docker.io, ghcr.io, quay.io)로만 받고 클러스터의 외부 레지스트리 직접 pull은 막음. push 시 Trivy 스캔, 릴리스 프로젝트는 tag immutability와 Critical CVE 이미지 pull 차단.
- 운영 클러스터에서 쓰는 외부 이미지는 스캔 후 curated 프로젝트로 복사하고 사내 키로 서명한다.
- 실행 시점 집행: 클러스터 admission에서 Kyverno(또는 sigstore policy-controller)가 Cosign 서명 검증과 digest 고정을 강제. Harbor 정책만으로는 클러스터를 보호하지 못하므로 집행 지점은 admission이다.
- 감사 로그는 audit_log_forward_endpoint로 SIEM에 전송.

## 6. Day-2 운영

**업그레이드와 롤백**

1. DR Harbor에 먼저 적용하고 1일 관찰.
2. 한 번에 minor 하나씩만 올린다(건너뛰지 않음).
3. 업그레이드 직전 CloudNativePG on-demand backup을 만들고 복원 가능 여부 확인.
4. core·jobservice replicas 0으로 내려 쓰기 중단 후 새 차트 적용, core가 DB schema migration 수행.
5. 롤백: schema migration은 단방향이므로 Helm rollback만 하지 않는다. 직전 백업으로 PITR 복원 후 이전 차트 버전 재적용.

- jobservice.jobLoggers는 database로 설정해 jobservice 로그 PVC를 쓰지 않는다.
- Argo CD sync wave: 0 CRD·operator, 1 PostgreSQL·Redis·Certificate·bucket, 2 Harbor, 3 Terraform 설정.

**백업과 복구**

- PostgreSQL: CloudNativePG 연속 WAL 아카이브 + 일일 base backup, 보존 14일(기본값-확인). WAL 아카이브는 DR 사이트 오브젝트 스토리지에 저장.
- 오브젝트 스토리지: bucket versioning, noncurrent version 보존 21일(PITR 기간 + 7일), DR 사이트로 bucket replication.
- Harbor replication: 릴리스 프로젝트를 DR Harbor로 이벤트 기반 push 복제. 사용자·robot·정책은 복제되지 않으므로 Terraform으로 DR에도 같은 설정을 적용.
- GC: 주 1회 비업무 시간, 복구 작업 중에는 GC 스케줄을 중지. Retention: 개발 프로젝트는 최근 20개 tag 유지(기본값-확인).
- 관측: Harbor exporter 메트릭을 Prometheus/Grafana로, 가용성 SLO 99.9% 경보는 플랫폼팀 on-call로.

## 7. 장애와 테스트

| 이벤트 | 결과 | 손실과 시간 | 테스트 | 통과 기준 |
|---|---|---|---|---|
| core/registry Pod 1개 종료 | 나머지 replica가 처리 | 손실 없음, 수초 | Pod 삭제 중 pull 반복 | pull 실패 0건 |
| 노드 1대 손실 | PDB·분산으로 유지 | 손실 없음, 1분 이내 | 노드 drain | push/pull 성공 |
| zone 1개 손실 | 나머지 zone의 replica·PG·EC로 계속 | 손실 없음, 5분 이내 | zone 격리 훈련 | 서비스 유지 |
| PostgreSQL primary 장애 | CloudNativePG 자동 failover | 커밋 손실 없음, 1분 이내 | primary Pod 삭제 | 쓰기 재개 60초 이내 |
| 업그레이드 실패 | PITR 복원 + 이전 차트 | 쓰기 중단 중이라 손실 없음, 30분 | 스테이징 롤백 리허설 | 이전 버전 기동, pull 성공 |
| 주 사이트 손실 | DNS를 DR Harbor로 전환 | blob 최대 1시간, 4시간 이내 | 분기별 DR drill | RPO/RTO 충족, 기록 보관 |
| 필수 구성 및 버전 호환성 (G01) | - | - | Harbor·차트·K8s·PG 16·Redis 버전 호환표와 지원 기간 확인 | 공식 문서 근거 기록 |
| 데이터 유실 방지 및 복구 가능성 (G03) | - | - | 스테이징에 백업으로 DB+bucket 복원 | 샘플 이미지 digest 일치 |
| 핵심 기술 주장별 근거 (G07) | - | - | 100 pulls/s 부하 테스트(redirect 끔) | p95 pull 지연 기준 충족, ingress 포화 없음 |
| 외부 시스템 변경 및 승인 이력 (G08) | - | - | IdP client, DNS, 방화벽, egress 프록시, bucket 변경 요청 | 변경 승인 번호 기록 |

## 8. 구축 순서

| 단계 | 작업 | 완료 기준 |
|---|---|---|
| 1 | bucket, PostgreSQL, Redis, DNS, 인증서 준비 | harbor 네임스페이스에서 각 엔드포인트 연결 성공 |
| 2 | Vault·External Secrets로 secret 등록 | Git에 평문 secret 없음 |
| 3 | Helm 차트를 Argo CD로 배포 | 모든 Pod Ready, OIDC 로그인 성공 |
| 4 | NetworkPolicy default-deny 적용 | 허용 흐름만 통과, push/pull 성공 |
| 5 | Terraform으로 프로젝트·robot·proxy cache·정책 적용 | plan diff 없음 |
| 6 | admission 정책(Cosign 검증) audit 모드 후 enforce | 서명 없는 이미지 거부 |
| 7 | DR Harbor 구축과 복제 | 복제 이미지 digest 일치 |
| 8 | 7장의 부하·장애·복구 테스트 | 통과 기준 충족 |
| 9 | 팀별 점진 전환 | 기존 레지스트리 pull 0건 |

## 9. 사용자가 정할 사항

1. 기존 Kubernetes 클러스터에 올릴지, 전용 VM으로 갈지.
2. 가용성·DR 목표(RPO/RTO)와 계획 정지를 가용성 목표에서 제외할지.
3. 서명 키를 KMS 키로 할지 keyless로 할지.
4. DR 전환을 DNS 수동으로 할지 GSLB로 할지.
5. 가정 규모(개발자 수, 이미지 용량, 피크 pull)가 맞는지.
