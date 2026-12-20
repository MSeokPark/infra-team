# Infra Team

[English](README.md) · [안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md) · [변경 기록](CHANGELOG.md)

인프라를 설계하고 검토하는 Claude Code 플러그인이자 Codex 스킬로, 한 문장으로 물으면 바로 구축할 수 있는 설계 문서를, 가진 설계를 주면 문제를 고친 개정본을 돌려준다.

인프라에는 손대지 않고 문서만 읽고 쓴다.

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

3~5분 뒤 프로젝트에 설계 문서가 저장되고, 무엇을 만들지부터 알려 주는 답변을 받는다.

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

웹페이지는 열면 되는 파일 하나로 만든다.

데이터를 보관하는 작은 앱은 설치할 것 없는 서버 파일 하나, 테스트, 백업 명령과 함께 내 컴퓨터에서 바로 해 볼 수 있게 만든다.

실제 사용자를 받을 때 `/infra-team 이 폴더를 2단계(실제 운영)로 올려줘`를 보내면, 팀이 계획을 추적하고 검사한 뒤 HTTPS, 배포 파일, 다른 곳에 두는 백업, 모니터링을 더한다.

## 무엇을 받나

**설계 문서**는 여기서는 `internal-wiki-design.md`이며 다음 순서다.

- 플랫폼, 가정한 규모, 이번에 구축할 단계를 담은 요약
- 단계: 1단계 시험, 2단계 운영, 3단계 확장, 단계마다 크기, 다음 단계가 더하는 것, 넘어갈 시점
- 가정과 미결정 사항, 항목마다 쓴 기본값과 다르면 바뀌는 것
- 결정, 결정마다 고르지 않은 대안과 바꿀 시점
- 포트가 붙은 구성과 흐름, 보안과 접근, 그리고 위험마다 지금 막는 것과 어느 단계에서 더할 것을 적은 보안 표
- 사람과 다른 시스템이 붙는 방법과 각각 필요한 설정
- 운영: 업그레이드와 롤백(롤백으로 잃는 것 포함), 백업과 복원
- 통과 기준이 붙은 장애와 시험, 그리고 시작할 최소 설정이 붙은 구축 순서
- PostgreSQL, MariaDB 같은 자체 DB를 쓰는 애플리케이션이면 테이블 명세서: 테이블마다 타입, NULL, 키, 기본값이 있는 컬럼, 인덱스, 예상 행 수, 담긴 개인정보와 보존 규칙

**답변**은 실제 실행에서 일부를 줄인 것이다.

```text
테스트용이라서 사내망 VM 1대에 Docker Compose로 Wiki.js 2.5, PostgreSQL 16, Caddy(사내 인증서로 HTTPS 처리)를
올리는 가장 작은 구성으로 설계했습니다. 사용자 10–30명, 문서 수백 건 규모를 가정했고, 이중화는 2단계에서 더합니다.
대신 매일 암호화한 백업을 다른 호스트로 보내고, 사내망/VPN에서만 접속되게 막았습니다.

설계 문서: /home/you/work/internal-wiki-design.md

### 구성 요약
- VM 1대에 Docker Compose, 이미지는 digest로 고정
- Caddy가 사내 CA 인증서로 443 종단
- 1단계는 로컬 계정, SSO는 2단계
- 매일 암호화 덤프를 다른 호스트로, 7일 보존
…

### 설계에 미리 반영한 위험 (13)
- 업그레이드 실패 후 이전 태그로 되돌릴 수 없음 ⇒ 직전 덤프와 이전 digest로 롤백하는 절차를 문서에 넣음
- 로그와 첨부 증가로 디스크가 차서 DB 쓰기 중단 ⇒ 로그 순환과 사용률 알림 추가
…
외 8건도 모두 문서에 반영됨

### 정해 주셔야 할 것 (5)
- 위키에 기밀이나 개인정보를 올릴 예정인가요? — 기본값: 올리지 않음 — 다르면: SSO와 MFA, 감사 로그를 1단계에 포함
- VM을 Docker Compose로 띄우는 기본값이 맞나요, 아니면 사내 Kubernetes를 쓰나요? — 기본값: VM 1대 + Docker Compose — 다르면: Helm 차트와 PVC로 바꿈
…

### 다음 단계와 보안 강화 (6)
- 2단계: 다른 물리 호스트에 대기 VM, 목표 RTO 4시간
- 2단계: SSO(OIDC)와 MFA
- 2단계: 중앙 로그 30일 보존
- 3단계: 관리형 DB와 위키 다중화
…

### 남은 위험 (2)
- #1 낮음 · 설계에 없음: VM 장애 → 대기 VM 없음 → 수동 재구축과 복원까지 위키 중단 (가정: 가용성 목표가 정해지지 않음,
  1단계에서 감수) ⇒ 2단계에서 다른 물리 호스트에 대기 VM, 목표 RTO 4시간
…

판단: 위 기본값과 남은 위험을 받아들이면 이 단계를 만들어도 됩니다. 자동으로 한 검토이므로 운영을 맡을 사람이 최종 확인해야 합니다.

다음 단계: 위 질문에 답해 주시면 문서를 고칩니다. 직접 고친 뒤 다시 검토받으려면 `/infra-team review /home/you/work/internal-wiki-design.md`를 보내세요.
```

