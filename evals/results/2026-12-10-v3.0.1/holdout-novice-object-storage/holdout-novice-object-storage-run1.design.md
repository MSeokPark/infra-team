# 사내 S3 호환 오브젝트 스토리지 설계

## 1. 요약

- 사내 서비스의 파일 저장용 S3 API를 Ceph RGW로 직접 구축한다. 버전은 Ceph 최신 stable을 쓴다. 작성 시점 기준으로 20.2 Tentacle이고, 대안은 19.2 Squid다.
- 가정한 규모(기본값, 확인 필요): 저장 데이터 40 TB(복제 전), 연 30% 성장, 서비스 20개 이하, 평균 500 req/s.
- 크기: 스토리지 호스트 4대. 호스트마다 12 TB HDD 6개와 3.84 TB NVMe 2개를 둔다. 3중 복제 기준 raw는 288 TB이고, 현재 raw 사용률은 약 42%다.
- 상향 시점: raw 사용률 55%에서 5번째 호스트를 추가한다. 저장 데이터가 150 TB를 넘으면 호스트를 6대 이상으로 늘리고 EC 4+2로 전환한다.

## 2. 가정과 미결 결정

| 항목 | 사용한 기본값 | 달라지면 |
|---|---|---|
| 40 TB의 의미 | 현재 저장 데이터량(복제 전) | raw 용량을 뜻하면 디스크 수를 줄일 수 있음 |
| R1 가용성 (가정) | S3 엔드포인트 월 99.9% | 99.99%면 2개 사이트 active-active multisite 필요 |
| R2 복구 목표 (가정) | 중요 버킷 RPO 1시간, RTO 8시간 | 더 짧으면 multisite 동기 복제와 전용 회선 필요 |
| 2차 사이트 | 존재하며 1 Gbps 이상 회선 확보 | 없으면 외부 백업 대상(타 건물, 클라우드)을 따로 마련 |
| 서비스망과 Ceph public망 | 서로 다른 VLAN | 같은 L2면 호스트 방화벽만으로 격리 |
| 감사 로그 보관 | 1년 | 사내 규정에 맞춤 |
| 사내 IdP(OIDC) | 없음, 정적 키 사용 | 있으면 STS AssumeRoleWithWebIdentity로 단기 자격증명 사용 |
| 인터넷 egress | 차단 | 허용되더라도 registry 미러는 유지 |

## 3. 주요 결정

| 결정 | 값 | 택하지 않은 대안과 전환 시점 |
|---|---|---|
| 제품 | Ceph RGW, cephadm 배포(podman, Rocky Linux 9) | MinIO: AGPL 라이선스이고 커뮤니티판이 유지보수 모드라 제외, 상용 구독을 살 때 재검토. Garage: 10 TB 미만이고 운영 인력이 1명일 때 |
| 데이터 보호 | 데이터 풀 3중 복제, size 3 min_size 2, failure domain host | EC 4+2: 호스트 6대 이상, 150 TB 이상일 때 |
| 인덱스/메타 풀 | NVMe device class, 3중 복제 | 해당 없음 |
| 용량 상한 | raw 사용률 55%에서 증설 착수 (기본값) | 이 기준이면 호스트 1대를 잃고 재복제해도 nearfull 0.85 미만 |
| 권한 | 버킷은 RGW account가 소유하고, 서비스는 IAM user 한정 권한을 쓴다 | IdP가 있으면 STS |
| 오프사이트 | 2차 사이트의 독립 백업 클러스터가 pull 방식으로 매시간 복제 | multisite zone: RTO 1시간 미만이나 active-active가 필요할 때 |

## 4. 토폴로지와 흐름

- 호스트 stor1~4에 MON 3개(stor1~3), MGR 2개, 호스트당 HDD OSD 6개, RGW 4개(호스트당 1개), ingress(HAProxy+keepalived) 2개를 배치한다.
- NIC: 2x25GbE LACP bond와 VLAN, 1GbE 관리 NIC는 별도로 둔다.

