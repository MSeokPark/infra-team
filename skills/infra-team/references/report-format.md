# Report contract / 보고서 계약

Use [decision.json](../templates/decision.json) as the skeleton. The JSON contract is shared across languages. Provide the expected profile explicitly when invoking the validator. Compute the snapshot from the exact frozen candidate bytes, then pass that file to the validator.

| Field | Meaning / 의미 |
|---|---|
| `schema_version` | Integer 1 / 정수 1 |
| `mode`, `depth`, `profile`, `specialists` | Selected route, with specialist short names / 경로와 전문가 짧은 이름 |
| `snapshot` | Lowercase SHA-256 of the candidate / 후보 원본 바이트의 SHA-256 |
| `design_runs` | Map of completed native roles to distinct execution IDs / 완료 역할별 실행 ID |
| `persistent_data` | Boolean, or null when unknown / 영속 데이터 범위 |
| `critical_claims` | List of `C01`-style IDs explained in the candidate / 후보에서 설명한 주장 |
| `evidence` | Map of IDs to evidence records / 근거 목록 |
| `audit` | null, or `role`, `run_id`, `snapshot` and `checks` / 독립 감사 결과 |
| `risks` | Map of risk IDs to `severity`, `description`, `status` and optional `closure_evidence` |
| `score` | null, or all eight rubric items with `points`, `reason`, `evidence` |
| `reported_decision` | One of APPROVE, CONDITIONAL, REJECT / 기재된 판단 |

**Evidence record / 근거 필드.** `class`, `source_type`, `locator`, `scope`, `observation`, `date` (ISO date), `checks` (gate/profile/claim IDs). Valid source types by class are VERIFIED → test or inspection, DOCUMENTED → official, upstream or customer_policy, INFERRED → analysis, UNKNOWN → unavailable, CONTRADICTED → test, inspection, official, upstream or customer_policy. A test also needs `outcome` (PASS or FAIL). A failed test must be CONTRADICTED. For G03, the passing test must concern restoration when persistent data is in scope. Profile conditions marked `test` also require actual test evidence for the testable part, supplemented with evidence for the other constraints.

**Audit checks / 감사 판정.** The role is `infra-design-auditor`, the run ID must differ from all design runs, and the snapshot must match. Each check maps to `status`, `reason`, and `evidence` (IDs linked to that check). Omission yields UNKNOWN. For valid PASS entry examples, see the tests. A closed BLOCKER or CRITICAL must reference VERIFIED closure evidence tagged G10. Allowed risk statuses are OPEN and CLOSED.

The validator reads local input only. It checks report consistency and the candidate hash. Humans or the reviewing agent must verify true provenance, execution identity, test relevance and completeness against original artifacts.

| Exit | Meaning / 의미 |
|---|---|
| 0 | APPROVE |
| 1 | Invalid input, mismatch with the computed decision or wrong candidate digest / 입력 또는 판단 불일치 |
| 2 | CONDITIONAL |
| 3 | REJECT |
