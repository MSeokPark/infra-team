# Infra Team

[English](README.md) · [안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md) · [변경 기록](CHANGELOG.md)

**읽기 전용 인프라 설계와 설계 검토**를 위한 Claude Code 플러그인이자 Codex 스킬이며, 한 문장으로 묻거나 설계 파일을 가리키면 된다.

아키텍트 팀이 설계를 따라 변경, 트래픽, 접근, 장애 경로를 추적하고, 내장 스크립트가 모든 발견 사항을 설계 원문과 대조하며, 결과로 프로젝트에 저장된 설계 문서와 무엇을 만들고 무엇을 정하고 무엇이 남았는지 알려 주는 답변을 받는다.

> **신뢰 경계:** Claude Code에서는 같은 세션이 검토를 쓰고 검사기를 실행하므로, 결과는 **CONDITIONAL**로 제한되는 자체 검토다.
>
> 런타임 증적과 작성자의 근거 등급을 보지 않는 감사자를 갖춘 Codex 검토 실행기만 **APPROVE**에 이를 수 있다.
>
> 스크립트는 발견 사항이 설계에 근거하는지와 판정이 규칙을 따르는지를 확인할 뿐, 인프라가 실제로 동작하는지는 확인하지 않는다.

## 빠른 시작

Claude Code 안에서 설치하고 새 세션을 연다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

그다음 한 문장으로 묻는다.

```text
/infra-team 사내망에 Git 서버를 구축하려는데 설계해줘
```

프로젝트에 설계 문서가 저장되며, 여기서는 `git-server-design.md`다: 가정한 규모와 그 규모의 크기, 기본값을 적은 가정과 미결정 표 하나, 고르지 않은 대안과 바꿀 시점을 적은 결정, 토폴로지와 흐름, 보안과 접근, 운영, 장애와 시험 표, 구축 순서가 들어 있다.

답변은 설계부터 보여 준다(실제 실행에서 일부를 줄였다).

```text
사내 Git 서버를 내부망 전용 GitLab CE 18.x로 설계했습니다. GitLab 서버 VM 1대와 CI 작업을 돌리는 Runner VM 1대로
나누고, 인터넷에서 들어오는 접속은 없습니다. 규모는 사용자 약 200명, 저장소 약 1,000개를 가정했고, 이 숫자는 아직
확정되지 않은 기본값입니다.

설계 문서: /home/you/work/git-server-design.md

### 구성 요약
- 제품은 GitLab CE 18.x Omnibus, 단일 VM과 Runner VM 분리
- 접근은 HTTPS 443과 Git SSH 22, 관리 SSH는 2222로 분리
- 인증은 AD LDAP 로그인과 전원 2FA
- 백업은 야간 gitlab-backup과 비밀키 분리 보관

### 검토 팀이 미리 잡아 문서에 반영한 것 (12)
- 버전 미고정 업그레이드로 필수 정지점 건너뜀 ⇒ 버전 고정과 Upgrade Path 확인을 설계에 넣음
- VM 교체 시 동일 버전 패키지와 SSH host key 부재 ⇒ 복원용 파일을 함께 보관함
- 관리 SSH 이전 순서 오류로 관리자 잠김 ⇒ 구축 순서에 확인 후 해제를 넣음
…

### 정해 주셔야 할 것 (6)
- 허용 가능한 RPO와 RTO는 얼마입니까? — 기본값: RPO 24시간, RTO 4시간 — 다르면: 더 짧으면 백업 주기를 줄이거나 warm standby VM을 추가합니다
- CI에서 docker 이미지 빌드(DinD)가 필요합니까? — 기본값: 불필요 — 다르면: 격리된 전용 Runner VM을 추가합니다
…

### 남은 위험 (2)
- #1 중간 · 설계에 없음: 관리자 권한 오남용 → CE 감사 이벤트가 제한적 → 일부 설정 변경의 행위자를 로그로 특정하지 못함
  (가정: 사내 감사 정책이 관리자 행위별 상세 감사 기록을 요구함) ⇒ 애플리케이션 로그의 SIEM 전송을 유지하고, 상세 감사가
  의무라면 Premium 전환을 결정한다
…

팀 검토(아키텍트 4명이 경로 15개 추적): 자체 검토이며 독립 감사나 승인이 아님 (CONDITIONAL)
다음 단계: 위 질문에 답하면 문서를 고친다. 직접 고친 뒤에는 `/infra-team review /home/you/work/git-server-design.md`로 다시 검토한다.
검사 기록: /tmp/<scratch>/report.json
```

