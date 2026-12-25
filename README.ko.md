# Infra Team

[English](README.md) · [안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md) · [변경 기록](CHANGELOG.md)

작은 앱을 만들고 인프라를 설계하고 검토하는 Claude Code 플러그인이자 Codex 스킬로, 한 문장으로 물으면 바로 돌아가는 앱이나 시작 파일까지 갖춘 설계를, 가진 설계를 주면 오늘 무엇을 어떻게 고칠지 알려 주는 검토를 돌려준다.

인프라에는 손대지 않고 요청한 문서와 파일만 쓴다.

## 빠른 시작

Claude Code 안에서 설치하고 새 세션을 연다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

그다음 한 문장으로 묻는다.

```text
/infra-team 사내 위키를 일단 테스트로 써보려고 하는데 어떻게 만들면 돼요?
```

2~5분 뒤 프로젝트에 설계 문서와 바로 시작할 파일이 저장되고, 어떻게 시작하는지 알려 주는 짧은 답변을 받는다.

## 무엇을 물으면 되나

한 문장이면 되고, 다음 세 가지를 말하면 설계가 더 잘 맞는다.

| 말할 것 | 예 | 달라지는 것 |
|---|---|---|
| 용도 | "일단 테스트로", "운영에 쓸" | 시험용이면 돌아가는 최소 구성과 나중 단계로 미룬 이중화, 운영용이면 지금 필요한 이중화 |
| 가진 자원 | "VM 2대밖에 없는데", "Kubernetes가 이미 있어요" | 그 자원에 맞춘 설계이며, 말하지 않으면 VM 1대와 Docker Compose처럼 가장 단순한 플랫폼을 고르고 묻는다 |
| 규모 | "직원 300명", "2 TB 정도" | 크기와 늘릴 시점 |

```text
VM 2대밖에 없는데 Nexus로 사내 패키지 저장소 만들어 보고 싶어요 /infra-team
/infra-team 직원 300명이 재택근무할 때 운영에 쓸 VPN 서버 설계해 주세요
/infra-team review docs/redis-sentinel.md
```

말하지 않은 것은 기본값이 붙은 가정이 되어 문서에 적히고, 답변 끝에서 질문으로 묻는다.

실제로 돌아가는 것을 만들어 달라고 하면 동작하는 파일을 받는다.

```text
/infra-team 이 폴더에 방명록 웹앱 만들어줘
```

웹페이지는 두 번 클릭하면 열린다.

여럿이 데이터를 함께 쓰는 작은 앱은 설치할 것 없는 서버 파일 하나, 테스트, 백업 명령과 함께 만들고, 처음 켤 때부터 초대 주소를 받은 사내망의 동료가 함께 쓸 수 있다.

입력 양식, 실행 취소, 백업, 이름 등록과 로그인처럼 이런 제품에 공통인 부분은 `app-base.js`처럼 미리 시험해 둔 플러그인 파일이 맡으며, 검사 스크립트가 제품 옆에 놓으므로 같은 폴더에 함께 둔다.

직접 운영하는 리눅스 서버의 설계는 운영 기능도 같은 방식으로 받는다: `ops.sh`와 파일 세 개가 서버, 사이트, 컨테이너, 인증서를 감시하고 메일, 채팅, 전화로 알리며, 두 곳에 백업하고 매주 최신 백업을 복구해 보고, 사용자는 설정 파일 하나만 채운다.

답하기 전에 앱의 테스트를 돌리고, 브라우저로 휴대폰과 컴퓨터 크기에서 열어 주요 기능을 써 본다.

실제 사용자를 받을 때 `/infra-team 이 폴더를 2단계(실제 운영)로 올려줘`를 보내면 HTTPS, 배포 파일, 다른 곳에 두는 백업, 모니터링을 더한다.

## 무엇을 받나

**설계**는 여기서는 `internal-wiki-design.md`와 첫 단계에 적용할 파일 폴더이며 다음을 담는다.

- 가정한 규모, 월 비용, 첫 단계에 아직 없는 것을 담은 요약
- 가정과, 다르면 바뀌는 것
- 구성과 흐름 그림, 부분마다의 크기와 고른 이유와 바꿀 시점
- 처음부터 끝까지 일이 흐르는 과정, 누가 무엇을 할 수 있는지, 데이터와 비밀 값을 두는 곳
- 부분별 비용과, 단계마다 무엇이 되면 끝난 것인지 적은 구축 순서
- 운영: 업데이트와 되돌리기, 백업과 실제로 해 보는 복원, 알림, 자주 생길 일의 대처
- 잘못될 수 있는 일과 시험 방법, 다음 단계가 더하는 것
- PostgreSQL, MariaDB 같은 자체 DB를 쓰는 애플리케이션이면 테이블 명세서: 테이블마다 타입, NULL, 키, 기본값이 있는 컬럼, 인덱스, 예상 행 수, 보관 기간

**답변**은 실제 실행에서 일부를 줄인 것이다.

