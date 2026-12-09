# 사내 위키 시범 운영 설계

## 요약

- 목적: 사내 위키를 소규모로 써 보고 계속 쓸지 판단한다.
- 플랫폼(확인 필요 기본값): 사내망 Linux VM 1대(Ubuntu 24.04 LTS, 2 vCPU / 4 GB RAM / 40 GB 디스크)에 Docker Compose v2로 Wiki.js 2.5 + PostgreSQL 16 + Caddy 2를 띄운다.
- 규모(확인 필요 기본값): 시범 사용자 10–30명, 문서 수백 건.
- 이번에 만드는 단계: **1단계(시범)**. 이중화는 일부러 빼며, VM 장애 시 수동 재구축(수 시간)과 최대 하루치 편집 유실을 감수한다.

## 단계

| 단계 | 구성 | 일부러 빼는 것 | 다음 단계로 넘어가는 시점 |
|---|---|---|---|
| 1단계(시범) | VM 1대, Compose, 로컬 계정, 매일 암호화 백업을 다른 호스트로 | 이중화, SSO, 모니터링 시스템, 중앙 로그 | 사용자 30명 초과, 전사 공지, 기밀 문서 게시 결정 중 하나 |
| 2단계(운영) | 다른 물리 호스트에 대기 VM, SSO(OIDC)+MFA, 모니터링·알림, 중앙 로그 30일, 목표 RTO 4시간(기본값) | 수평 확장 | 동시 사용자 200명 초과 또는 검색 지연 |
| 3단계(확장) | Postgres 관리형/복제, 위키 2대 이상 + LB, 오브젝트 스토리지로 첨부 분리 | – | – |

## 가정과 미결정 사항

| 항목 | 사용한 기본값 | 다르면 바뀌는 것 |
|---|---|---|
| 플랫폼 | 사내 VM 1대 + Docker Compose | Kubernetes면 Helm 차트와 PVC, 관리형이면 DB를 관리형 Postgres로 |
| 위키 제품 | Wiki.js 2.5 | 아래 결정 표의 대안 참고 |
| 접속 범위 | 사내망/VPN CIDR만 (예: 10.0.0.0/8, 확인 필요) | 외부 접속이 필요하면 SSO·WAF를 1단계로 앞당김 |
| 게시 내용 | 기밀·개인정보 없음 | 있으면 SSO+MFA, 감사 로그를 1단계에 포함 |
| RPO / RTO | 24시간 / 1영업일 | 더 짧으면 2단계 대기 VM과 WAL 아카이빙 |
| 백업 대상 | VM과 다른 물리 호스트의 백업 서버 | 같은 호스트면 백업이 VM과 함께 사라짐 |
| 내부 CA | 사내 CA가 있고 MDM/GPO로 배포 가능 | 없으면 Caddy `tls internal` 루트를 수동 배포 |
| 시범 후 계획 | 2.5 유지, 3.x 정식 출시 후 재검토 | 3.x 이전 계획이 있으면 마이그레이션 문서 별도 작성 |

## 결정

| 결정 | 값 | 택하지 않은 대안 | 대안으로 바꿀 때 |
|---|---|---|---|
| 위키 제품 | Wiki.js 2.5 (Markdown, 권한 그룹, 내장 검색) | BookStack, Outline | 책/장 구조가 맞으면 BookStack, Slack 같은 SSO가 이미 있으면 Outline |
| 실행 방식 | Docker Compose, 이미지는 digest로 고정 | 패키지 직접 설치, Kubernetes | 사내 K8s가 있고 운영 인력이 있으면 Helm |
| DB | PostgreSQL 16 컨테이너, 첨부도 DB에 저장 | SQLite, 관리형 DB | 3단계 또는 DB 관리 인력이 없을 때 관리형 |
| TLS | Caddy가 사내 CA 인증서로 :443 종단 | 평문 HTTP | 없음 |
| 인증 | Wiki.js 로컬 계정 | SSO(OIDC) | 2단계 또는 기밀 문서 게시 시 |
| 백업 | 매일 02:00 pg_dump -Fc를 age로 암호화해 백업 호스트로 전송, 7일 보존 | VM 스냅샷만 | 하이퍼바이저 스냅샷이 있으면 병행 |