질문에 답하면 문서가 고쳐지고, 직접 고친 뒤에는 다시 검토할 수 있다.

## 가진 설계 검토하기

```text
/infra-team review docs/redis-sentinel.md
```

원본 설계는 그대로 두고, 개정본은 그 옆에 `redis-sentinel-revised.md`로 저장되며, 맨 위의 변경 표와 함께 바뀌거나 추가된 줄마다 표시가 붙는다.

답변은 먼저 고칠 것부터 보여 준다(스킬의 지시문을 보지 않은 작성자가 쓴 설계로 한 실제 실행에서 일부를 줄였다).

```text
개정본: /home/you/work/docs/redis-sentinel-revised.md

**REJECT: 이대로 구축하면 깨지는 문제 4건** (자체 검토, 독립 감사 아님, 승인 아님)

### 먼저 고칠 것 (4)
| # | 원문 | 무엇이 깨지나 | 고칠 내용 | 개정본 |
|---|---|---|---|---|
| 1 | 32행 `TCP 6379만 허용, 그 외 노드 간 포트는 거부` | 치명 · 서비스 중단: zone-a 장애 → Sentinel 간 26379 투표가 방화벽에 막힘 → 자동 failover가 일어나지 않음 | redis 노드 상호 허용 규칙에 TCP 26379를 추가한다. | 51행 |
| 2 | 20행 `'min-replicas-to-write 2'` | 치명 · 서비스 중단: replica 1대가 빠짐 → master가 쓰기를 거부하고 failover도 없음 | min-replicas-to-write를 1로 낮춘다. | 7행 |
| 4 | 47행 `기존 '/var/lib/redis' 데이터 디렉터리를 그대로 사용해` | 높음 · 변경·롤백 불가: 7.2.5가 새 형식 RDB를 기록 → 6.2.14가 읽지 못함 → 15분 롤백 불가 | 업그레이드 전 6.2 RDB를 보관하고, 24시간 동안 6.2.14 대기 노드를 롤백 원본으로 쓴다. | 사용자 결정 필요 |
…

### 그다음 고칠 것 (4)
…

### 요구사항: 원안과 개정본
| 요구사항 | 원안 | 개정본 |
|---|---|---|
| R1 (가용성): 단일 zone 장애 시 30초 이내에 자동… | 미충족 (#1, #2) | 수정 문구 있음, 51, 7행 |
| R2 (복구): 저장 데이터는 재생성 가능한 세션·캐시이며 손실 허용… | 충족, 41행 | 유지, 68행 |
| R4 (변경): 버전 업그레이드는 쓰기 중단 30초 이내의 rolling… | 미충족 (#4, #2) | 사용자 결정 필요 |
…

### 일부러 그대로 둔 것 (4)
- 19행: 3개 zone에 Sentinel을 하나씩 두고 quorum 2로 zone 하나를 잃어도 과반이 남습니다.
- 21행: 32GiB VM에서 BGSAVE fork의 copy-on-write 여유를 남깁니다.
…

아키텍트 4/4명 응답 · 설계 점검 6개: 통과 0, 실패 6, 미정 0 · 개정본: 지적 12건 중 11건 수정 문구 있음, 원문 37줄 중 33줄 유지 · 1건은 사용자 결정 필요
검사 기록: /tmp/<scratch>/report.json
```