팀은 설계를 저장하기 전에 경로마다 따라가 보며, 이미 막은 위험은 목록으로, 남은 위험은 심각한 순서로 보여 준다.

결과는 CONDITIONAL이 상한인 자체 검토이며 승인과는 다르다.

## 이어서 쓰기

- **질문에 답한다**: 같은 세션에서 "Azure AD가 있고 사용자는 80명이에요"처럼 답하면 문서가 그 자리에서 고쳐진다.
- **다음 단계로 올린다**: "운영용으로 올려 줘"라고 하면 같은 문서에 2단계를 쓴다.
- **직접 고친다**: 고친 뒤 `/infra-team review <문서>`로 고친 판을 검토한다.
- **가진 설계를 검토한다**: `/infra-team review docs/redis-sentinel.md`는 원본을 그대로 두고 그 옆에 `redis-sentinel-revised.md`를 저장하며, 맨 위의 변경 표와 함께 바뀐 줄마다 표시가 붙고, 답변은 먼저 고칠 것을 원문 줄, 무엇이 깨지나, 고칠 내용, 개정본 줄과 함께 보여 준다.

## 모드와 옵션

모드와 profile은 요청에서 추론하며, 옵션으로 명시할 수 있다.

| 모드 | 요청 | 결과 문서 |
|---|---|---|
| `build` | 웹페이지, 앱, 스크립트처럼 실제로 돌아가는 것을 만들어 달라는 요청 | 동작하는 파일, 자체 서버가 있으면 `<topic>-design.md`도 |
| `plan` | 설계할 목표 | `<topic>-design.md` |
| `review`(파일이면 기본) | 검토할 설계나 변경 | 설계 옆의 `<design>-revised.md` |
| `validate` | 곧 구축할 설계 | 설계 옆의 `<design>-revised.md` |
| `audit` | 설계의 보안 | `<topic>-threat-model.md` |
| `compare` | 고를 선택지 | `<topic>-adr.md` |
| `migration` | 한 시스템에서 다른 시스템으로 옮기기 | `<topic>-migration-plan.md` |
| `incident` | 분석할 장애 | `<topic>-incident.md` |

| 옵션 | 값 |
|---|---|
| 깊이 | `quick`(혼자 한 번, 약 2분, 한두 문장 목표로 하는 설계의 기본), `standard`(아키텍트 팀, 3~5분, 검토와 파일이 있는 설계, 운영 수준을 요청한 설계의 기본), `deep`(독립 감사자 추가) |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

```text
/infra-team plan --depth quick RTO 30분인 사내 API 인프라를 설계해줘
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
```

문서는 사용자가 지정한 폴더, 없으면 설계 옆이나 프로젝트 폴더, 홈 폴더에서 실행하면 `~/infra-team/`에 저장하며 기존 파일을 덮어쓰지 않는다.

작업하는 동안 단계마다 지금 무엇을 하는지와 얼마나 걸리는지를 한 문장으로 먼저 알린다.

파일을 쓰기 전에 폴더를 조회하고 쓸 이름을 검색하므로, hook이나 권한 확인으로 새 파일이나 수정 전에 묻는 환경도 그 검색을 이미 본 상태라 물을 것이 없다.

테스트 파일이 있는 빌드는 마지막 파일을 쓴 뒤 검사 스크립트를 한 번 실행해 파일을 검사하고 테스트를 돌리므로, 답변에 테스트 통과 여부가 들어간다.

세션의 첫 명령에 묻는 환경은 그 명령에 한 번 묻는다.

조정할 수치가 있는 게임은 화면 없이 직접 플레이하는 테스트로 확인하고, 서버는 페이지가 보낸 점수나 합계를 그대로 저장하지 않고 직접 계산한다.

Helm values나 Kubernetes manifest처럼 파일로 적용하는 설계는 그 파일을 문서 옆에 함께 만든다.

## 쓰지 않는 경우

- 변경을 적용, 배포, 확장해야 할 때: 인프라에 쓰거나 운영하지 않는다.
- 애플리케이션 코드 검토가 필요할 때: 코드 diff가 아니라 인프라 설계를 읽는다.
- 승인이 필요할 때: Claude Code에서는 같은 세션이 검토를 쓰고 확인하므로 결과는 자체 검토이며, 독립 감사자와 런타임 증적을 갖춘 Codex 검토 실행기 `scripts/codex_review.py`만 승인할 수 있다.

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

- [안내](docs/guide.ko.md): 팀이 설계를 따라가는 방식, 내장 스크립트가 확인하는 것, 답변의 각 부분을 읽는 법, OS별 설치
- [검증 기록](VERIFICATION.md): 측정한 모든 실행, 스킬 없이 쓴 Claude Code와의 블라인드 비교와 실패한 실행 포함

## 라이선스

[MIT](LICENSE)
