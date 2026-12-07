# Report contract / 보고서 계약

Use [decision.json](../templates/decision.json) as the skeleton. The JSON contract is shared across languages. Provide the expected profile explicitly when invoking the validator. Compute the snapshot from the exact frozen candidate bytes, then pass that file to the validator.

| Field | Meaning / 의미 |
|---|---|
| `schema_version` | Integer 2 for Codex runtime receipts. Schema 1 reads existing or Claude Code reports / Codex 런타임 증적은 2, 기존 또는 Claude Code 보고서는 1 |
| `mode`, `depth`, `profile`, `specialists` | Selected route, with specialist short names / 경로와 전문가 짧은 이름 |
| `snapshot` | Lowercase SHA-256 of the candidate / 후보 원본 바이트의 SHA-256 |
| `design_runs` | Map of completed native roles to distinct execution IDs / 완료 역할별 실행 ID |
| `persistent_data` | Boolean, or null when unknown / 영속 데이터 범위 |
| `critical_claims` | List of `C01`-style IDs explained in the candidate / 후보에서 설명한 주장 |
| `evidence` | Map of IDs to evidence records / 근거 목록 |
| `audit` | null, or `role`, `run_id`, `snapshot`, `checks`, `evidence_classes` and `score` / 독립 감사 결과 |
| `risks` | Map of risk IDs to `severity`, `description`, `status` and optional `closure_evidence` |
| `score` | The author's claimed rubric score (reported as `claimed_score`); the schema 2 threshold uses `audit.score` / 작성자 제안 점수 |
| `reported_decision` | One of APPROVE, CONDITIONAL, REJECT / 기재된 판단 |

**Evidence record / 근거 필드.** `class`, `source_type`, `locator`, `scope`, `observation`, `date` (ISO date), `checks` (gate/profile/claim IDs). Valid source types by class are VERIFIED → test or inspection, DOCUMENTED → official, upstream or customer_policy, INFERRED → analysis, UNKNOWN → unavailable, CONTRADICTED → test, inspection, official, upstream or customer_policy. A test also needs `outcome` (PASS or FAIL). A failed test must be CONTRADICTED. For G03, the passing test must concern restoration when persistent data is in scope. Profile conditions marked `test` also require actual test evidence for the testable part, supplemented with evidence for the other constraints.

**Audit checks / 감사 판정.** The role is `infra-design-auditor`, the run ID must differ from all design runs, and the snapshot must match. Each check maps to `status`, `reason`, and `evidence` (IDs linked to that check). Omission yields UNKNOWN. For valid PASS entry examples, see the tests.

**Auditor classification / 감사자 분류.** `audit.evidence_classes` maps evidence IDs to a class. The final class is the lower of the author's and the auditor's, so the auditor can confirm, lower or contradict but never raise a class; CONTRADICTED from either side wins, and an unclassified ID counts as UNKNOWN. `audit.score` has the eight rubric items and is checked against those final classes; the schema 2 threshold uses it, not the author's `score`. A schema 2 audit without `evidence_classes` is blocked (`class_attestation: author`). 최종 등급은 작성자와 감사자 중 낮은 쪽이며, 승인 점수는 감사자 점수다. A closed BLOCKER or CRITICAL must reference VERIFIED closure evidence tagged G10. Allowed risk statuses are OPEN and CLOSED.

The checker runs with Python 3.9+ and reads local input only. Schema 2 requires a separate `--runs` receipt before APPROVE. The repository’s Codex review command captures it directly from its authenticated local runtime. It validates role, parent thread, completion and distinct review and audit turns. The validator compares the receipt against the candidate hash and a canonical SHA-256 of the full report except its claimed decision. The runner also checks that each native reviewer echoed the complete input and preserves design findings in the receipt-bound report. A task path or an ID copied from an assistant’s narrative is insufficient.

Schema 1 retains explicit legacy structural validation for existing callers and Claude Code reports with `--legacy`. The checker labels that result `self_attested` and caps the decision at CONDITIONAL, because the same session writes the run IDs, evidence classes and audit statuses; `structural_decision` reports the uncapped structural result and `approval_eligible` is false. Omitting `--legacy` adds a schema blocker. It does not establish Codex runtime provenance. A receipt replay checks integrity and cannot create a schema 2 approval. The Codex runner can approve only during fresh local capture, after all required checks and scoring thresholds pass. Assess source authenticity, test relevance and coverage against original artifacts.

**Action guidance / 수정 방향.** The result adds `next_actions` without requiring additional input fields. P0 lists confirmed hard-gate failures. P1 covers verification gaps, missing review prerequisites, and scoring work. Each entry includes the check ID, status, suggested owner role, direction, acceptance criterion, and linked evidence. G07 also links status-matching critical claims. `--format markdown` renders the same guidance and preserves validation exit codes. The suggestions never change gate status, the decision algorithm, or the native receipt requirements.

| Exit | Meaning / 의미 |
|---|---|
| 0 | APPROVE |
| 1 | Invalid input, mismatch with the computed decision or wrong candidate digest / 입력 또는 판단 불일치 |
| 2 | CONDITIONAL |
| 3 | REJECT |
