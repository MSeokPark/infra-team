# 사내 위키 시범 운영 설계 (stage 1)

## 요약

- 플랫폼: 사내망 Linux VM 1대(Ubuntu 24.04 LTS)에 Docker Compose로 Wiki.js 2.5 + PostgreSQL 16 + Caddy 2를 올린다.
- 규모: 시범 사용자 20~50명, 페이지 수백 개 (확인할 기본값).
- 이 문서가 만드는 단계: stage 1, 시범용 최소 구성. 이중화·SSO·모니터링 시스템은 일부러 뺀다.
- stage 1이 남기는 위험: VM이나 디스크가 죽으면 복원하는 동안 위키가 멈추고, 마지막 야간 백업 이후 편집분(최대 24시간)을 잃는다.

## 단계

| 단계 | 구성 | 크기 (확인할 기본값) | 다음 단계로 넘어갈 때 |
|---|---|---|---|
| stage 1 시범 | VM 1대, Compose, 로컬 계정, 야간 pg_dump를 다른 호스트로 | 2 vCPU / 4 GB / 50 GB | 정식 도입이 결정되거나 사용자 50명 초과 |
| stage 2 운영 | 사내 IdP OIDC SSO, VM 스냅샷 또는 standby VM, 백업 사본 2곳(외부 저장소 포함), 모니터링·알림 시스템, 업그레이드용 staging VM | 4 vCPU / 8 GB / 100 GB | 하루 업무가 위키에 의존하거나 가용성 목표가 정해질 때 |
| stage 3 성장 | 로드밸런서 + Wiki.js 2대, PostgreSQL 복제와 failover, 내부 레지스트리 미러 | 사용량에 따라 산정 | 동시 사용자 수백 명 이상 |

## 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 플랫폼 | 사내망 VM 1대 + Docker Compose | Kubernetes가 있으면 Helm 차트, 클라우드면 관리형 PostgreSQL로 DB 백업을 대신함 |
| 위키 제품 | Wiki.js 2.5 | Markdown 중심 단순 위키면 BookStack, 실시간 협업 편집이 필요하면 Outline(IdP 필수) |
| 인증 | Wiki.js 로컬 계정, 자가 가입 끔 | 사내 IdP가 있으면 stage 1부터 OIDC |
| 인증서 | Caddy `tls internal` 루트 CA를 단말에 배포 | 사내 CA가 있으면 그 CA로 발급한 인증서를 Caddy에 넣음 |
| 허용 데이터 손실 | 최대 24시간 편집분 (가정 요구 RPO) | 더 짧아야 하면 백업 주기를 늘리거나 stage 2로 감 |
| 허용 복구 시간 | 업무 시간 내 4시간 (가정 요구 RTO) | 더 짧아야 하면 standby VM |
| 기밀 문서 | 시범 위키에는 기밀 문서를 올리지 않음 | 허용하면 접근 로그 보존과 페이지 권한 설계가 먼저 필요 |
| 백업 대상 | 사내 백업 호스트(SSH) | NAS나 오브젝트 스토리지면 전송 방식만 바뀜 |

## 결정 사항

| 결정 | 값 | 택하지 않은 대안 / 바꿀 때 |
|---|---|---|
| 실행 방식 | Docker Compose v2, 이미지는 `@sha256` digest로 고정 | Kubernetes: 운영 클러스터가 이미 있을 때 |
| DB | PostgreSQL 16 컨테이너, named volume, 호스트에 포트를 열지 않음 | 관리형 DB: 클라우드로 갈 때 |
| 첨부 파일 | Wiki.js 기본대로 DB에 저장 | 첨부가 수 GB를 넘으면 별도 스토리지 모듈 |
| TLS | Caddy가 443에서 TLS 종단, wiki:3000으로 전달 | 사내 CA가 있으면 그 인증서 |
| 백업 | 매일 02:00 pg_dump + 설정 파일 백업, 7일 보관 | stage 2에서 VM 스냅샷 추가 |
| 자원 제한 | wiki 1 GB, postgres 1 GB 메모리 상한, `restart: unless-stopped`, Docker 로그 `max-size=10m`, `max-file=3` | 사용량이 늘면 VM을 키움 |

## 구성과 흐름 (stage 1)

