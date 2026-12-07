# Routing and handoff

Infra Team starts from the user’s goal or supplied artifacts and uses its own routes. An approval review requires the principal and independent auditor. Other roles can run in parallel, with no agent reviewing its own design. Split batches when concurrency is limited. Use the installed native names, and record unavailable roles as incomplete.

| Mode | Quick reviewers | Standard additions | Main output |
|---|---|---|---|
| plan | platform | network, reliability | Architecture with alternatives |
| review | platform | security, reliability | Findings against the existing design |
| audit | security | network, reliability | Threat model, control and restore evidence |
| compare | none | platform, reliability | ADR for the baseline and alternatives |
| migration | platform, reliability | network, security | Cutover, rollback and recovery |
| incident | reliability | platform, network | Timeline and recovery options |
| validate | platform | security, reliability | Gaps between design and implementation |

Deep uses all core roles. Profiles add reviewers and mandatory controls at every depth. Use `python3 <skill-dir>/scripts/policy.py route <mode> --depth <depth> --profile <profile> --specialist <name>` for the exact route.

| Specialist | Activate for |
|---|---|
| gpu | GPU, MIG, CUDA or model serving |
| database | Databases, consistency or replication |
| storage | File, block, object or distributed storage |
| cloud | Provider services and hybrid environments |
| cryptography | TLS, PKI, KMS or PQC interoperability |
| cost | Pricing, licensing or capacity trade-offs |

The auditor receives the candidate only after it is frozen. It returns evidence-linked gate results, counterexamples, severity, operational impact, remediation and verification methods. Capture its actual run identifier and the candidate SHA-256. If Codex exposes only a task path, preserve it as a reference. Use the repository Codex review command to obtain a runtime receipt for approval. Keep the auditor out of design revisions and scoring.

Return the report directly to the user. For a handoff they request, include the candidate hash, ADR, gate results, risk register, implementation sequence, tests and rollback criteria for an approved design. A blocked report carries the blockers and remediation. ECC, BMAD and any other planning tool are optional producers or recipients of these artifacts.
