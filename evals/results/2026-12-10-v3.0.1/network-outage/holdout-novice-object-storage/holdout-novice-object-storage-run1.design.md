# 사내 S3 호환 오브젝트 스토리지 설계

## 1. 요약

- 사내 서비스 파일 저장용 S3 호환 오브젝트 스토리지를 온프레미스 Ceph RGW로 구축한다.
- 가정 규모(확인 필요 기본값): 저장 데이터 최대 70TB, 내부 서비스 50개 미만, 수백 req/s, 객체 크기 100KB~1GB, 인터넷 비노출.
- 크기: 스토리지 노드 5대 × (12TB HDD 6개 + NVMe 1개) = raw 360TB, 3중 복제로 실용량 약 120TB.
- 증설 기준: 사용률이 nearfull 0.75(약 85TB 저장)에 도달하거나 노드 1대 제외 시 재복구 여유가 사라지면 노드 추가, 1,000 req/s 이상 또는 소형 객체 위주면 RGW 추가와 index pool NVMe 분리.

## 2. 가정 및 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 저장 용량 | 최대 70TB (확인 필요) | 노드 수, 디스크 크기 |
| 가용성 목표 (가정 R-A1) | 월 99.9% (확인 필요) | 99.99%면 2개 사이트 multisite active-active |
| RPO / RTO (가정 R-A2) | 2차 사이트 RPO 24h, RTO 8h (확인 필요) | RPO가 짧으면 rclone 대신 RGW multisite 비동기 복제 |
| 2차 사이트 | 별도 건물의 소형 S3 대상(용량 ≥ 보호 대상 bucket 크기) | 없으면 삭제·전체 장애 복구 불가 |
| 인터넷 egress | 없음, 내부 registry 미러 사용 | 있으면 미러 생략 가능 |
| 감사 로그 보관 | 1년 (확인 필요) | 규정에 따라 연장 |
| OS | Rocky Linux 9 / Ubuntu 22.04 LTS (확인 필요) | 지원 OS 목록 재확인 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안 / 전환 시점 |
|---|---|---|
| 제품 | Ceph Squid 19.2.x, cephadm 배포, S3는 Ceph RGW(Beast) | MinIO: AGPLv3이고 커뮤니티 에디션이 유지보수 모드라 제외. 운영 인력이 매우 적고 10TB 이하면 Garage 검토 |
| 데이터 보호 | 모든 pool replicated size=3 min_size=2, failure domain=host | EC 4+2: 6노드 이상·200TB 이상에서 용량 효율 위해 전환 |
| 노드 수 | 5대 | 4대는 노드 1대 손실 시 재복구 중 OSD full 위험 |
| 프런트 | cephadm ingress 서비스(HAProxy+keepalived) 2대, VIP 443 | 외부 L4 로드밸런서가 있으면 그쪽 사용 |
| 백업 | rclone copy(삭제 미전파)로 2차 사이트에 매일, 대상은 versioning + Object Lock COMPLIANCE 30일 | RPO < 24h 필요 시 RGW multisite |
| Bucket 기본값 | 모든 bucket versioning 활성, noncurrent 버전 30일 후 만료 lifecycle | 임시 데이터 bucket만 예외 승인 |

## 4. 토폴로지와 흐름

- MON 3개(노드1~3), MGR 2개, OSD 30개, RGW 2개(노드4~5), ingress HAProxy+keepalived 2개(노드1~2, 같은 L2, VRRP unicast).
- VLAN 4개: frontend(VIP), Ceph public, Ceph cluster(복제), mgmt. 25GbE.

| 출발 → 도착 | 포트 | 비고 |
|---|---|---|
| 서비스 서브넷 → VIP | 443/tcp | 서비스 서브넷에서 허용되는 유일한 흐름 |
| HAProxy → RGW | 8443/tcp TLS 재암호화, 인증서 검증 | health check `GET /swift/healthcheck` |
| RGW·OSD·MGR → MON | 3300, 6789/tcp | Ceph public VLAN |
| OSD ↔ OSD | 6800-7300/tcp | Ceph cluster VLAN |
| mgmt bastion → dashboard | 8443/tcp | mgmt VLAN only |
| Prometheus → mgr / node-exporter | 9283, 9100/tcp | mgmt VLAN |
| Prometheus → Alertmanager → 수신처 | 9093/tcp, 사내 메신저/메일 | |
| 모든 노드 → DNS, NTP, 내부 registry | 53, 123, 443 | |
| backup 호스트(mgmt) → 2차 사이트 S3 | 443/tcp, `--bwlimit 200M` | |

- 서비스 서브넷과 Ceph public VLAN 사이는 방화벽에서 차단한다.
- DNS: `s3.internal.corp`와 `*.s3.internal.corp`를 VIP로, `rgw_dns_name=s3.internal.corp`, 인증서 SAN에 두 이름 모두 포함.
- 콜드 스타트: 내부 registry는 Ceph와 무관한 저장소에 두고, MON 주소는 IP로 고정해 DNS 없이 기동한다.