## Claude Code에 그냥 물어볼 때와 다른 점

스킬 없이 물어도 Claude Code는 좋은 설계자이자 검토자이고 문제를 찾는 능력은 스킬과 같으며, 차이는 돌려받는 결과물에 있다.

아래 실행은 모두 이 컴퓨터의 hook과 플러그인을 끄고 표시가 없으면 방식마다 한 번씩 했으며, 계획은 3.0.1, 검토는 3.0.0으로 쟀고, 실패한 실행을 포함한 전체 결과는 [VERIFICATION.md](VERIFICATION.md)에 있다.

**한 문장 계획**, 3.0.1을 위해 미리 공개하지 않은 요청 세 개(S3 호환 오브젝트 스토리지, 중앙 로그 수집, RabbitMQ)에서:

| | 스킬 없는 Claude Code | infra-team |
|---|---|---|
| 받는 것 | 채팅 답변이 곧 설계, 793~1,105단어 | 프로젝트에 저장된 설계 문서 1,186~1,488단어와 441~530단어 답변 |
| 경험 많은 엔지니어가 기대하는 함정(요청마다 8개), 블라인드 평가자 둘 모두가 처리했다고 본 것 | 24개 중 9개 | 24개 중 17개 |
| 구축 순서, 크기 값 | 3개 중 2개, 1~14개 | 3개 중 3개, 13~23개 |
| 블라인드 평가자의 선택, 제품을 운영해 본 엔지니어로서 | 6명 중 0명 | 6명 중 6명 |
| 블라인드 평가자의 선택, 질문한 입문자로서 | 6명 중 1명 | 6명 중 5명 |
| 입력 토큰, 턴, 시간 | 0.09M, 2턴, 약 1분 | 0.25~0.30M, 3~4턴, 약 4분 |

3.0.0의 요청(Keycloak, Harbor, Vault)에서는 사람이 세었을 때 스킬 없는 Claude Code가 함정 24개를 모두, 스킬이 23개를 처리했고, 평가자가 짚은 스킬 설계의 빈 곳, 곧 ID 제공자의 클라이언트 설정과 자기가 공급하는 클러스터에 기대는 비밀 관리 서비스 같은 것을 3.0.1에서 각각 규칙으로 만들었다.

평가자는 스킬의 문서에서 크기와 늘릴 시점, 기본값이 붙은 가정, 단계마다 확인이 붙은 구축 순서, 장애 시험, 클라이언트가 붙는 방법을 높이 샀고, 스킬 없는 Claude Code는 읽기 쉽다는 점을 높이 샀다.

스킬 설계에서도 한 포트에 서비스 두 개를 둔 것, 쓰는 중인 로그 저장소를 파일로 백업하는 것 같은 제품 오류가 여전히 나왔고, 평가자 대부분이 채팅 답변의 검토 과정 용어를 입문자가 쓸 수 없는 것으로 꼽았다.

**검토**, 결함과 일부러 건전하게 둔 선택을 심어 둔 미공개 설계 세 개에서:

| | 스킬 없는 Claude Code | infra-team |
|---|---|---|
| 심어 둔 결함 지목 | 13개 중 13개 | 13개 중 12개, 놓친 설계를 다시 실행하자 지목 |
| 개정 설계에서 고친 결함, 사람이 확인 | 13개 중 13개 | 13개 중 12개 |
| 개정 설계에 남은 원본 줄 | 48~67% | 88~91% |
| 원본 대비 개정 설계 길이 | 4.2~4.8배 | 2.2~2.7배 |
| 일부러 건전하게 둔 선택 유지 | 7개 중 3개 | 7개 중 7개, HIGH로 지적한 것 없음 |
| 발견 사항마다 설계 줄, 인용문 확인 | 없음 | 모든 발견 사항 |
| 판정 | 모델의 판단 | 발견 사항에서 규칙으로 계산, CONDITIONAL이 상한 |
| 입력 토큰, 턴 | 0.15~0.16M, 3턴 | 0.26~0.28M, 3턴 |