```text
사내 위키를 내 컴퓨터 한 대에서 시험해 볼 수 있게 설계 문서와 실행 파일을 만들었습니다. 오픈소스 위키 Wiki.js를
Docker로 띄우고, 비용은 0원입니다. 시험 인원은 5~10명으로 잡았습니다.

이렇게 정한 이유
- Wiki.js 2.5 + PostgreSQL 16: 직접 만들지 않고 이미 많이 쓰는 무료 위키를 씁니다. 나중에 회사 계정(SSO) 로그인을
  설정만으로 붙일 수 있습니다.
- Docker Compose 파일 하나: 설치와 삭제가 명령 한 줄이고, 나중에 서버로 옮길 때도 같은 파일을 그대로 씁니다.
- 처음에는 내 컴퓨터에서만 접속: 동료를 부를 때만 .env에서 사내망으로 엽니다.
- 백업과 복원을 먼저 시험: 복원이 되는 것을 확인한 뒤에 실제 내용을 넣기 시작합니다.

파일
- internal-wiki-design.md: 구축 순서, 권한, 운영 방법, 다음 단계
- internal-wiki/compose.yaml, env.example, backup.sh, restore.sh

답에 따라 설계가 바뀌는 질문
- 회사가 Google Workspace와 Microsoft 365 중 무엇을 쓰나요? 본 운영의 로그인 방식이 이것으로 정해집니다.
- 시험이 끝나면 본 운영으로 갈 건가요? 지금은 서버로 옮긴다고 보고 백업 파일로 내용을 옮기게 해 두었습니다.
…

시작하기: Docker Desktop을 설치한 뒤 아래 명령을 실행하세요.
cd internal-wiki && cp env.example .env && chmod +x backup.sh restore.sh
…
```

이 실행은 약 2분 걸렸다.

**검토**는 고친 파일을 원래 파일 옆에 써 주고, 결론, 무엇이 잘못되어 누구에게 어떤 일이 생기는지, 고칠 순서, 그대로 두어도 되는 것, 먼저 할 일을 짧게 답한다.

## 이어서 쓰기

- **질문에 답한다**: 같은 세션에서 "Azure AD가 있고 사용자는 80명이에요"처럼 답하면 문서가 그 자리에서 고쳐진다.
- **다음 단계로 올린다**: "운영용으로 올려 줘"라고 하면 같은 문서에 2단계를 쓴다.
- **직접 고친다**: 고친 뒤 `/infra-team review <문서>`로 고친 판을 검토한다.
- **가진 설계를 검토한다**: `/infra-team review docs/redis-sentinel.md`는 원본은 그대로 두고 그 옆에 고친 설계 `redis-sentinel-revised.md`를 저장하며, 바뀐 곳마다 표시가 있고 돌아가는 시스템에 적용하는 순서가 있다.
- **답변만 받는다**: 요청에 "파일 없이 답변만"을 붙이면 문제마다 고치는 방법을 한 줄로 답한다.
- **다른 눈으로 한 번 더 본다**: `--depth standard`나 "팀이 검토해줘"라고 하면 플랫폼, 네트워크, 보안, 안정성 아키텍트가 함께 보고, 스크립트가 모든 인용문을 설계와 대조한다.

## 모드와 옵션

모드와 profile은 요청에서 추론하며, 옵션으로 명시할 수 있다.

| 모드 | 요청 | 결과 문서 |
|---|---|---|
| `build` | 웹페이지, 앱, 스크립트처럼 실제로 돌아가는 것을 만들어 달라는 요청 | 동작하는 파일, 자체 서버가 있으면 `<topic>-design.md`도 |
| `plan` | 설계할 목표 | `<topic>-design.md` |
| `review`(파일이면 기본) | 검토할 설계, 변경, 설정 파일 | 원본 옆에 저장하는 고친 파일 `<design>-revised`와 짧은 답변 |
| `validate` | 곧 구축할 설계 | review와 같으며, 구축해도 되는지부터 답한다 |
| `audit` | 설계의 보안 | `<topic>-threat-model.md` |
| `compare` | 고를 선택지 | `<topic>-adr.md` |
| `migration` | 한 시스템에서 다른 시스템으로 옮기기 | `<topic>-migration-plan.md` |
| `incident` | 분석할 장애 | `<topic>-incident.md` |

| 옵션 | 값 |
|---|---|
| 깊이 | `quick`(한 번에, 2~7분, 기본값), `standard`(아키텍트 팀, 토큰을 몇 배 더 씀), `deep`(독립 감사자 추가) |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

```text
/infra-team plan --depth standard RTO 30분인 사내 API 인프라를 설계해줘
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
```

문서는 사용자가 지정한 폴더, 없으면 설계 옆이나 프로젝트 폴더, 홈 폴더에서 실행하면 `~/infra-team/`에 저장하며 기존 파일을 덮어쓰지 않는다.

