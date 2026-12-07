# Infra Team

[English](README.md) · [전체 안내](docs/guide.ko.md) · [검증 기록](VERIFICATION.md)

Claude Code(`/infra-team`)와 Codex(`$infra-team`)용 **독립 실행형 읽기 전용 인프라 설계·검토 스킬**입니다. 한 문장 요청이나 설계 파일을 주면 범위와 수용 기준을 정리합니다. 이어서 역할별 검토를 병렬로 실행하고, 고정한 후보를 독립 감사자가 확인한 뒤, APPROVE·CONDITIONAL·REJECT 판정과 우선순위가 붙은 수정 목록을 돌려줍니다.

## 설치

Python 3.9 이상(Codex 검토 실행기는 3.11 이상)과 최신 Claude Code 또는 Codex CLI가 필요합니다.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform claude    # 또는 --platform codex
```

옵션은 다음과 같습니다.
- `--scope project --root <저장소>`: 특정 저장소 하나에만 설치합니다.
- `--core-only`: 전문가 역할 없이 핵심 역할만 설치합니다.

설치 후에는 `update`, `uninstall`, `status`를 쓸 수 있습니다. 설치가 중간에 끊겼으면 `install --repair`로 복구합니다. 설치한 뒤에는 새 세션을 시작하세요.

## 사용

```text
/infra-team plan --depth quick 30분 RTO의 내부 API 인프라를 설계해줘.
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team validate --profile air-gapped docs/
```

| 구분 | 값 |
|---|---|
| 모드 | `plan`, `review`, `audit`, `compare`, `migration`, `incident`, `validate` |
| 깊이 | `quick`, `standard`(기본), `deep` |
| 프로필 | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |

읽기 전용으로 쓰면서 내장 검사기도 실행하려면 Claude Code 세션을 이렇게 시작합니다.

```bash
claude --permission-mode plan --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

## 판정의 의미

| 경로 | 최고 판정 | 이유 |
|---|---|---|
| Claude Code (schema 1) | CONDITIONAL | 같은 세션이 보고서를 직접 쓰므로 자기신고입니다. 구조 검사를 모두 통과했는지는 `structural_decision`에 표시됩니다. |
| Codex 검토 실행기 (schema 2) | APPROVE | 런타임이 실행 ID를 직접 기록합니다. 감사자는 작성자가 붙인 근거 등급을 보지 않고 최종 등급과 승인 점수를 정합니다. |

FAIL이 하나라도 있으면 점수와 관계없이 REJECT입니다. 검사기는 보고서 구조와 일관성을 확인할 뿐, 근거가 사실인지는 검증하지 않습니다.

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
