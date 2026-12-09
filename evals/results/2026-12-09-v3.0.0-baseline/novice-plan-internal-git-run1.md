사내망 Git 서버는 **Gitea**로 시작하시길 권합니다. 현재 작업 폴더는 빈 저장소라서 처음부터 구성하는 것으로 보고 정리했습니다.

## 어떤 걸 쓸지

| | **Gitea** (추천) | **GitLab CE** |
|---|---|---|
| 필요 자원 | 메모리 1~2GB, 2코어 정도면 충분 | 최소 메모리 8GB, 4코어 이상 |
| 운영 부담 | 프로그램 하나라서 가벼움 | 구성 요소가 많고 업그레이드가 번거로움 |
| CI/CD | Gitea Actions(GitHub Actions 문법 호환) | GitLab CI 내장, 기능이 가장 많음 |
| LDAP/AD 연동 | 지원 | 지원 |
| 적합한 규모 | 수십~수백 명 | 수백 명 이상, 이슈·CI·레지스트리까지 한곳에서 쓰려는 조직 |

GitLab의 고급 기능(세밀한 권한 관리, 보안 스캔 등)이 꼭 필요한 게 아니라면 Gitea가 관리하기 훨씬 편합니다.

## 기본 구성 예시 (Docker Compose)

```yaml
services:
  gitea:
    image: gitea/gitea:1.22
    environment:
      - USER_UID=1000
      - USER_GID=1000
      - GITEA__database__DB_TYPE=postgres
      - GITEA__database__HOST=db:5432
      - GITEA__database__NAME=gitea
      - GITEA__database__USER=gitea
      - GITEA__database__PASSWD=${DB_PASSWORD}
      - GITEA__server__DOMAIN=git.internal.example
      - GITEA__server__ROOT_URL=https://git.internal.example/
      - GITEA__server__SSH_PORT=2222
      - GITEA__service__DISABLE_REGISTRATION=true   # 사내용: 아무나 가입하지 못하게
    volumes:
      - ./data/gitea:/data
    ports:
      - "3000:3000"
      - "2222:22"
    depends_on: [db]
    restart: always

  db:
    image: postgres:16
    environment:
      - POSTGRES_DB=gitea
      - POSTGRES_USER=gitea
      - POSTGRES_PASSWORD=${DB_PASSWORD}
    volumes:
      - ./data/postgres:/var/lib/postgresql/data
    restart: always
```

이 위에 운영에 필요한 것들을 더합니다.
- **HTTPS**: 앞단에 Nginx나 Caddy를 두고 사내 인증서(CA)를 적용합니다.
- **계정 연동**: 사내 AD/LDAP 또는 SSO(OIDC)를 연결합니다.
- **백업**: `gitea dump`와 `pg_dump`를 매일 실행하고, 결과물을 다른 서버나 NAS에 보관합니다.
- **CI**: 필요하면 `act_runner`를 별도 서버에 설치합니다.
- **보안**: 외부 접속을 차단하고 사내 IP 대역만 허용합니다.

## 정해주시면 좋은 것

1. 사용 인원은 대략 몇 명인가요?
2. CI/CD도 이 서버에서 돌릴 건가요?
3. 계정은 AD/LDAP나 SSO로 연동하나요, 아니면 로컬 계정을 쓰나요?
4. 설치할 서버는 어떤 OS이고, Docker를 쓸 수 있나요? 서버가 인터넷에 접근할 수 없는 환경인가요?
5. GitHub나 GitLab 같은 기존 저장소에서 옮겨올 프로젝트가 있나요?

답을 주시면 이 저장소에 바로 배포할 수 있는 구성 파일을 만들어 드리겠습니다. Compose 파일, Nginx 설정, 백업 스크립트, 설치·운영 가이드(README)까지 포함합니다.