## 구성과 흐름 (1단계)

| 흐름 | 출발 → 도착 | 포트 | 통제 |
|---|---|---|---|
| 사용자 접속 | 사내망/VPN → VM IP:443 (Caddy) | 443/tcp | DOCKER-USER 체인에서 사내/VPN CIDR만 허용 |
| 역방향 프록시 | Caddy → wiki:3000 | 3000/tcp | frontend 네트워크 |
| DB 접속 | wiki → db:5432 | 5432/tcp | backend 네트워크 `internal: true`, 호스트에 미공개 |
| 초기 설정 | 관리자 SSH 터널 → 127.0.0.1:3000 | 22/tcp | 관리자 IP만 SSH 허용 |
| 백업 전송 | VM → 백업 호스트 | 22/tcp | 이 egress 한 건만 허용 |
| 이름 해석 | 사용자 → 사내 DNS `wiki.<사내도메인>` A 레코드 → VM IP | 53 | DNS 관리자 등록 |

- 컨테이너의 그 밖의 외부 egress는 DOCKER-USER 체인에서 차단하고, Wiki.js 관리 화면에서 텔레메트리와 업데이트 확인을 끈다. 한국어 locale 등 외부 다운로드가 필요하면 설정 동안만 열었다 닫는다.

## 보안과 접근

- 관리자 계정 선점 방지: Caddy를 띄우기 전에 SSH 터널로 첫 실행 설정을 끝낸다.
- 비밀값: DB 비밀번호는 `secrets/db_pw` 파일(0400, root), Compose secrets로 전달, git에서 제외.
- 사용자: 관리자가 계정을 만들고 그룹(편집자/읽기)으로 권한 부여, 자가 가입 끔.
- 기록: Wiki.js 페이지 이력 유지, Caddy access log는 Docker 로그(10 MB × 3개 순환)로 보관.

| 위험 | 1단계에서 막는 것 | 추가할 것과 단계 |
|---|---|---|
| 사내 임의 단말의 접근 | 출발지 CIDR 제한, 로컬 계정 로그인 필수 | SSO+MFA – 2단계 |
| 백업 파일 유출 | age 암호화, 백업 호스트의 push 전용 계정 | 백업 키 별도 보관 절차 – 2단계 |
| 공급망(이미지 변조) | 공식 이미지, digest 고정 | 이미지 스캔(Trivy) – 2단계 |
| 사고 조사 근거 부족 | 페이지 이력, 로컬 Docker 로그 | 중앙 로그 30일 보존 – 2단계 |
| 브라우저 인증서 경고 | 사내 CA 루트를 MDM/GPO로 배포 | 인증서 만료 알림 – 2단계 |

## 사용자와 시스템 연결

- 브라우저: `https://wiki.<사내도메인>`, 사내 CA를 신뢰해야 함.
- Wiki.js 사이트 URL 설정: 위와 같은 https 주소(틀리면 로그인 리디렉션 실패).
- 2단계 SSO: OIDC 클라이언트 1개(confidential), 리디렉션 URI `https://wiki.<사내도메인>/login/<strategy-id>/callback`, 세션 수명 8시간(기본값).

## 운영

**업그레이드 순서와 롤백**

1. 직전 수동 pg_dump와 `/srv/wiki` 설정 사본, 현재 digest 기록.
2. 새 digest로 바꾸고 `docker compose up -d wiki`, 로그에서 마이그레이션 완료 확인.
3. 실패 시 이전 digest로 되돌리고 1번 덤프로 DB 복원. 1번 이후의 편집은 사라지므로 업그레이드 중에는 편집 중지 공지.

**백업과 복원**

- 매일 02:00 cron: `pg_dump -Fc` → age 암호화 → 백업 호스트, 실패 시 관리자에게 메일.
- 같은 방식으로 compose 파일, Caddyfile, 인증서, secrets를 암호화한 tar로 매일 전송.
- 월 1회 빈 VM에 복원 리허설, 소요 시간 기록.