가정과 그 가정을 바꿀 질문이 붙은, 바로 구축할 설계 문서를 원하거나 자기 설계를 결함만 고치고 건전한 부분은 그대로 돌려받고 싶을 때 스킬을 쓰고, 빠른 의견이나 새로 다시 쓴 설계를 토큰의 3분의 1에서 2분의 1로 얻고 싶을 때는 Claude Code에 직접 묻는다.

## 스크립트가 강제하는 것

| 규칙 | 효과 |
|---|---|
| 모든 발견 사항은 설계를 인용한다 | 설계 단어가 끊김 없이 이어진 인용문이 아니면 복사할 가장 가까운 줄을 보여 주며 멈춘다 |
| Critical은 사건 하나로 유실, 침해, 중단에 이르는 것이다 | 그 밖의 Critical은 HIGH로, 명시된 줄에서 가정이 필요한 경로는 MEDIUM으로 센다 |
| FAIL에는 check를 무너뜨리는 발견 사항이 필요하다 | 없으면 UNKNOWN이므로 세부 누락만으로 설계를 거부하지 않는다 |
| PASS에는 설계 자체의 문구가 필요하다 | 없으면 UNKNOWN이며, 구현 check는 시험과 승인을 위해 열어 둔다 |
| 수정은 작성한 문서에 있어야 한다 | 발견 사항마다 수정이 들어간 문서 줄이나 수정이 없다는 것을 보여 준다 |
| 문서에 반영했다고 보여 주는 함정은 문서에 있어야 한다 | 스크립트가 대책 문구를 찾은 경로만 보여 준다 |
| 개정 설계는 작성자의 글을 남긴다 | 바뀌거나 사라진 원본 줄을 센다 |
| ID가 붙은 요구사항과 주장은 모두 추적한다 | MET에는 설계 문구가, MISS에는 발견 사항이 필요하고 그 밖은 GAP이며, 검토가 빠뜨린 ID는 추적되지 않았다고 출력한다 |
| 일부러 둔 선택을 확인한다 | 설계에 있어야 하고, 같은 줄에 HIGH 이상 발견 사항이 있으면 빼며, 개정본이 바꾸면 표시한다 |

## 동작 방식

아키텍트마다 설계에 적힌 내용을 따라 한 종류의 경로를 한 단계씩 따라가고 그 끝을 보고한다.

| 관점 | 추적하는 경로 |
|---|---|
| principal(세션) | 요구사항에서 그것을 충족하는 설계 부분까지 |
| platform | 변경: 설치, 업그레이드, 설정 변경, 롤백 |
| network | 패킷: 인그레스, 서비스 간, DNS, 이그레스 |
| security | 신원: 누가 무엇에 접근하고 읽고 바꿀 수 있는가 |
| reliability | 장애: 무엇을 잃고 어디에서 복구하는가 |

GPU, 데이터베이스, 스토리지, 클라우드, 암호, 비용 관점은 profile이나 `--with <lens>`로 합류한다.

경로는 LOSS, BREACH, OUTAGE, STUCK, MISS, GAP 중 하나로 끝나며, 설계에 적힌 것과 평범한 사건 하나만 쓸 수 있다.

경로에 그 밖의 것이 필요하면 가정이 되고, 규모처럼 사용자만 알려 줄 수 있는 사실은 문서가 쓴 기본값과 함께 질문이 된다.

## 깊이와 비용

| 깊이 | 실행 주체 | 실측(3.0.x, hook 끔) |
|---|---|---|
| quick | 세션이 모든 관점을 혼자 | 입력 토큰 0.16~0.17M, 3턴, 약 1.5~2분 |
| standard(기본) | 관점마다 아키텍트 하나, 그다음 세션 | 검토 0.26~0.28M, 3턴, 약 3.5~4.5분, 계획 0.24~0.30M, 3~4턴, 약 3~4분 |
| deep | standard 팀과 독립 감사자, 게이트 보고서 | 3.x에서는 아직 측정하지 않았다 |

