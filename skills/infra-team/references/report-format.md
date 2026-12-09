# 보고서 계약 / Report contract

[decision.json](../templates/decision.json)을 골격으로 사용한다.

JSON 계약은 언어와 무관하게 공통이다.

검증기를 호출할 때는 기대 프로필을 명시한다.

스냅샷은 동결한 후보 파일의 정확한 바이트로 계산하고, 그 파일을 검증기에 넘긴다.

| Field | Meaning / 의미 |
|---|---|
| `schema_version` | Integer 2 for Codex runtime receipts. Schema 1 reads existing or Claude Code reports / Codex 런타임 증적은 2, 기존 또는 Claude Code 보고서는 1 |
| `mode`, `depth`, `profile`, `specialists` | Selected route, with the short names of added roles (specialists, or designers such as `security`) / 경로와 추가한 역할(전문가 또는 `security` 같은 설계 역할)의 짧은 이름 |
| `routing` | 2 for the 2.0 team, which is the same for every mode; a report without it is checked against the 1.x per-mode table / 2는 모드와 무관한 2.0 팀 구성, 없으면 1.x의 모드별 표로 검사 |
| `coverage`, `lenses` | `lenses` when the principal's one run consolidates every listed lens; the default `roles` needs one run per routed role / `lenses`는 총괄의 한 실행이 나열한 관점을 모두 종합, 기본값 `roles`는 역할마다 실행 필요 |
| `snapshot` | Lowercase SHA-256 of the candidate / 후보 원본 바이트의 SHA-256 |
| `design_runs` | Map of completed native roles to distinct execution IDs; keys may be bare or `infra-team:`-prefixed / 완료 역할별 실행 ID, 키는 접두어 없는 이름 또는 `infra-team:` 접두어 이름 |
| `persistent_data` | Boolean, or null when unknown / 영속 데이터 범위 |
| `critical_claims` | List of `C01`-style IDs explained in the candidate / 후보에서 설명한 주장 |
| `evidence` | Map of IDs to evidence records / 근거 목록 |
| `audit` | null, or `role`, `run_id`, `snapshot`, `checks`, `evidence_classes` and `score` / 독립 감사 결과 |
| `risks` | Map of risk IDs to `severity`, `description`, `status` and optional `closure_evidence` |
| `score` | The author's claimed rubric score (reported as `claimed_score`); the schema 2 threshold uses `audit.score` / 작성자 제안 점수 |
| `reported_decision` | One of APPROVE, CONDITIONAL, REJECT / 기재된 판단 |
| `self_review` | Deep reports only: the principal's findings with the design line each quote was found on, the architects that replied and the paths it dropped / deep 보고서 전용: 인용문이 발견된 설계 줄 번호가 붙은 총괄의 발견 사항, 응답한 아키텍트, 버린 경로 |

## 근거 필드 / Evidence record

근거 레코드에는 `class`, `source_type`, `locator`, `scope`, `observation`, `date`(ISO 날짜), `checks`(게이트·프로필·주장 ID)가 들어간다.

등급별로 허용되는 출처 유형은 VERIFIED → test 또는 inspection, DOCUMENTED → official, upstream 또는 customer_policy, INFERRED → analysis, UNKNOWN → unavailable, CONTRADICTED → test, inspection, official, upstream 또는 customer_policy다.

test에는 `outcome`(PASS 또는 FAIL)도 필요하다.

실패한 test는 CONTRADICTED여야 한다.

영속 데이터가 범위에 있으면 G03을 통과시키는 test는 복원에 관한 것이어야 한다.

`test`로 표시된 프로필 조건은 시험 가능한 부분에 실제 test 근거가 필요하고, 나머지 제약은 별도 근거로 보완한다.

## 감사 판정 / Audit checks

`audit.role`은 `infra-design-auditor` 또는 `infra-team:infra-design-auditor`다.

`design_runs` 키와 `audit.role`은 접두어 없는 이름과 `infra-team:` 접두어 이름을 모두 허용하며, 검증기는 접두어를 제거해 비교한다.

같은 역할을 두 이름으로 동시에 쓰면 오류다.

감사 run ID는 모든 설계 run ID와 달라야 하고, 스냅샷은 후보와 일치해야 한다.

`audit.checks`의 각 항목은 `status`, `reason`, `evidence`(해당 check에 연결된 근거 ID)와 선택 필드 `risks`(인용한 위험 ID 목록)를 가진다.

항목을 빠뜨리면 UNKNOWN이다.