## 장애와 시험

| 사건 | 결과 | 유실·시간 | 시험 | 통과 기준 |
|---|---|---|---|---|
| 컨테이너 종료 | restart 정책으로 재기동 | 없음·1분 | `docker kill wiki` | 1분 내 페이지 열림 |
| VM 디스크 유실 | 새 VM에 재구축 후 복원 | 최대 24시간 편집·수 시간 | 빈 VM 복원 리허설 | 최근 페이지·첨부 확인, 4시간 내 |
| 업그레이드 실패 | 이전 digest + 직전 덤프 복원 | 직전 덤프 이후 편집·30분 | 시험 VM에서 업그레이드·롤백 | 롤백 후 정상 로그인 |
| 디스크 80% 초과 | 쓰기 중단 위험 | 없음 | 사용률 점검 cron | 80% 초과 시 메일 수신 |
| 필수 구성 및 버전 호환성 | – | – | Wiki.js 2.5 + PostgreSQL 16 설치 후 로그인·편집·검색·첨부 업로드 | 모두 성공 |
| 데이터 유실 방지 및 복구 가능성 | – | – | 첫 복원 리허설 | 덤프 복원 후 페이지 수 일치 |
| 핵심 기술 주장별 근거 | – | – | Wiki.js 공식 문서에서 DB_PASS_FILE과 Postgres 16 지원 확인 | 문서 링크 기록 |
| 외부 시스템 변경 및 승인 이력 | – | – | DNS 레코드, 방화벽, 백업 계정 변경 요청 | 승인 티켓 번호 기록 |

## 구축 순서 (1단계)

1. VM 생성, Docker 설치, `/etc/docker/daemon.json`에 로그 max-size 10m, max-file 3 — `docker info` 확인 시 완료.
2. DNS A 레코드, 사내 CA 인증서 발급, 방화벽(DOCKER-USER) 설정 — 다른 대역에서 443 차단 확인 시 완료.
3. 아래 compose 파일로 `docker compose up -d db wiki` — db healthy 시 완료.
4. SSH 터널로 초기 설정, 자가 가입 끔, 텔레메트리 끔 — 관리자 로그인 시 완료.
5. `docker compose up -d caddy` — 사용자 PC에서 경고 없이 접속 시 완료.
6. 백업 cron과 첫 복원 리허설 — 위 시험 통과 시 완료.

```yaml
services:
  db:
    image: postgres:16   # 배포 시 @sha256 digest로 고정
    environment: {POSTGRES_DB: wiki, POSTGRES_USER: wiki, POSTGRES_PASSWORD_FILE: /run/secrets/db_pw}
    secrets: [db_pw]
    volumes: ["/srv/wiki/pg:/var/lib/postgresql/data"]
    healthcheck: {test: ["CMD", "pg_isready", "-U", "wiki"], interval: 10s}
    networks: [backend]
    restart: unless-stopped
    mem_limit: 1g
  wiki:
    image: ghcr.io/requarks/wiki:2.5   # digest로 고정
    environment: {DB_TYPE: postgres, DB_HOST: db, DB_PORT: 5432, DB_USER: wiki, DB_NAME: wiki, DB_PASS_FILE: /run/secrets/db_pw}
    secrets: [db_pw]
    depends_on: {db: {condition: service_healthy}}
    ports: ["127.0.0.1:3000:3000"]
    networks: [frontend, backend]
    restart: unless-stopped
    mem_limit: 1g
  caddy:
    image: caddy:2   # digest로 고정, Caddyfile: tls /certs/wiki.crt /certs/wiki.key; reverse_proxy wiki:3000
    ports: ["<VM_IP>:443:443"]
    volumes: ["./Caddyfile:/etc/caddy/Caddyfile:ro", "./certs:/certs:ro"]
    networks: [frontend]
    restart: unless-stopped
networks: {frontend: {}, backend: {internal: true}}
secrets: {db_pw: {file: ./secrets/db_pw}}
```