입력 토큰은 대부분 캐시 읽기다.

같은 방식으로 재면 2.1.0의 비용도 거의 같으며, 2.1.0에 발표한 더 큰 숫자에는 이 컴퓨터의 hook 재시도가 들어 있었다.

## 모드

| 모드 | 요청 | 결과 문서 |
|---|---|---|
| `plan` | 설계하거나 구축할 목표 | `<topic>-design.md` |
| `review`(파일이면 기본) | 검토할 설계나 변경 | 설계 옆의 `<design>-revised.md` |
| `validate` | 곧 구축할 설계 | 설계 옆의 `<design>-revised.md` |
| `audit` | 설계의 보안 | `<topic>-threat-model.md` |
| `compare` | 고를 선택지 | `<topic>-adr.md` |
| `migration` | 한 시스템에서 다른 시스템으로 옮기기 | `<topic>-migration-plan.md` |
| `incident` | 분석할 장애 | `<topic>-incident.md` |

문서는 사용자가 지정한 폴더, 없으면 설계 옆이나 프로젝트 폴더에 저장하며 기존 파일을 덮어쓰지 않고, 검사 기록은 세션의 scratch 디렉터리에 남는다.

모드와 profile은 요청에서 추론하며, 옵션으로 명시할 수 있다.

```text
/infra-team plan --depth quick RTO 30분인 사내 API 인프라를 설계해줘
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
$infra-team review --depth deep docs/upgrade.md
```

| 옵션 | 값 |
|---|---|
| 깊이 | `quick`, `standard`(기본), `deep` |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

## 쓰지 않는 경우

- 변경을 적용, 배포, 확장해야 할 때: 이 팀은 인프라에 쓰거나 운영하지 않는다.
- 애플리케이션 코드 검토가 필요할 때: 코드 diff가 아니라 인프라 설계를 읽는다.
- Claude Code만으로 승인이 필요할 때: Codex 검토 실행기 `scripts/codex_review.py`를 쓴다.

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

검사기와 설치기는 Python 3.9 이상, 나머지 도구는 Python 3.11 이상이 필요하다.

설치 뒤에는 새 세션을 연다.

명령은 Claude Code에서 `/infra-team`, 같은 이름의 다른 스킬이 있으면 `/infra-team:infra-team`, Codex에서 `$infra-team`이다.

## 2.x에서 올리기

- 터미널에서 `claude plugin marketplace update infra-team`, 그다음 `claude plugin update infra-team@infra-team`을 실행하면 3.0.0이 되며, 그 뒤에 새 세션을 연다.
- 이제 문서는 프로젝트에 저장되며, 계획은 `<topic>-design.md`, 개정본은 설계 옆의 `<design>-revised.md`이고, 검사 기록은 scratch 디렉터리에 남는다.
- 답변은 문서 경로 다음에 설계나 먼저 고칠 것부터 보여 주고, 팀 줄은 맨 끝에 온다.
- 검토 필드 `decisions`, `questions`, `open`은 새로 생긴 선택 항목이고, G10은 이제 항상 발견 사항에서 정해진다: [변경 기록](CHANGELOG.md)을 본다.

1.x에서 올리면 `--audit`은 계속 `--depth deep`을 뜻하고, 1.x가 저장한 보고서는 계속 1.x 경로 표로 검사한다.

## 더 보기

- [안내](docs/guide.ko.md): 검토 방식, 스크립트가 확인하는 것, 답변 읽기, OS별 설치, Codex 증적
- [게이트](skills/infra-team/references/decision-gates.md), [보고서 계약](skills/infra-team/references/report-format.md), [평가](evals/README.md)
- 검사: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## 라이선스

[MIT](LICENSE)