| 흐름 | 출발 → 도착 | 포트 | 막는 곳 |
|---|---|---|---|
| 사용자 접속 | 사내·VPN 대역 → Caddy | 443/tcp | 경계 방화벽 + DOCKER-USER 체인 |
| HTTP 리다이렉트 | 사내·VPN 대역 → Caddy | 80/tcp → 443 | 같음 |
| 프록시 | Caddy → wiki | 3000/tcp (Compose 내부망) | 호스트에 publish하지 않음 |
| DB | wiki → postgres | 5432/tcp (Compose 내부망) | 호스트에 publish하지 않음 |
| 관리 | 관리자 IP → VM | 22/tcp | 경계 방화벽 + ufw |
| 나가는 트래픽 | VM → 내부 DNS 53, NTP 123, 백업 호스트 22, ghcr.io·Docker Hub 443(이미지 받을 때만) | 그 외 egress 차단 | 경계 방화벽 |

- DNS: 내부 DNS에 `wiki.<내부도메인>` A 레코드를 VM IP로 등록한다.
- Docker가 publish한 포트는 ufw 규칙을 우회하므로, 443/80 출발지 제한은 DOCKER-USER 체인이나 경계 방화벽에 둔다.
- Wiki.js 관리 화면에서 telemetry를 끈다.

## 보안과 접근

- SSH는 키 인증만, `AllowGroups wiki-admins`, docker 그룹에는 관리자만 넣는다.
- DB 비밀번호와 초기 관리자 비밀번호는 `/opt/wiki/.env`(권한 0600)에 두고, 첫 로그인에서 관리자 비밀번호를 바꾼다.
- 자가 가입을 끄고 관리자가 사용자를 초대한다. 관리자 계정은 2명 이하.
- 관리자 계정에 2단계 인증을 켠다 (Wiki.js 2.5 로컬 인증의 TFA 지원은 설치한 버전에서 확인).
- Wiki.js 2.x에는 감사 로그가 없으므로 Caddy access log와 `/var/log/auth.log`를 백업 호스트로 보내 90일 보관한다. 페이지 변경 이력은 Wiki.js 페이지 히스토리로 본다.
- 백업 계정은 백업 호스트에서 쓰기만 되고 지우지 못하게 한다(append-only, 보관 기간 정리는 백업 호스트가 직접).

| 위험 (stage 1) | 지금 막는 것 | 추가할 것과 단계 |
|---|---|---|
| 외부에서 위키 접근 | 443은 사내·VPN 대역만 허용 | stage 2: SSO와 접속 로그 경보 |
| 관리자 계정 탈취 | 관리자 2명 이하, 2단계 인증, 접근 로그 90일 | stage 2: OIDC + IdP의 MFA |
| 인증서 경고에 익숙해져 MITM | 루트 CA를 단말에 배포해 경고가 없게 함 | stage 2: 사내 CA로 통일 |
| VM 침해 후 백업 삭제 | 백업 계정은 삭제 권한 없음 | stage 2: 외부 저장소 사본 |
| 검증 안 된 이미지 재배포 | digest 고정 | stage 3: 내부 레지스트리 미러와 이미지 스캔 |

## 사용자와 시스템 연결

| 대상 | 연결 방법 | 필요한 설정 |
|---|---|---|
| 직원 브라우저 | `https://wiki.<내부도메인>` | 루트 CA를 GPO/MDM으로 신뢰 저장소에 배포 (Caddy `/data/caddy/pki/authorities/local/root.crt`) |
| 관리자 | SSH 키 + Wiki.js 관리자 화면 | 관리자 IP 등록 |
| 백업 호스트 | VM이 SSH로 밀어 넣음 | 전용 키, 쓰기 전용 디렉터리 |
| stage 2 IdP | OIDC | redirect URI `https://wiki.<내부도메인>/login/<전략ID>/callback`, 토큰 수명은 IdP 기본값 |

## 운영 (day two)

**업그레이드 순서와 롤백**
1. 업그레이드 직전 `pg_dump`를 받고, 지금 쓰는 이미지 digest를 기록한다.
2. 새 digest로 `docker compose pull && docker compose up -d`. Wiki.js는 시작할 때 DB 스키마를 바꾼다.
3. 롤백은 이전 digest로 되돌리고 1번 dump로 DB를 복원한다. 업그레이드 이후 쓴 편집은 잃으므로 업그레이드는 사용자에게 공지한 시간에 한다.

