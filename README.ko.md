# Infra Team

[English](README.md) · [전체 안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md)

Claude Code 플러그인(`/infra-team:infra-team`)과 Codex 스킬(`$infra-team`)로 쓰는 **독립 실행형 읽기 전용 인프라 설계·검토 스킬**이다.
한 문장 요청이나 설계 파일을 주면 범위와 수용 기준을 정리한다.
이어서 역할별 검토를 병렬로 실행하고, 고정한 후보를 독립 감사자가 확인한 뒤, APPROVE·CONDITIONAL·REJECT 판정과 우선순위가 붙은 수정 목록을 돌려준다.

## 설치

### Claude Code: 플러그인

Claude Code 세션 안에서 다음 두 명령을 입력한다.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Claude Code 2.1.275 이상에서는 `/plugin install infra-team --marketplace MSeokPark/infra-team` 한 줄로도 설치할 수 있다.
플러그인으로 설치하면 `/infra-team:infra-team <인자>`로 호출한다.
에이전트 이름에는 `infra-team:infra-principal-architect`, `infra-team:infra-design-auditor`처럼 접두어가 붙는다.

### Codex와 오프라인 설치: 설치 스크립트

정책 검사기와 설치기는 Python 3.9 이상, `validate.py`·`codex_review.py`·`run_eval.py`와 테스트는 Python 3.11 이상이 필요하다.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex
```

`--platform claude`는 오프라인·폐쇄망용으로 남아 있으며, 이때는 `/infra-team`으로 호출하고 에이전트 이름에 접두어가 붙지 않는다.
Claude에서는 한 가지 방법만 쓴다.
같은 설정 디렉터리에 플러그인이 설치돼 있으면 스크립트가 설치를 거부한다.

옵션은 다음과 같다.
- `--scope project --root <저장소>`: 특정 저장소 하나에만 설치한다.
- `--core-only`: 전문가 역할 없이 핵심 역할만 설치한다.

설치 후에는 `update`, `uninstall`, `status`를 쓸 수 있다.
설치가 중간에 끊겼으면 `install --repair`로 복구한다.
설치한 뒤에는 새 세션을 시작한다.

## 사용

```text
/infra-team:infra-team plan --depth quick 30분 RTO의 내부 API 인프라를 설계해줘.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team validate --profile air-gapped docs/
```

스크립트로 설치했다면 `/infra-team`을, Codex에서는 `$infra-team`을 같은 인자와 함께 쓴다.

| 구분 | 값 |
|---|---|
| 모드 | `plan`, `review`, `audit`, `compare`, `migration`, `incident`, `validate` |
| 깊이 | `quick`, `standard`(기본), `deep` |
| 프로필 | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |

읽기 전용으로 쓰면서 내장 검사기도 실행하려면 Claude Code 세션을 이렇게 시작한다.

```bash
claude --permission-mode plan --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

플러그인 에이전트에는 `permissionMode`가 없으며(Claude Code가 플러그인 에이전트에서는 무시한다), 읽기 전용은 `tools: Read, Grep, Glob`로 강제한다.

## 판정의 의미

| 경로 | 최고 판정 | 이유 |
|---|---|---|
| Claude Code (schema 1) | CONDITIONAL | 같은 세션이 보고서를 직접 쓰므로 자기신고다. 구조 검사를 모두 통과했는지는 `structural_decision`에 표시된다. |
| Codex 검토 실행기 (schema 2) | APPROVE | 런타임이 실행 ID를 직접 기록한다. 감사자는 작성자가 붙인 근거 등급을 보지 않고 최종 등급과 승인 점수를 정한다. |

FAIL이 하나라도 있으면 점수와 관계없이 REJECT다.
감사 check의 FAIL에는 반례(CONTRADICTED 근거 또는 인용한 HIGH 이상 OPEN 위험)가 필요하며, 없으면 UNKNOWN으로 낮아진다.
검사기는 보고서 구조와 일관성을 확인할 뿐, 근거가 사실인지는 검증하지 않는다.

| 종료 코드 | 의미 |
|---|---|
| 0 | APPROVE |
| 2 | CONDITIONAL |
| 3 | REJECT |
| 1 | 보고서에 적힌 판정이 계산된 판정과 다름 |
| 4 | 입력 오류 |

```bash
python3 scripts/validate.py check examples/blocked-review.json --profile default \
  --candidate examples/blocked-candidate.md --format markdown
```

## 더 보기

- [전체 안내](docs/guide.ko.md): OS별 설치, Codex 실행 기록(영수증), ECC/BMAD 연동, 배포
- 참고 문서: [강제 승인 조건](skills/infra-team/references/decision-gates.md), [보고서 계약](skills/infra-team/references/report-format.md), [평가](evals/README.md)
- 테스트: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`