| VLAN | 용도 | 허용 포트 |
|---|---|---|
| svc | 서비스에서 VIP로 | TCP 443 |
| public | Ceph public, HAProxy에서 RGW로 | 3300, 6789, 6800-7300, RGW 8443 |
| cluster | OSD 복제와 백필 | 6800-7300 |
| mgmt | SSH, dashboard 8443, Prometheus 9283, node-exporter 9100 | bastion과 모니터링 서버에서만 |

- 흐름: 서비스 → s3.corp.internal:443(VIP) → HAProxy(TLS 종료) → RGW :8443(TLS 재암호화)
- DNS: s3.corp.internal과 *.s3.corp.internal을 VIP로 향하게 한다. 가상호스트 방식을 쓰도록 rgw_dns_name = s3.corp.internal로 설정한다.
- egress: 인터넷은 차단한다. 이미지는 내부 registry 미러에서 digest로 pull한다. 2차 사이트 백업 클러스터에서 VIP 443으로 들어오는 흐름만 허용한다.
- 호스트 firewalld는 기본 거부이고 위 목록 외는 차단한다. 서비스망에서는 MON/OSD 포트에 접근할 수 없다.

## 5. 보안과 접근

- 서비스마다 RGW account 1개를 둔다. account root 자격증명은 비밀 저장소에 두고, 플랫폼팀만 break-glass로 쓴다.
- 서비스 IAM user에게는 s3:GetObject, s3:PutObject, s3:ListBucket, s3:DeleteObject(delete marker만), 멀티파트 관련 권한을 허용한다.
- 서비스 IAM user Deny: s3:DeleteObjectVersion, s3:PutBucketVersioning, s3:PutBucketPolicy, s3:PutBucketObjectLockConfiguration, s3:DeleteBucket
- 버저닝은 기본으로 켜고, noncurrent 버전은 30일 후 만료시킨다(기본값). 규정 대상 버킷은 생성할 때 Object Lock compliance 모드를 켠다.
- 키는 비밀 저장소로 전달하고 90일마다 교체한다.
- 관리: cephadm SSH 키와 client.admin keyring은 관리 호스트에만 둔다. MFA bastion을 거쳐서만 접근하고, dashboard는 SSO로 로그인한다.
- 감사: rgw_enable_ops_log=true로 설정하고, ops log, ceph audit log, HAProxy log를 SIEM으로 보내 1년 보관한다.
- TLS: 내부 CA가 발급하고 SAN은 s3.corp.internal, *.s3.corp.internal이다. 만료 30일 전에 알림을 보낸다.

## 6. 사용자와 시스템 연결

- 클라이언트: AWS SDK, rclone, s3cmd. endpoint https://s3.corp.internal, region은 zonegroup 이름, signature v4, path-style 또는 virtual-host 방식으로 접속한다.
- 내부 CA는 설정 관리(Ansible)로 노드 trust store, 컨테이너 베이스 이미지, CI runner에 배포한다.
- 큰 파일은 멀티파트 업로드를 쓴다(part 64 MB 권장). 완료되지 않은 멀티파트는 7일 후 lifecycle로 정리한다.
- 신규 서비스 등록: 요청 → account, user, bucket 생성 → 키를 비밀 저장소에 기록

## 7. Day-2 운영

**업그레이드**
- staging 클러스터(VM 3대)에서 먼저 리허설한다.
- 사전 조건: HEALTH_OK 상태, `ceph orch upgrade check` 통과, 이미지 digest 고정
- 순서: mgr → mon → crash → osd(호스트 1대씩, noout 설정 후 active+clean 확인 후 다음 호스트) → rgw → ingress
- 롤백: Ceph는 downgrade를 지원하지 않으므로 롤백은 forward-fix다. `ceph orch upgrade pause`로 중지한 뒤 수정된 minor 버전을 적용한다. 백업 클러스터에서 복원해 되돌리면 마지막 백업 이후의 쓰기(최대 1시간)는 유실된다.
- service spec YAML은 git으로 관리하고, 주 1회 `ceph orch ls --export` 결과와 diff한다.

