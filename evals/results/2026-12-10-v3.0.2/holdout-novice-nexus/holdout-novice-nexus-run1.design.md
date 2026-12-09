# 사내 패키지 저장소(Nexus) 설계 — Stage 1 시험 구축

2026-12-10 · plan · depth standard · profile default · "기본값"은 모두 확인이 필요한 값

## 1. 요약

- 플랫폼: 가진 자원인 VM 2대 (Ubuntu 24.04 LTS, 기본값). Kubernetes, 클라우드, IdP는 가정하지 않음.
- 제품: Sonatype Nexus Repository Community Edition(CE) 3.x를 Docker Compose로 실행, 같은 VM의 nginx가 TLS 종단.
- 규모 가정(기본값): 사용자 50명 이하, 컴포넌트 수만 개 이하, 하루 요청 수만 건 이하.
- 이 문서가 만드는 단계: Stage 1. VM1은 운영, VM2는 백업 보관소(나중에 대기 서버).

## 2. 단계

| 단계 | 구성 | 크기(기본값) | 일부러 빼는 것 / 남는 위험 | 다음 단계로 갈 때 |
|---|---|---|---|---|
| Stage 1 시험 | VM1: Nexus + nginx, 내장 H2, 파일 blob store. VM2: 백업 수신 | VM1 4 vCPU / 8 GB / 데이터 디스크 200 GB, VM2 디스크 300 GB | 이중화 없음: VM1 장애 시 복원까지 중단(RTO 4시간). 마지막 백업 이후 hosted 업로드 최대 24시간 유실 | CI 빌드가 Nexus에 의존하기 시작할 때 |
| Stage 2 운영 | VM2를 warm standby로 전환(매일 복원), 백업 사본 한 벌을 다른 스토리지로, 모니터링 시스템 연동, LDAP 연동, 외부 PostgreSQL 검토 | VM1 8 vCPU / 16 GB / 500 GB | 자동 failover 없음(DNS 수동 전환) | 허용 다운타임이 복원 시간보다 짧아질 때 |
| Stage 3 성장 | CE 사용량 한도에 근접하면 Pro 라이선스, PostgreSQL, HA 검토 | 별도 산정 | - | - |

## 3. 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 플랫폼 | VM 2대, Ubuntu 24.04, Docker Engine + Compose | RHEL이면 firewalld 명령으로 바뀜. Kubernetes면 Helm 차트와 PVC 백업으로 바뀜 |
| Nexus 버전 | 설치 시점 최신 3.x CE, 태그와 digest 고정 | 3.77 이후 CE는 사용량 한도가 있어 초과 시 쓰기가 제한됨(수치는 공식 문서로 확인) |
| 포맷 | Maven, npm, PyPI, Docker | 다른 포맷도 proxy + hosted + group 패턴으로 추가 |
| 허용 RPO/RTO | RPO 24시간, RTO 4시간 | 더 짧으면 백업 주기를 늘리거나 Stage 2 standby를 먼저 |
| 외부 접속 | VM1에서 upstream으로 HTTPS 직접 | 사내 outbound proxy가 필수면 Nexus HTTP proxy 설정에 주소 입력 |
| 인증서 | 사내 CA가 nexus.<사내도메인> 발급 | 사내 CA가 없으면 자체 CA를 만들고 배포까지 직접 운영 |
| 하이퍼바이저 | VM1과 VM2가 다른 물리 호스트·스토리지 | 같은 스토리지면 한 번의 장애로 원본과 백업을 함께 잃음 |

## 4. 주요 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 때 |
|---|---|---|---|
| 실행 방식 | Docker Compose, 이미지 sonatype/nexus3:<3.x.y>@sha256 digest 고정 | tarball + systemd | 사내 정책상 Docker를 못 쓸 때 |
| DB | 내장 H2 | 외부 PostgreSQL | Stage 2 운영 전환 시(설치 버전 CE의 지원 여부 확인) |
| blob store | hosted 전용 blob-hosted와 proxy 전용 blob-proxy 분리 | 단일 default blob store | - |
| TLS | nginx가 443/8443/8444 종단, Nexus는 127.0.0.1에만 바인딩 | Nexus 자체 Jetty TLS | nginx를 쓸 수 없을 때 |
| VM 역할 | VM1 운영, VM2 백업 보관 | 두 VM에서 Nexus 동시 운영 | CE는 HA가 없으므로 Stage 3에서 Pro로 |
| 인증 | 로컬 Nexus 사용자, 익명 접근 비활성화 | LDAP | Stage 2 |

