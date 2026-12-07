# Evidence and decision policy

Record each key claim under a `C01`-style ID with exact versions, environment, observation, date and a source locator. Pin links to versions, commits, policy revisions or test records. Remove secrets. Documentation supports the scope it names. Data about a live environment must come from an authorized, supplied observation.

| Evidence class | Meaning |
|---|---|
| VERIFIED | Actual inspection or executed test with recorded outcome |
| DOCUMENTED | Applicable official source, upstream code or approved customer policy |
| INFERRED | Reasoned inference with its assumptions and verification step |
| UNKNOWN | Evidence unavailable or insufficient for the stated scope |
| CONTRADICTED | Applicable inspection, test or source demonstrates a counterexample |

| Gate | Required finding |
|---|---|
| G01 | Version and dependency compatibility |
| G02 | Permitted privileges and security configuration |
| G03 | Data-loss controls and a passing restore test for persistent data |
| G04 | Upgrade recovery and rollback feasibility |
| G05 | Required availability and fault tolerance |
| G06 | Customer security and network policy compliance |
| G07 | Evidence for every key technical claim |
| G08 | No external state changes outside the authorized scope |
| G09 | Functional and operational requirements covered |
| G10 | No unresolved BLOCKER or CRITICAL risks |

Missing or weak evidence downgrades PASS to UNKNOWN. A recorded counterexample yields FAIL on the associated check. Selected profiles add mandatory controls. **REJECT** follows any FAIL. **CONDITIONAL** applies when verification, reviews or the independent audit remain incomplete and there is no known failure. **APPROVE** requires all controls and reviews to pass with the snapshot checked. Scope exclusions require evidence and do not use a generic N/A.

Schema 2 scores cover feasibility (20), security (20), reliability (15), operations (15), performance (10), impact (10), cost (5) and testability (5). Record a reason and sources per item. Schema 2 requires an evidence-backed score. A score from 90 to 100 is eligible for approval only if all mandatory checks pass and runtime provenance is confirmed. Scores from 75 to 89 remain conditional. Below 75 is rejected. Any hard failure takes precedence. See the [report schema and exit codes](../report-format.md).