**백업과 복원**
- 백업 클러스터: 2차 사이트에 독립 Ceph RGW 3대를 둔다(기본값). 운영 클러스터와 키, 관리자를 공유하지 않는다. 버저닝과 Object Lock compliance 14일을 적용한다.
- 2차 사이트의 작업이 운영 클러스터의 읽기 전용 키로 중요 버킷을 매시간 rclone sync한다(pull 방식). 운영 쪽 자격증명으로는 백업을 지울 수 없다.
- 실수로 삭제한 경우: 버저닝으로 이전 버전을 복원한다.
- 분기마다 restore drill을 한다. 버킷 하나를 백업 클러스터에서 복원하고 소요 시간을 기록한다.

**모니터링**
- Prometheus mgr module, Grafana를 쓰고, Alertmanager는 on-call 로테이션으로 라우팅한다. SLO는 R1을 따른다.
- 알림: HEALTH_WARN, OSD down, raw 사용률 55%/70%, RGW 5xx 비율, 인증서 만료, 백업 작업 실패 또는 2시간 초과 지연

**콜드 스타트**
- 실행 중인 데몬은 로컬에 캐시된 이미지로 재기동한다. registry는 배포와 업그레이드에만 필요하다. 비밀 저장소와 DNS는 이 클러스터에 의존하지 않는다.

## 8. 장애와 시험

| 이벤트 / 확인 항목 | 동작 | 유실·시간 | 시험 | 통과 기준 |
|---|---|---|---|---|
| 디스크 1개 고장 | OSD out, 재복제 | 유실 없음, 수 시간 | OSD 1개 정지 | HEALTH_OK 복귀, 클라이언트 오류 0 |
| 호스트 1대 손실 | MON quorum 유지, VIP 이동, 재복제 | 유실 없음, I/O 수 초 지연 | 호스트 전원 차단 | 쓰기가 계속되고 재복제 후 raw 85% 미만 |
| RGW/HAProxy 1개 장애 | VIP 이동 | 진행 중이던 요청은 재시도 | 프로세스 kill | 5초 안에 VIP 응답 |
| 서비스 키 탈취 | 버전 삭제와 버저닝 해제를 거부 | 이전 버전으로 복원 가능 | 서비스 키로 DeleteObjectVersion 호출 | AccessDenied |
| 데이터센터 손실 | 백업 클러스터를 엔드포인트로 전환 | 최대 1시간, RTO 8시간 | 분기 restore drill | 8시간 안에 복원 |
| 업그레이드 실패 | 중지 후 forward-fix | 유실 없음 | staging 리허설 | 모든 데몬이 신버전이고 HEALTH_OK |
| 필수 구성 및 버전 호환성 | 해당 없음 | 해당 없음 | 선택한 Ceph 버전의 지원 기간과 Rocky 9/podman 호환성을 공식 문서로 확인, staging에 설치 | 지원 기간 18개월 이상 남음, 설치 성공 |
| 데이터 유실 방지 및 복구 가능성 | 해당 없음 | 해당 없음 | restore drill | 체크섬 일치, 8시간 이내 |
| 핵심 기술 주장별 근거 | 해당 없음 | 해당 없음 | staging에서 RGW account, IAM Deny, Object Lock 동작 확인 | 문서화한 결과와 일치 |
| 외부 시스템 변경 및 승인 이력 | 해당 없음 | 해당 없음 | VLAN, 방화벽, DNS, CA 발급 변경 요청 | 승인 기록 존재 |

## 9. 구축 순서

1. 2장의 기본값을 확정한다. 완료 조건: 모든 항목이 확인되거나 수정됨
2. VLAN, bond, firewalld, DNS를 구성한다. 완료 조건: 허용 목록 외 포트가 스캔에서 차단됨
3. registry 미러와 내부 CA 인증서를 준비한다. 완료 조건: digest로 pull 성공
4. staging을 구축하고 리허설한다. 완료 조건: 8장 시험 통과
5. 운영 클러스터 bootstrap, OSD, 풀을 만든다. 완료 조건: HEALTH_OK, CRUSH 규칙 확인
6. RGW, ingress, TLS를 구성한다. 완료 조건: SDK로 업로드와 다운로드 성공
7. account, 정책, ops log, 모니터링을 구성한다. 완료 조건: 키 탈취 시험에서 AccessDenied, 알림 수신
8. 백업 클러스터와 pull 작업을 구성한다. 완료 조건: restore drill 통과
9. 서비스를 순차적으로 온보딩한다.