## 5. 토폴로지와 흐름 (Stage 1)

```
개발 PC / CI runner --443, 8443, 8444--> VM1 nginx --127.0.0.1:8081/8082/8083--> Nexus 컨테이너
VM1 Nexus --443--> upstream 레지스트리
VM2 --22 (pull)--> VM1 /backup
```

| 흐름 | 출발 → 도착 | 포트 | 용도 |
|---|---|---|---|
| 패키지 | 사내 개발망 CIDR → VM1 | 443, 경로 /repository/ | Maven, npm, PyPI |
| UI·REST | 관리자 CIDR → VM1 | 443, /repository/ 외 전체 | 관리, 검색 |
| Docker pull | 사내 개발망 CIDR → VM1 | 8443 → 127.0.0.1:8082 (docker-group) | 이미지 pull |
| Docker push | CI runner CIDR → VM1 | 8444 → 127.0.0.1:8083 (docker-hosted) | 이미지 push |
| SSH | 관리자 CIDR → VM1, VM2 | 22 | 관리 |
| 백업 | VM2 → VM1 | 22 | VM2가 백업을 pull |
| egress | VM1 → 인터넷 | 443 | repo1.maven.org, registry.npmjs.org, pypi.org, files.pythonhosted.org, registry-1.docker.io, auth.docker.io, production.cloudflare.docker.com |
| DNS/NTP | VM1, VM2 → 사내 DNS/NTP | 53, 123 | 이름 해석, 시간 |

- Compose 포트는 "127.0.0.1:8081:8081" 형식으로만 publish해 Docker iptables가 방화벽을 우회하지 않게 한다.
- VM1 inbound는 위 표 외 모두 deny. VM1 egress는 위 표의 도메인만 허용(방화벽 또는 사내 proxy에서).
- VM2는 인터넷 egress를 막고, 고정 태그 이미지 tar를 VM2에 미리 보관한다.
- DNS: nexus.<사내도메인> A 레코드 → VM1, TTL 300. 인증서 SAN에 같은 이름.

## 6. 보안과 접근

- 설치 직후 admin.password로 로그인해 실명 관리자 1~2명을 만들고, 기본 admin 계정은 비활성화한다.
- 익명 접근을 끄고, Docker Bearer Token Realm과 npm Bearer Token Realm을 켠다.
- 역할: 개발자는 group 읽기만, CI 배포 계정은 hosted 쓰기만, 관리자만 nx-admin.
- hosted 쓰기 정책은 Disable redeploy(스냅샷 저장소만 허용)로 기존 컴포넌트 교체를 막는다.
- group 순서는 hosted가 proxy보다 앞, npm은 사내 scope를 쓰고 proxy에 Routing Rule로 사내 이름 패턴을 차단한다.
- 감사: Nexus Audit capability 활성화, nginx access log와 함께 VM2로 백업해 90일 보관(기본값).
- 백업 전송: VM1 전용 계정의 authorized_keys에 rrsync -ro /backup 강제, 디렉터리 권한 0700.
- 비밀번호는 compose 파일과 git에 두지 않고 사내 비밀번호 관리 도구에 둔다.

| 위험 | Stage 1에서 막는 것 | 추가할 것과 단계 |
|---|---|---|
| 관리자 비밀번호 탈취 | UI·REST는 관리자 CIDR에서만, 기본 admin 비활성화, Disable redeploy | Stage 2 LDAP, MFA가 되는 인증 프록시 |
| 내부 이름 가로채기 | hosted 우선 group, Routing Rule | Stage 2 사내 scope 사용 점검 |
| 평문 접근 | Nexus loopback 바인딩, TLS 1.2 이상 | - |
| 백업 유출 | VM2 pull, 읽기 전용 rrsync | Stage 2 백업 암호화 |
| 악성 upstream 패키지 | 없음(CE에 Firewall 기능 없음) | Stage 3 SCA 도구 검토 |
| 이미지 변조 | digest 고정 | - |

## 7. 클라이언트 연결

| 클라이언트 | 설정 |
|---|---|
| 공통 CA | Ubuntu는 /usr/local/share/ca-certificates/에 넣고 update-ca-certificates, Java는 cacerts import, Node는 NODE_EXTRA_CA_CERTS |
| Docker | /etc/docker/certs.d/nexus.<사내도메인>:8443/ca.crt 와 :8444/ca.crt, docker login |
| Maven | settings.xml mirror * → https://nexus.<사내도메인>/repository/maven-public/ |
| npm | .npmrc registry=https://nexus.<사내도메인>/repository/npm-group/ |
| pip | pip.conf index-url = https://nexus.<사내도메인>/repository/pypi-group/simple |
| CI runner | 배포 전용 계정을 CI 비밀 변수에 저장 |

