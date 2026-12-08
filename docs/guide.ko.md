# Infra Team · 전체 안내

[English](guide.md) · [검증 기록](../VERIFICATION.md)

[설치](#infra-team-설치-및-등록) · [단독 실행](#infra-team-단독-실행) · [모드와 산출물](#모드-역할-및-산출물) · [선택 연동](#ecc와-bmad-선택-연동)

## 어떤 스킬인가

Infra Team은 인프라를 설계하거나 운영 변경을 검토할 때 쓰는 **독립적인 읽기 전용 설계·검증 스킬**이다.

짧은 목표를 입력하면 범위, 요구사항, 수용 기준의 초안을 직접 정리한다.

기존 설계서나 로컬 저장소를 주면 플랫폼·네트워크·보안·신뢰성 관점에서 검토하고, 필요한 경우 별도 감사자가 승인 조건을 확인한다.

| 상황 | 결과 |
|---|---|
| 신규 인프라 설계, 기술 비교 | 요구사항, 최소 구성, 대안, 선택 근거 |
| Kubernetes·클라우드·DB 변경 검토 | 호환성, 장애·보안 위험, 검증·롤백 기준 |
| 운영 투입 가능 여부 판단 | 게이트별 근거, 미확인 항목, 판정 |

**Infra Team만 설치하면 시작할 수 있다.**

ECC, BMAD, 별도 PRD는 선택 사항이다.

검토 중에는 코드를 수정하거나 운영 환경을 변경하지 않는다.

## Infra Team 설치 및 등록

macOS·Windows 네이티브·Linux·WSL에서 최신 Claude Code 또는 Codex CLI가 필요하다.

정책 검사기(`policy.py`)와 설치기는 Python 3.9 이상, `validate.py`·`codex_review.py`·`run_eval.py`와 테스트는 Python 3.11 이상이 필요하다.

Python 패키지의 추가 설치는 필요하지 않다.

### Claude Code: 플러그인(기본)

이 저장소는 Claude Code 플러그인이며, 루트에 `.claude-plugin/plugin.json`과 `.claude-plugin/marketplace.json`이 있다.

Claude Code 세션 안에서 다음 두 명령을 입력한다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Claude Code 2.1.275 이상에서는 `/plugin install infra-team --marketplace MSeokPark/infra-team` 한 줄로도 설치할 수 있다.

설치한 뒤 새 세션에서 `/infra-team:infra-team <인자>`로 호출한다.

Claude 에이전트는 `agents/`에 있어 플러그인이 자동으로 찾으며, 이름에는 `infra-team:infra-principal-architect`, `infra-team:infra-design-auditor`처럼 접두어가 붙는다.

플러그인 에이전트에는 `permissionMode`가 없으며(Claude Code가 플러그인 에이전트에서는 무시한다), 읽기 전용은 `tools: Read, Grep, Glob`로 강제한다.

### Codex와 오프라인 Claude: 설치 스크립트

Codex 역할은 `adapters/codex/`에 있으며 설치 스크립트로 등록한다.

저장소를 복제하거나 [릴리스 ZIP](https://github.com/MSeokPark/infra-team/releases)을 내려받은 뒤 실행한다.

```bash
git clone https://github.com/MSeokPark/infra-team.git infra-team
cd infra-team
python3 scripts/validate.py --package
python3 scripts/install.py install --platform codex --dry-run
python3 scripts/install.py install --platform codex
python3 scripts/install.py status --platform codex
```

`--platform claude`는 플러그인 마켓플레이스에 접근할 수 없는 오프라인·폐쇄망용으로 남아 있다.

이 경로로 설치하면 `/infra-team`으로 호출하고, 에이전트 이름에 접두어가 붙지 않는다.

Claude에서는 한 가지 방법만 쓴다.

같은 설정 디렉터리에 플러그인이 설치돼 있으면 스크립트가 설치를 거부하므로, 먼저 `/plugin uninstall infra-team`을 실행하거나 플러그인을 유지한다.

기본 설치 범위는 사용자 계정이며 핵심 6개와 선택 전문가 6개를 등록한다.

`--core-only`로 핵심만 설치할 수 있지만, 선택한 프로필이나 작업에 필요한 전문가가 없으면 해당 검토는 미완료다.

한 저장소에만 등록하려면 `--scope project --root /path/to/target-repository`를 붙인다.

설치가 중간에 끊겼으면 `install --repair`로 복구한다.

| 플랫폼(스크립트 설치) | 사용자 스킬 | 사용자 에이전트 | 프로젝트 등록 |
|---|---|---|---|
| Claude Code | `~/.claude/skills/infra-team/SKILL.md` | `~/.claude/agents/infra-*.md` | `.claude/skills/infra-team/`, `.claude/agents/` |
| Codex | `~/.agents/skills/infra-team/SKILL.md` | `~/.codex/agents/infra-*.toml` | `.agents/skills/infra-team/`, `.codex/agents/` |

사용자 범위의 설정 위치는 `CLAUDE_CONFIG_DIR`와 `CODEX_HOME`을 따르고, `--root`를 주면 격리된 루트 밑의 표준 경로를 사용한다.

프로젝트 설정과 중복 정의를 확인한 뒤 신뢰할 수 있는 저장소에서만 프로젝트 에이전트를 로드한다.

한 프로젝트에서는 한 설치 범위만 쓰면 중복 선택을 피할 수 있다.

설치와 업데이트 후에는 새 세션에서 확인한다.

[Claude 플러그인](https://code.claude.com/docs/en/plugins) · [Claude 스킬](https://code.claude.com/docs/en/skills) · [Claude 서브에이전트](https://code.claude.com/docs/en/sub-agents) · [Codex 스킬](https://learn.chatgpt.com/docs/build-skills) · [Codex 서브에이전트](https://learn.chatgpt.com/docs/agent-configuration/subagents)

## OS와 클라우드별 설치

| 환경 | 설치 기준 |
|---|---|
| macOS·Linux | 위의 Python 요구 버전과 해당 OS의 Claude Code 또는 Codex CLI |
| Windows 네이티브 | PowerShell에서 `py -3` 사용, 사용자 경로는 `%USERPROFILE%` 기준 |
| WSL | 배포판 안의 Linux CLI와 `python3` 사용 |
| Red Hat 계열·Azure Linux | 기본 Python이 낮으면 `python3.11`처럼 지원 버전의 실행 파일을 지정 |
| Azure VM·다른 클라우드 | VM의 게스트 OS에 맞춰 설치, 클라우드 SDK 불필요 |

Windows PowerShell에서는 예시의 `python3`를 `py -3` 또는 사용 가능한 Python 실행 파일로 바꾼다.

```powershell
py -3 scripts/validate.py --package
py -3 scripts/install.py install --platform codex
py -3 scripts/install.py status --platform codex
```

경로에 공백이 있으면 `--root "C:\경로\대상 저장소"`처럼 따옴표로 묶는다.

Windows와 WSL을 함께 쓸 때는 각 환경에서 별도의 설치 경로를 사용한다.

스킬 본문과 정책·프로필은 OS 공통이며, 실제 모델 실행과 권한은 해당 운영체제를 지원하는 Claude Code 또는 Codex CLI에 따른다.

검증은 Windows·macOS·Ubuntu 네이티브 러너와 Debian·Fedora·Red Hat UBI 8/9/10·Azure Linux 3·Amazon Linux 2023·Alpine 컨테이너에서 실행한다.

네이티브 러너에서는 Claude Code와 Codex의 로그인 전 스킬 탐지까지 확인한다.

컨테이너 검증은 패키지와 설치 수명주기를 확인하며, 각 배포판의 로그인된 모델 실행은 별도 검증 항목이다.

## Infra Team 단독 실행

한 문장으로 목표와 중요한 제약을 알려주면 바로 시작하고, 기존 설계 검토가 필요하면 관련 파일 경로를 함께 넘긴다.

자료가 부족하면 제공된 범위에서 초안을 작성하고 미확인 조건과 다음 검증 항목을 표시한다.

| 요청 | 호출 예시 |
|---|---|
| 신규 설계 | `plan --depth quick 사내 API 인프라를 설계해줘. 복구 목표는 30분 이내야.` |
| 기존 설계 검토 | `review --profile kubernetes docs/upgrade.md의 호환성과 롤백 계획을 검토해줘.` |
| 운영 준비 검증 | `validate --profile air-gapped docs/를 기준으로 외부 레지스트리 의존성을 확인해줘.` |

**Claude Code**에서는 대상 디렉터리로 이동한 뒤 전용 세션을 연다.

```bash
claude --permission-mode plan --strict-mcp-config --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

세션에 `/infra-team:infra-team plan --depth quick 사내 API의 인프라 초안을 설계해줘`를 입력한다(스크립트로 설치했다면 `/infra-team`).

에이전트는 Read·Grep·Glob만 사용하고, 허용되는 셸 명령은 내장 검증기 실행용 `python3 -B …`뿐이다.

Claude Code 보고서는 자기신고이므로 최대 CONDITIONAL이다.

검증기를 실행하기 전에는 확인된 실패가 있으면 REJECT, 그 외 잠정 판단은 CONDITIONAL이다.

**Codex**에서는 상위 세션부터 읽기 전용으로 켠다.

```bash
codex --sandbox read-only --ask-for-approval never --disable apps --disable plugins
```

스킬 선택 메뉴에서 `infra-team`을 고르거나 `$infra-team plan --depth quick 사내 API의 인프라 초안을 설계해줘`를 입력한다.

권한 선택 UI가 있다면 위임 전에 읽기 전용을 선택한다.

Codex 에이전트는 상위 세션의 권한과 MCP를 상속하므로, 쓰기 가능한 MCP나 훅을 제외한 전용 환경이나 조직에서 승인한 읽기 전용 설정에서 실행한다.

[Codex 권한 문서](https://learn.chatgpt.com/docs/agent-approvals-security)

## 모드, 역할 및 산출물

| 모드 | 산출물 |
|---|---|
| `plan` | 신규 설계, 현행·최소 구성 대안과 ADR |
| `review` | 기존 설계 또는 저장소 검토 결과 |
| `audit` | 보안 통제, 위협 모델, 복구 근거와 독립 감사 |
| `compare` | 현행 포함 기술 비교와 채택 근거 |
| `migration` | 전환 단계, 중단 기준, 데이터 대조와 롤백 |
| `incident` | 장애 타임라인과 복구 검증 |
| `validate` | 설계와 구현 간 차이, 남은 시험 항목 |

주관 설계, 플랫폼, 네트워크, 보안, 신뢰성, 독립 감사가 핵심 6개 역할이다.

GPU, DB, 스토리지, 클라우드, 암호화, 비용 전문가는 필요할 때만 동원한다.

`quick`은 모드별 최소 구성, `standard`는 기본 구성, `deep`은 핵심 전체이며, 모든 깊이에서 독립 감사 누락은 승인을 차단한다.

프로필은 [일반](../skills/infra-team/profiles/default.json), [폐쇄망](../skills/infra-team/profiles/air-gapped.json), [금융권](../skills/infra-team/profiles/financial.json), [Kubernetes](../skills/infra-team/profiles/kubernetes.json), [AI 인프라](../skills/infra-team/profiles/ai-infrastructure.json)다.

금융권 프로필은 이전 설계의 고객 정책 예시이며 해당 요구가 적용되는 환경에서 사용한다.

```bash
python3 scripts/validate.py route migration --depth standard --profile kubernetes --with database
python3 scripts/validate.py check report.json --profile kubernetes --candidate candidate.md
```

종료 코드는 0 APPROVE, 2 CONDITIONAL, 3 REJECT, 1 보고 판단 불일치, 4 입력 오류다.

schema 1 보고서(Claude Code 경로)는 자기신고이므로 최대 CONDITIONAL로 제한되며, 구조 검사 통과 여부는 `structural_decision`에 표시된다.

APPROVE는 Codex 런타임 영수증이 있는 schema 2 보고서에서만 나온다.

schema 2에서는 작성자 등급을 보지 않은 독립 감사자가 근거별 등급과 8개 항목 점수를 매긴다.

최종 등급은 작성자와 감사자 중 낮은 쪽이고, 승인 기준 점수는 감사자 점수(`audit.score`)이며, 작성자 점수는 `claimed_score`로만 표시된다.

강제 조건 FAIL 한 건이면 100점이어도 반려한다.

감사 check의 FAIL에는 반례가 필요하며, 연결된 CONTRADICTED 근거나, 인용한 HIGH·CRITICAL·BLOCKER OPEN 위험과 그 check의 VERIFIED 또는 DOCUMENTED 근거가 없으면 UNKNOWN으로 낮아진다.

G10은 CRITICAL 또는 BLOCKER 위험만 인정한다.

필수 UNKNOWN, 검토·감사 누락, 후보 해시 미검증은 승인을 차단한다.

검증기는 보고서 일관성과 후보 파일 해시를 확인할 뿐 증거의 사실 여부를 검증하지 않으므로, 출처 진위, 실험 적합성, 감사 실행 주체는 원자료로 확인한다.

[승인 조건](../skills/infra-team/references/decision-gates.md) · [근거 정책](../skills/infra-team/references/evidence-policy.md) · [보고서 계약](../skills/infra-team/references/report-format.md) · [템플릿](../skills/infra-team/templates/)

[예시 보고서](../examples/decision.json)와 [예시 후보](../examples/candidate.md)로 검증을 실행할 수 있으며, 기대 결과는 CONDITIONAL이다.

```bash
python3 scripts/validate.py check examples/decision.json --profile default --candidate examples/candidate.md
```

## 검토 후 무엇을 바꿔야 하나

보고서에서 권고안을 현행·최소 변경안과 비교하고, 우선 수정할 대상과 이유를 확인할 수 있다.

검증기는 판정과 별개로 게이트 ID, 근거 ID, 권장 담당 역할, 다음 행동과 완료 기준을 출력한다.

| 결과 | 보고서가 알려주는 다음 단계 |
|---|---|
| P0 · G01 FAIL | 지원되는 버전 조합을 선택하고 정확한 버전과 대상 환경이 공식 지원 범위에 들어오는지 확인한다. |
| P1 · G03 UNKNOWN | 백업에서 실제로 복원하고 합의한 RPO·RTO 및 데이터 무결성 기준을 충족하는지 기록한다. |
| 독립 감사 또는 실행 증적 누락 | 동결 후보를 대상으로 별도 감사와 필요한 실행 기록을 확보한다. |

합성 예시에서 수정·검증 목록을 Markdown으로 확인할 수 있으며, 종료 코드는 반려를 뜻하는 3이다.

```bash
python3 scripts/validate.py check examples/blocked-review.json --profile default --candidate examples/blocked-candidate.md --format markdown
```

조치 목록은 검증 계획으로 사용하고, 추천 변경을 실제 환경에 적용하기 전에는 선행 조건, 중단 기준과 롤백 경로를 확인한다.

후보를 수정했다면 새 스냅샷과 근거로 다시 검토한다.

## Codex 실제 실행 기록으로 승인 검증

GitHub에서 복제한 저장소에서 로그인된 Codex CLI와 Python 3.11 이상으로 실행하며, 이 경로는 Codex CLI 0.171.0에서 검증했다.

```bash
python3 scripts/codex_review.py examples/synthetic-ready.json --profile default --candidate examples/synthetic-ready.md
```

실제 사용 시에는 동결한 후보 파일과 검토 범위·경로·근거가 담긴 JSON 보고서를 넘긴다.

입력 두 파일의 내용이 설정된 모델로 전달되므로 모델에 보낼 수 있는 자료만 사용한다.

검토 도구는 임시 읽기 전용 Codex 세션에서 설계 검토와 독립 감사 턴을 분리한다.

Codex가 반환한 에이전트 UUID, 역할, 상위 세션, 완료 상태를 대조하고 독립 감사자가 작성한 게이트 판정을 검증한다.

스키마 2에서 별도의 실행 증적이 빠지면 `APPROVE`를 차단한다.

90점 이상이어도 필수 게이트를 모두 통과해야 승인할 수 있고, 75–89점은 CONDITIONAL, 75점 미만은 REJECT다.

승인 기준 점수는 작성자 등급을 보지 않은 감사자가 매긴다.

2026-12-07 실행에서 합성 예제는 모든 게이트를 통과했지만 감사자 점수가 71점(작성자 주장 98점)이라 REJECT였다.

결과의 `report`와 `runs` 객체를 각각 파일에 보관하면 아래 명령으로 재검증할 수 있다.

```bash
python3 scripts/validate.py check report.json --profile default --candidate candidate.md --runs runs.json
```

저장된 실행 증적의 재검증은 무결성만 확인하며 새 승인을 내리지 않는다.

예시의 결과는 합성 자료에 대한 것이다.

## ECC와 BMAD 선택 연동

이 절은 ECC 또는 BMAD도 함께 쓰고 싶은 경우에만 참고한다.

이미 있는 ECC 기획안, BMAD 초안 또는 다른 팀의 PRD에서 필요한 범위와 수용 기준을 Infra Team에 붙여 넣을 수 있다.

Infra Team의 결과는 채팅에서 바로 확인하고, 구현팀에 공유하려면 승인된 ADR, 검증 조건과 롤백 기준을 원하는 도구나 팀에 전달한다.

Claude Code 세션 안에서 ECC를 등록하려면 다음 두 명령을 순서대로 입력한다.

```text
/plugin marketplace add https://github.com/affaan-m/ECC
/plugin install ecc@ecc
```

새 세션에서 `/ecc:dev-team`을 입력하며, 직접 복사해 등록한 ECC 스킬은 설치 방식에 따라 `/dev-team`으로 표시될 수 있다.

Codex에서는 터미널에서 다음 명령을 실행하고 목록에서 `ecc@ecc`를 확인한다.

```bash
codex plugin marketplace add affaan-m/ECC
codex plugin add ecc@ecc
codex plugin list --json
```

새 Codex 세션에서 `/skills` 또는 `$` 메뉴를 열고 ECC의 `dev-team`을 선택한다.

같은 플랫폼에 ECC를 설치할 때는 한 가지 등록 방식만 사용한다.

ECC는 플러그인을 활성화한 별도 세션에서 실행하고, Infra Team 전용 읽기 세션은 위의 실행 절차를 따른다.

[ECC 공식 설치 안내](https://github.com/affaan-m/ECC#claude-code-details) · [ECC Codex 플러그인 안내](https://github.com/affaan-m/ECC/blob/main/.codex-plugin/README.md) · [Claude Code 플러그인 스킬 명명법](https://code.claude.com/docs/en/skills)

## 다른 SKILL.md 스킬 등록

스킬 제공자가 플러그인 설치를 안내하면 해당 마켓플레이스 명령을 사용한다.

독립 스킬이라면 `SKILL.md`와 `references/` 같은 동봉 파일이 포함된 스킬 디렉터리 전체를 다음 위치에 둔다.

| 플랫폼 | 사용자 전체 | 프로젝트 한 곳 | 호출 |
|---|---|---|---|
| Claude Code | `~/.claude/skills/<skill>/SKILL.md` | `.claude/skills/<skill>/SKILL.md` | `/<skill>` |
| Codex | `~/.agents/skills/<skill>/SKILL.md` | `.agents/skills/<skill>/SKILL.md` | `/skills` 또는 `$` 메뉴 |

예를 들어 `my-skill/SKILL.md`가 들어 있는 폴더를 사용자 범위에 복사하려면 한 플랫폼을 골라 다음을 실행한다.

```bash
# Claude Code
mkdir -p ~/.claude/skills
test ! -e ~/.claude/skills/my-skill && test ! -L ~/.claude/skills/my-skill && cp -R /path/to/my-skill ~/.claude/skills/

# Codex
mkdir -p ~/.agents/skills
test ! -e ~/.agents/skills/my-skill && test ! -L ~/.agents/skills/my-skill && cp -R /path/to/my-skill ~/.agents/skills/
```

새 세션에서 스킬이 표시되는지 확인한다.

Infra Team은 스킬과 에이전트가 함께 필요하므로 Claude Code에서는 플러그인을, Codex에서는 이 저장소의 설치 스크립트를 사용한다.

## 업데이트와 제거

플러그인은 Claude Code의 `/plugin` 명령으로 업데이트하고 제거한다.

설치 스크립트는 설치에 사용한 플랫폼, 범위, 루트를 그대로 지정하고, 업데이트할 릴리스의 파일을 먼저 확보한다.

```bash
python3 scripts/install.py status --platform codex
python3 scripts/install.py update --platform codex --dry-run
python3 scripts/install.py update --platform codex
python3 scripts/install.py uninstall --platform codex --dry-run
python3 scripts/install.py uninstall --platform codex
```

설치 목록과 체크섬으로 관리 파일을 확인하며, 기존 ECC와 사용자 설정은 수정하지 않는다.

대상 경로에 기존 설치, 심볼릭 링크, 수정 파일, 관리 디렉터리 내 추가 파일이 발견되면 작업을 중단한다.

충돌 시에는 로컬 작업을 먼저 보존하고 원본 릴리스와 대조한다.

작업 중 쓰기 오류는 롤백하며, 프로세스 강제 종료 후에는 영향 경로를 확인하고 원본 패키지나 백업에서 복구하거나 `install --repair`로 다시 시도한다.

## GitHub 등록과 검증

GitHub Actions에서 네이티브 OS와 Linux 배포판 검증을 실행한다.

릴리스할 때는 Git 태그, 배포 ZIP 이름과 버전을 같게 맞춘다.

`python3 scripts/set_version.py <버전>`이 `VERSION`, `SKILL.md`, `.claude-plugin/plugin.json`, `marketplace.json`에 버전을 쓰고, CI는 `set_version.py --check`로 확인한다.

`render_adapters.py --check`는 생성된 에이전트 파일을 확인하고, `check_doc_style.py`는 문서가 한 줄에 한 문장과 평서형 종결을 지키는지 검사한다.

`check_doc_style.py`는 `validate.py --package`에서도 실행된다.

```bash
python3 scripts/render_adapters.py --check
python3 scripts/check_doc_style.py
python3 scripts/validate.py --package
python3 -m unittest discover -s tests -v
```

ECC 연계 방법은 [전달 계약](../skills/infra-team/references/ecc-integration.md)에 정리했다.