FAIL에는 반례가 필요하며, 해당 check에 연결된 CONTRADICTED 근거가 있거나 `risks`가 심각도 HIGH·CRITICAL·BLOCKER인 OPEN 위험 ID를 인용하고 그 check에 VERIFIED 또는 DOCUMENTED 근거를 함께 인용해야 한다.

G10의 FAIL은 Critical 또는 Blocker OPEN 위험만 뒷받침한다.

둘 다 없으면 검증기가 UNKNOWN으로 낮추고 "Unsupported FAIL downgraded to UNKNOWN: <check>" blocker를 남긴다.

`risks`에 존재하지 않는 위험 ID를 인용하면 검증 오류다.

유효한 PASS 항목의 예시는 테스트에서 볼 수 있다.

## 감사자 분류 / Auditor classification

`audit.evidence_classes`는 근거 ID를 등급에 대응시킨다.

최종 등급은 작성자와 감사자 중 낮은 쪽이므로, 감사자는 등급을 확인하거나 낮추거나 반증할 수 있지만 올릴 수는 없다.

어느 쪽이든 CONTRADICTED이면 CONTRADICTED가 되고, 감사자가 분류하지 않은 ID는 UNKNOWN으로 센다.

`audit.score`는 점수표의 8개 항목을 가지며 최종 등급에 대해 검증한다.

스키마 2 기준 점수는 작성자의 `score`가 아니라 `audit.score`를 쓴다.

`evidence_classes`가 없는 스키마 2 감사는 차단된다(`class_attestation: author`).

종결된 BLOCKER 또는 CRITICAL은 G10 태그가 붙은 VERIFIED 종결 근거를 참조해야 한다.

허용되는 위험 상태는 OPEN과 CLOSED다.

## 실행 증적 / Runtime receipts

검사기는 Python 3.9 이상에서 실행되며 로컬 입력만 읽는다.

스키마 2는 APPROVE 전에 별도의 `--runs` 영수증이 필요하다.

저장소의 Codex 검토 명령은 인증된 로컬 런타임에서 영수증을 직접 수집한다.

이 명령은 역할, 상위 스레드, 완료 상태와 서로 다른 검토·감사 턴을 확인한다.

검증기는 영수증을 후보 해시, 그리고 기재된 판정을 뺀 전체 보고서의 정규화 SHA-256과 비교한다.

실행기는 각 네이티브 검토자가 입력 전체를 되돌려 주었는지 확인하고, 설계 발견 사항을 영수증에 묶인 보고서에 보존한다.

작업 경로나 어시스턴트 서술에서 복사한 ID만으로는 충분하지 않다.

스키마 1은 기존 호출자와 Claude Code 보고서를 위해 `--legacy`로 명시하는 구조 검증으로 남아 있다.

같은 세션이 run ID, 근거 등급, 감사 상태를 직접 쓰므로, 검사기는 그 결과를 `self_attested`로 표시하고 판정을 CONDITIONAL로 제한한다.

`structural_decision`은 제한 전 구조 판정을 보여 주고, `approval_eligible`은 false다.

`--legacy`를 빠뜨리면 스키마 blocker가 추가된다.

스키마 1은 Codex 런타임 출처를 입증하지 않는다.

영수증 리플레이는 무결성만 확인하며 스키마 2 승인을 만들 수 없다.

Codex 실행기는 새로 로컬 수집할 때, 모든 필수 check와 점수 기준을 통과한 뒤에만 승인할 수 있다.

출처 진위, 시험 적합성과 범위는 원자료로 평가한다.

## 수정 방향 / Action guidance

결과에는 추가 입력 필드 없이 `next_actions`가 붙는다.

P0은 확인된 강제 게이트 실패를 나열한다.

P1은 검증 공백, 빠진 검토 전제 조건과 점수 보완 작업을 다룬다.

각 항목에는 check ID, 상태, 권장 담당 역할, 방향, 완료 기준과 연결된 근거가 들어간다.

G07은 상태가 일치하는 핵심 주장도 연결한다.

`--format markdown`은 같은 안내를 출력하며 검증 종료 코드를 유지한다.

이 제안은 게이트 상태, 판정 알고리즘, 네이티브 영수증 요건을 바꾸지 않는다.

| Exit | Meaning / 의미 |
|---|---|
| 0 | APPROVE |
| 1 | Reported decision differs from the computed decision / 기재된 판단이 계산된 판단과 다름 |
| 2 | CONDITIONAL |
| 3 | REJECT |
| 4 | Invalid input or wrong candidate digest / 입력 오류 또는 후보 해시 불일치 |