작업하는 동안 단계마다 지금 무엇을 하는지와 얼마나 걸리는지를 한 문장으로 먼저 알린다.

파일을 쓰기 전에 폴더를 조회하고 쓸 이름을 검색하므로, hook이나 권한 확인으로 새 파일이나 수정 전에 묻는 환경도 그 검색을 이미 본 상태라 물을 것이 없다.

빌드 옆에 놓는 플러그인 파일은 Claude가 쓰지 않고 검사 스크립트가 복사하므로, 새 파일을 하나씩 확인하는 hook에는 보이지 않는다.

복사할 파일의 이름은 실행 전에 명령에 그대로 나오고, 이미 있는 파일은 바꾸지 않는다.

빌드는 마지막 파일을 쓴 뒤 검사 스크립트를 실행해 파일을 검사하고, 테스트를 돌리고, 컴퓨터에 이미 있는 브라우저(Chrome, Chromium, Edge, Brave)를 임시 프로필로 네트워크 없이 열어 써 보므로, 답변에 무엇을 확인했는지가 들어간다.

브라우저 단계를 건너뛰려면 `INFRA_TEAM_BROWSER=off`를 정하고, 브라우저가 없으면 답변에 열어 보지 않았다고 적는다.

오래 생각해서 풀 것을 규칙이 이미 담고 있어 스킬은 low 추론 강도로 일하며, 다른 강도는 `CLAUDE_CODE_EFFORT_LEVEL`로 정한다.

일반 요청보다 하는 일이 많아 대체로 토큰을 더 쓰는 대신 남는 일이 적으며, 아래는 최근 테스트 실행의 범위이다(`VERIFICATION.md`).

| 요청 | 일반 Claude Code 대비 토큰 | 실제로 쓰기까지 남은 일(일반 Claude Code가 이 플러그인의 몇 배인지) |
|---|---|---|
| 빌드 | 1.2~1.3배 | 2.3~3.6배 |
| 설계 | 0.9~1.1배 | 3.0~3.6배 |
| 검토 | 1.6~1.8배 | 2.1~3.6배 |

일반 Claude Code는 기본 설정으로 실행했고, 남은 일은 어느 쪽 결과인지 모르는 판정자의 추정이다.

두 쪽 모두 컴퓨터의 다른 플러그인과 hook을 켠 채 실행해 양쪽 비용이 함께 늘었으므로, 이것이 없는 환경에서는 토큰 비율이 더 높을 수 있다.

세션의 첫 명령에 묻는 환경은 그 명령에 한 번 묻는다.

조정할 수치가 있는 게임은 화면 없이 직접 플레이하는 테스트로 확인하고, 서버는 페이지가 보낸 점수나 합계를 그대로 저장하지 않고 직접 계산한다.

Helm values나 Kubernetes manifest처럼 파일로 적용하는 설계는 그 파일을 문서 옆에 함께 만든다.

## 쓰지 않는 경우

- 변경을 적용, 배포, 확장해야 할 때: 인프라에 쓰거나 운영하지 않는다.
- 애플리케이션 코드 검토가 필요할 때: 코드 diff가 아니라 인프라 설계를 읽는다.
- 승인이 필요할 때: Claude Code에서는 같은 세션이 쓰고 확인하므로 결과는 자체 검토이며, 독립 감사자와 런타임 증적을 갖춘 Codex 검토 실행기 `scripts/codex_review.py`만 승인할 수 있다.

## 설치

**Claude Code(플러그인):** Claude Code 안에서 다음 명령을 실행한다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

**Codex 또는 오프라인 Claude Code:** 체크아웃에서 설치한다.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex    # 오프라인이면 --platform claude
```

Claude 설치 방법은 하나만 쓴다: 플러그인이 이미 설치되어 있으면 스크립트는 설치를 거부한다.

검사기와 설치기는 Python 3.9 이상이 필요하다.

설치 뒤에는 새 세션을 연다.

명령은 Claude Code에서 `/infra-team`, 같은 이름의 다른 스킬이 있으면 `/infra-team:infra-team`, Codex에서 `$infra-team`이다.

## 업데이트

터미널에서 다음을 실행하고 새 세션을 연다.

```bash
claude plugin marketplace update infra-team
claude plugin update infra-team@infra-team
```

이미 열려 있던 세션은 업데이트 전 버전으로 계속 실행된다.

그런 세션에서 실행하면 답변 끝에 새 버전이 설치되어 있다는 줄이 붙는다.

버전마다 바뀐 것은 [변경 기록](CHANGELOG.md)에 있다.

## 더 보기

- [안내](docs/guide.ko.md): 요청이 처리되는 길, 팀이 설계를 따라가는 방식, 내장 스크립트가 확인하는 것, 답변의 각 부분을 읽는 법, OS별 설치
- [검증 기록](VERIFICATION.md): 측정한 모든 실행, 스킬 없이 쓴 Claude Code와의 블라인드 비교와 실패한 실행 포함

## 라이선스

[MIT](LICENSE)