## 8. Day-2 운영

업그레이드:
1. release note 확인, VM2에서 백업본으로 새 버전 리허설.
2. 공지 후 Nexus 컨테이너 정지.
3. /nexus-data 전체 cold copy를 VM2로 rsync.
4. 이미지 태그와 digest를 바꿔 기동, 포맷별 pull 1회 확인.

롤백: 정지 → 이전 태그 복귀 → 3번 사본으로 /nexus-data 교체. 업그레이드 이후 올린 hosted 컴포넌트와 설정 변경은 잃는다(재업로드).

백업과 복원:
- 01:00 Nexus 작업 "Admin - Backup H2 Database" 실행.
- 02:00 VM2가 DB 백업과 blob-hosted를 rsync(DB 먼저, blob 다음).
- blob-proxy는 백업하지 않는다(upstream에서 다시 받음).
- VM2에 7세대 보관(rsync --link-dest).
- compose, nginx 설정, 리포지토리 생성 스크립트(REST API)를 사내 git에 보관.
- 복원: 이미지 tar load → DB 백업을 restore-from-backup에 넣고 blob-hosted 복원 → 기동 → reconcile 작업 실행.

용량: proxy cleanup policy 30일 미사용 삭제, 주간 Compact blob store. 디스크 70% 경고, 85% 위험 알림을 cron 스크립트로 사내 메신저 웹훅에 보낸다. 컴포넌트 수를 매주 CE 한도와 비교해 80%에서 알린다.

## 9. 장애와 시험

| 사건 | 영향 | 유실·시간 | 시험 | 통과 기준 |
|---|---|---|---|---|
| VM1 디스크 손실 | 서비스 중단 | hosted 최대 24시간, 4시간 내 복원 | 월 1회 VM2에서 복원 리허설 | 4시간 내 기동, 샘플 hosted 컴포넌트 다운로드 |
| 업그레이드 실패 | 기동 실패 | 업그레이드 이후 쓰기 | VM2 리허설 | 이전 태그와 사본으로 30분 내 복구 |
| upstream 장애 | 캐시분만 제공 | 없음 | proxy remote 차단 후 pull | 캐시된 패키지 pull 성공 |
| 디스크 포화 | 쓰기 실패 | 없음 | 알림 시험 | 85% 알림 수신 |
| VM2 손실 | 백업 중단 | 운영 영향 없음 | 매일 백업 결과 알림 | 다음 백업 성공 |
| 인증서 만료 | 모든 클라이언트 TLS 실패 | - | 만료 30일 전 알림 | 알림 수신 |

| 점검 | 확인할 것 | 통과 기준 |
|---|---|---|
| 필수 구성 및 버전 호환성 | 설치 버전의 release note, CE 사용량 한도, H2 지원 | 공식 문서 링크와 수치 기록 |
| 데이터 유실 방지 및 복구 가능성 | 첫 복원 리허설 | 4시간 내 복원, 해시 일치 |
| 핵심 기술 주장별 근거 | Audit, Routing Rule, cleanup, Docker connector, H2 백업 작업이 CE에 있는지 | 기능별 공식 문서 링크 |
| 외부 시스템 변경 및 승인 이력 | 방화벽, DNS, 사내 CA 발급 | 승인 티켓 번호 기록 |

## 10. 빌드 순서 (Stage 1)

1. VM 확보, 호스트·스토리지 분리 확인 — 완료: 두 VM이 다른 호스트.
2. 방화벽, DNS, 인증서 신청 — 완료: 승인 티켓과 인증서 발급.
3. VM1에 Docker, Compose, nginx 설치 — 완료: HTTPS 접속, 8081 외부 접속 불가.
4. 초기 보안 설정(6장) — 완료: admin 로그인 실패, 익명 pull 실패.
5. blob store 2개와 리포지토리 생성 스크립트 실행 — 완료: 포맷별 pull, push 성공.
6. 계정·역할 생성 — 완료: 개발자 push 실패, CI push 성공.
7. 백업 작업과 VM2 pull 설정 — 완료: 첫 백업이 VM2에 도착.
8. 복원 리허설 — 완료: 4시간 내 복원.
9. 클라이언트 가이드 배포, 파일럿 팀 1곳 — 완료: 1주간 빌드 성공.