**백업과 복원**
- 매일 02:00 `pg_dump -Fc`, `/opt/wiki`의 compose 파일, `.env`, Caddy `/data`(내부 CA 키 포함)를 암호화해 백업 호스트로 보낸다. 7일 보관.
- 백업 성공 여부는 매일 메일로 받고, 실패하거나 디스크 사용률 80%를 넘으면 메일 경보 (cron 스크립트).
- 시범 기간 동안 월 1회 다른 VM에 복원 리허설을 하고 걸린 시간을 기록한다.

## 장애와 테스트

| 사건 | 일어나는 일 | 손실·시간 | 테스트 | 통과 기준 |
|---|---|---|---|---|
| wiki 컨테이너 종료 | `restart: unless-stopped`로 재시작 | 손실 없음, 1분 이내 | `docker kill wiki` | 1분 안에 페이지 열림 |
| VM 또는 디스크 유실 | 새 VM에 compose·설정·dump 복원 | 최대 24시간 편집분, 4시간 이내 | 복원 리허설 | 4시간 안에 최근 페이지와 로그인 확인 |
| 업그레이드 실패 | 이전 digest + 업그레이드 직전 dump로 복원 | 업그레이드 후 편집분 | 시범 VM 복제본에서 업그레이드·롤백 | 롤백 후 페이지 수가 업그레이드 전과 같음 |
| 백업 실패 | 메일 경보 | 다음 백업까지 위험 증가 | 백업 대상 막고 실행 | 경보 메일 수신 |
| 디스크 포화 | 로그 rotation으로 예방, 80% 경보 | 없음 | 경보 임계값 임시로 낮추기 | 경보 메일 수신 |
| 필수 구성 및 버전 호환성 | Wiki.js 2.5와 PostgreSQL 16 조합 확인 | - | 설치 후 페이지 작성·검색·첨부 업로드 | 오류 없이 동작, 로그에 DB 오류 없음 |
| 데이터 유실 방지 및 복구 가능성 | 백업에서 실제로 복원되는지 | - | 별도 VM 복원 리허설 | 페이지·사용자·첨부가 모두 보임 |
| 핵심 기술 주장별 근거 | 첨부 DB 저장, TFA 지원, telemetry 끄기 | - | 설치한 버전의 공식 문서와 관리 화면 확인 | 각 항목의 문서 링크 또는 화면 캡처 확보 |
| 외부 시스템 변경 및 승인 이력 | 방화벽, DNS, 루트 CA 배포, 백업 호스트 계정 | - | 각 변경의 요청 티켓 | 담당 부서 승인 기록 있음 |

## 구축 순서 (stage 1)

| 순서 | 작업 | 완료 기준 |
|---|---|---|
| 1 | VM 생성, Ubuntu 24.04 업데이트, SSH 키 전용 설정 | 비밀번호 SSH 로그인이 거부됨 |
| 2 | 방화벽 요청: 443/80은 사내·VPN, 22는 관리자 IP, egress 허용 목록 | 사내망 밖에서 443 접속 실패, 승인 티켓 있음 |
| 3 | 내부 DNS 레코드 등록 | 사내 PC에서 이름이 VM IP로 풀림 |
| 4 | Docker Engine, Compose 설치, 로그 rotation 설정 | `docker info`에 로그 옵션 반영 |
| 5 | `/opt/wiki`에 compose 파일과 `.env`(0600) 작성, digest 고정 | `docker compose config` 통과 |
| 6 | 기동, 관리자 생성, 자가 가입 끄기, telemetry 끄기, 관리자 2단계 인증 | 관리 화면에서 설정 확인 |
| 7 | 루트 CA를 시범 사용자 단말에 배포 | 브라우저 인증서 경고 없음 |
| 8 | 백업 cron과 경보 메일 설정 | 첫 백업 파일이 백업 호스트에 있고 성공 메일 수신 |
| 9 | 복원 리허설 1회 | 장애 표의 통과 기준 충족 |
| 10 | 시범 사용자 초대, 2~4주 운영 후 stage 2 여부 결정 | 사용자 피드백 정리 |