## 5. 보안과 접근

- 서비스마다 RGW user 1개, bucket policy로 자기 bucket만 허용, anonymous 접근 금지.
- 접근 키는 사내 secret store에 보관, 90일마다 교체.
- 백업 전용 RGW user: 보호 대상 bucket에 s3:GetObject, s3:ListBucket만 허용. 2차 사이트 쓰기 키는 backup 호스트에만 있고 원본 클러스터에 없음.
- client.admin keyring과 cephadm SSH key는 mgmt bastion에만 보관, dashboard는 SSO + MFA.
- 감사: `rgw_enable_ops_log=true`, HAProxy access log, Ceph audit channel을 SIEM으로 전송, 1년 보관.
- 내부 CA 배포: 서비스 컨테이너 베이스 이미지와 노드 trust store에 CA를 포함하고, SDK 클라이언트는 시스템 trust store를 사용.

## 6. 클라이언트 연결

| 항목 | 값 |
|---|---|
| endpoint | `https://s3.internal.corp` |
| 주소 방식 | path-style 권장, virtual-host 지원 |
| region | `default` (SDK에 명시) |
| 인증 | SigV4, 서비스별 access key |
| 대용량 | 100MB 초과 시 multipart, part 16MB |

## 7. Day-2 운영

**업그레이드**: 내부 registry에 image digest 고정 → staging 클러스터 선검증 → `ceph osd set noout` → `ceph orch upgrade`가 mgr, mon, osd, rgw 순서로 진행 → HEALTH_OK 확인 후 noout 해제.
**롤백**: Ceph는 major 다운그레이드를 지원하지 않는다. 데몬 단위 실패는 upgrade pause 후 이전 digest로 해당 데몬 재배포, 클러스터 전체 복구가 필요하면 2차 사이트에서 복원하며 마지막 백업 이후의 쓰기는 잃는다.
**백업/복원**: 매일 02:00 rclone copy, 분기마다 임의 bucket 1개를 복원해 객체 수와 checksum 비교.
**용량**: nearfull 0.75, backfillfull 0.80, full 0.85 경보.
**On-call**: 인프라팀 순번, Alertmanager가 HEALTH_WARN 15분 지속 시 호출.

## 8. 장애 및 시험

| 이벤트 | 결과 | 손실·시간 | 시험 / 통과 기준 |
|---|---|---|---|
| 디스크 1개 고장 | 재복제 | 손실 없음, 수 시간 | OSD 1개 중지, HEALTH_OK 복귀 |
| 노드 1대 손실 | I/O 유지, 남은 4대로 재복제 | 손실 없음, 70TB 적재 시에도 full 미도달 | 노드 전원 차단 중 PUT/GET 성공 |
| HAProxy 노드 1대 손실 | VIP 이전 | 수 초 중단 | keepalived 중지, 5초 내 요청 성공 |
| 키 탈취 후 삭제 | 원본은 noncurrent 버전, 2차는 Object Lock | 손실 없음 | 테스트 bucket 삭제 후 버전 복원 성공 |
| 사이트 전체 손실 | 2차 사이트에서 복원 | 최대 24h 쓰기 손실, 8h | 분기 restore drill 통과 |
| 업그레이드 실패 | 데몬 재배포 또는 복원 | 위 롤백 참조 | staging 업그레이드 성공 |
| 필수 구성 및 버전 호환성 | - | - | Squid 19.2.x 지원 OS·podman 버전을 공식 문서로 확인, staging 설치 성공 |
| 데이터 유실 방지 및 복구 가능성 | - | - | restore drill에서 checksum 100% 일치 |
| 핵심 기술 주장별 근거 | - | - | 용량·failover 수치를 시험 결과로 기록 |
| 외부 시스템 변경 및 승인 이력 | - | - | 방화벽, DNS, VLAN 변경 승인 티켓 확보 |

## 9. 구축 순서

1. VLAN 4개, 방화벽 규칙, DNS, 내부 registry 준비 — 흐름표 대로 통신 확인되면 완료.
2. cephadm bootstrap, MON/MGR/OSD 배포 — HEALTH_OK, OSD 30개 up.
3. RGW와 ingress 배포, 인증서 적용 — VIP로 SigV4 PUT/GET 성공.
4. 감사 로그, Prometheus, Alertmanager — 시험 경보 수신.
5. 2차 사이트와 백업 구성 — 첫 copy 완료, 복원 시험 통과.
6. 장애 시험표 전체 실행 — 모든 통과 기준 충족.
7. 서비스 온보딩(user, bucket, policy) — 첫 서비스 운영 전환.
