# 사내 시크릿 관리: HashiCorp Vault 설계

작성일 2026-12-09 · 모드 plan · 깊이 standard · 프로파일 default

## 1. 요약

사내 서비스 30~50개, 환경 3개(dev<path>), 200 req<path> 미만을 가정하고(확인 필요), 기존 Kubernetes 클러스터 위에 Vault Community Edition 3노드 클러스터(Integrated Storage, Raft)를 올린다. 워크로드는 Kubernetes auth, 사람은 사내 IdP OIDC, CI는 JWT로 인증하고, 앱에는 Vault Secrets Operator(VSO)로 시크릿을 전달한다. 설정과 정책은 Terraform과 GitOps로 관리한다.

| 항목 | 기본 크기 (확인 필요) | 상향 기준 |
|---|---|---|
| Vault Pod | 3개, 각 2 vCPU / 4 GiB, request=limit | p99 응답 100ms 초과 또는 CPU 70% 지속 → 4 vCPU / 8 GiB |
| Raft PVC | 각 20 GiB SSD (zonal) | 사용률 60% 초과 → 50 GiB |
| 클러스터 | 3 voter | 2노드 동시 손실을 견뎌야 하거나 zone에 노드가 하나뿐 → 5 voter |
| 배치 | 공유 K8s 클러스터의 전용 node pool | 서비스 150개 초과 또는 클러스터 장애 범위 분리 요구 → Vault 전용 클러스터 |

## 2. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 실행 환경 | 퍼블릭 클라우드 관리형 K8s, zone 3개 | 온프레미스면 auto-unseal을 별도 Transit Vault로 변경 |
| Unseal | 클라우드 KMS auto-unseal | HSM 필수면 Enterprise 필요 (CE에는 HSM seal 없음) |
| 에디션 | Vault Community Edition 1.x.y 패치 버전 고정 (BSL) | 네임스페이스·DR 복제·HSM이 필요하면 Enterprise |
| SLO | 가용성 99.9%, RPO 1시간, RTO 1시간 | 더 엄격하면 snapshot 주기 단축, 전용 클러스터 |
| K8s | 지원 중인 버전, CNI가 egress NetworkPolicy 지원 | 미지원이면 노드 방화벽·보안그룹으로 egress 제어 |
| DB | PostgreSQL·MySQL 동적 자격증명 | 해당 DB가 없으면 KV v2만 사용 |
| 운영 | on-call은 플랫폼팀 | 담당 팀에 맞춰 알림 경로 변경 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 때 |
|---|---|---|---|
| 배포 | 공식 vault Helm chart, StatefulSet, 3 voter Raft, 3개 zone에 1개씩 | VM 위 설치 | K8s 장애와 Vault 장애를 분리해야 할 때 |
| 저장소 | Integrated Storage(Raft) | Consul 백엔드 | 없음 (운영 부담만 추가) |
| Unseal | 클라우드 KMS auto-unseal, 키 삭제 보호와 다중 리전 복제 | Shamir 수동 unseal | KMS도 Transit Vault도 쓸 수 없을 때 |
| 앱 전달 | VSO로 K8s Secret 동기화 | Agent Injector | prod 고민감 시크릿은 Agent Injector로 K8s Secret 없이 파일 주입 |
| 시크릿 엔진 | KV v2(팀<path> 경로), DB 동적 자격증명, PKI는 2단계 | 정적 DB 계정만 KV에 보관 | 레거시 앱이 자격증명 교체 후 재연결을 못 할 때 |
| 설정 관리 | Terraform vault provider + GitOps, 정기 drift 검사 | 수동 CLI | 없음 |

## 4. 토폴로지와 흐름

- 네임스페이스 vault, 전용 node pool, podAntiAffinity로 zone당 1개, PDB maxUnavailable=1.
- 리스너 8200(API, TLS), 8201(Raft·요청 포워딩, TLS, Pod 간만).
- 내부 LB는 TLS passthrough로 vault-active Service를 가리키고 health check는 <path> 사용.
- TLS 인증서 SAN: vault-0~2.vault-internal, vault-active.vault.svc, vault.vault.svc, 내부 LB FQDN.
- Raft retry_join은 headless DNS(vault-internal) 사용, autopilot cleanup_dead_servers=true, min_quorum=3.
- KMS와 object storage는 private endpoint로 접근. 외부 공개 endpoint 없음.

vault 네임스페이스 NetworkPolicy default-deny ingress<path> 허용 목록:

| 방향 | 상대 | 포트 |
|---|---|---|
| ingress | 앱 네임스페이스, VSO, 내부 LB, 모니터링(<path>) | 8200<path> |
| ingress | vault Pod 간 | 8201<path> |
| egress | kube-dns | 53<path> 53<path> |
| egress | K8s API (TokenReview) | 443<path> |
| egress | KMS, IdP, object storage | 443<path> |
| egress | DB | 5432<path> 3306<path> |
| egress | 로그 수신기 (socket audit) | 환경별 확인 |

## 5. 보안과 접근

- root token은 Terraform bootstrap 직후 revoke, 이후 generate-root로만 재발급하고 감사 알림.
- recovery key 5개 중 3개 threshold, PGP로 암호화해 관리자 5명이 오프라인 분산 보관.
- 사람: OIDC, IdP 그룹→정책 매핑, 토큰 TTL 8시간.
- 워크로드: Kubernetes auth role마다 bound_service_account_names와 namespaces 지정, 와일드카드 금지, 토큰 TTL 1시간.
- CI: JWT auth, bound_claims로 repo·ref=main·environment 제한, TTL 15분. Terraform 정책은 sys<path> sys<path> 거부, state는 암호화된 원격 저장소.
- 정책 경로: kv/<env>/<team>/<service><path> 서비스는 자기 경로 read만.
- VSO가 만드는 K8s Secret 보호: etcd encryption at rest, 앱 네임스페이스의 secrets get 권한 최소화.
- audit device 2개(file + socket)로 한쪽 장애에도 요청 처리를 유지. 정책·인증 설정 변경과 root 발급 시 알림.
- 공급망: Helm chart 버전과 image digest 고정, HashiCorp 서명 검증.
- DB 동적 자격증명 TTL 4시간, max TTL 24시간, VSO가 TTL의 2<path> 지점에서 갱신.

## 6. Day-2 운영

업그레이드 (Raft 데이터는 이전 버전으로 되돌릴 수 없으므로 롤백은 snapshot 복원):

1. 릴리스 노트와 K8s·chart 호환을 확인하고 stg에서 먼저 수행.
2. 변경 창 동안 정책·시크릿 쓰기 동결, 직전 vault operator raft snapshot save.
3. updateStrategy OnDelete, standby Pod부터 하나씩 교체, 마지막에 leader step-down 후 교체.
4. 롤백: 이전 버전 이미지로 되돌리고 직전 snapshot을 restore.

VSO 업그레이드는 CRD를 chart보다 먼저 적용한다.

백업과 복원:

- Raft snapshot 1시간마다, 다른 리전 버킷, versioning과 object lock 30일 보존.
- 분기마다 별도 클러스터에 복원 훈련, 소요 시간 기록.
- 복구 순서 runbook: K8s 복구 → Vault 설치 → snapshot restore → KMS unseal 확인 → VSO 재동기화.
- 가용성 SLO 99.9%, sealed 상태·leader 부재·audit 실패·인증서 만료 30일 전 알림.

## 7. 장애와 시험

| 사건 | 결과 | 손실·시간 | 시험과 통과 기준 |
|---|---|---|---|
| Pod 1개 또는 zone 1개 손실 | 2<path> quorum 유지, LB가 새 active로 전환 | 손실 없음, 수십 초 | leader Pod 삭제 → 30초 내 쓰기 성공 |
| KMS 장애 중 Pod 1개 재시작 | 해당 Pod sealed, 나머지 2개로 서비스 | 손실 없음 | KMS 권한 차단 후 1개 재시작 → sealed 알림, 서비스 지속 |
| Vault 전체 중단 | 앱은 동기화된 K8s Secret으로 계속, 동적 자격증명은 TTL까지 유효 | 최대 4시간 버팀 | 30분 중단 훈련 → 앱 오류 없음 |
| Raft 데이터 손상 | snapshot 복원 | 최대 1시간 쓰기 손실, 1시간 내 복구 | 데이터 유실 방지 및 복구 (G03): 분기 복원 훈련에서 샘플 키 일치, 60분 내 완료 |
| 버전 호환성 (G01) | — | — | stg에서 K8s·chart·Vault·VSO 조합 설치와 업그레이드 성공 |
| 핵심 기술 주장 근거 (G07) | — | — | HSM seal 에디션 제한, Raft 다운그레이드 불가를 공식 문서로 확인 |
| 외부 변경 승인 이력 (G08) | — | — | 정책 변경 PR 승인과 audit log가 1:1로 대응 |

## 8. 구축 순서

| 단계 | 완료 기준 |
|---|---|
| 1. KMS 키·버킷·private endpoint·DNS 준비 | 키 삭제 보호 활성, 버킷 object lock 확인 |
| 2. TLS 인증서 발급 | SAN 목록 전부 포함 |
| 3. NetworkPolicy 적용 후 Helm 설치 | 허용한 흐름만 통과 |
| 4. init, recovery key 분산, Terraform bootstrap, root token revoke | root token 조회 불가 |
| 5. auth·정책·audit device를 Terraform으로 적용 | plan diff 0 |
| 6. VSO 설치, dev 서비스 2개 파일럿 | 시크릿 교체가 Pod에 반영 |
| 7. 백업·모니터링 구성, 복원 훈련 1회 | 7절 시험 통과 |
| 8. stg→prod 순서로 서비스 이전, 평문 시크릿 제거 | 저장소 스캔에서 평문 0건 |
