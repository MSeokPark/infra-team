# Infra Team

[한국어](README.ko.md) · [Full guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

A Claude Code plugin and Codex skill that runs a **read-only infrastructure architecture team** on your goal or design.

A designer writes the design, a reviewer covering every routed lens and an independent auditor judge it in parallel, and a bundled policy checker returns **APPROVE, CONDITIONAL or REJECT** with the reviewer's findings first, design checks you can pass from the design itself, and the checks left for implementation; `--depth deep` runs one agent per domain role.

> **Trust boundary:** in Claude Code the same session writes and labels the report, so the result is self-attested and capped at **CONDITIONAL**.
>
> Only the Codex review runner, with a runtime receipt and an auditor blind to author labels, can reach **APPROVE**.
>
> The checker verifies structure and consistency, not whether the evidence is true.

## When to Use

The user gives a **goal or an artifact**: a one-line infrastructure goal, a design document, a migration plan, or a folder of manifests.

The team scopes it, reviews it from every relevant lens, and returns a decision you can act on.

Use when:

- Designing new infrastructure and wanting requirements, a minimal design and alternatives
- Reviewing a Kubernetes, cloud, network, database or storage change before implementation
- Checking whether a design is ready to implement, with evidence per gate
- Comparing technologies or planning a migration with rollback criteria
- Writing an incident review or a threat model for an existing system

### When NOT to Use

| Situation | Use instead |
| --- | --- |
| You need the change applied, deployed or scaled | A separate implementation task; this team never writes or operates |
| Application code review | `/code-review` or a code-reviewer agent |
| A product, scope or prioritization discussion | `dev-team` (PM, Architect, Developer, QA) |
| An ambiguous go/no-go decision that needs adversarial pressure | `council` |
| You need an approval from Claude Code alone | The Codex review runner (`scripts/codex_review.py`) |

## Team

| Role | Agent | Lens |
| --- | --- | --- |
| Principal | `infra-principal-architect` | Requirements, alternatives, trade-offs and the decision record |
| Platform | `infra-platform-architect` | Linux, Kubernetes, containers, Helm and GitOps |
| Network | `infra-network-architect` | Traffic, DNS, CNI, service mesh and segmentation |
| Security | `infra-security-architect` | Access, workload isolation and supply chain |
| Reliability | `infra-reliability-architect` | Availability, recovery, capacity and operations |
| Designer | `infra-principal-architect` | Writes the plan's draft and, after the review, the revised design you use |
| Design auditor | `infra-design-auditor` | Independent, evidence-backed check of the frozen candidate |

Specialists join when the subject needs them:

| Specialist | Agent | Lens |
| --- | --- | --- |
| GPU | `infra-gpu-architect` | GPU, MIG, CUDA and model serving |
| Database | `infra-database-architect` | Compatibility, durability and migration |
| Storage | `infra-storage-architect` | Object, file and distributed storage |
| Cloud | `infra-cloud-architect` | Cloud and hybrid architecture |
| Cryptography | `infra-cryptography-architect` | TLS, PKI, KMS and PQC compatibility |
| Cost | `infra-cost-architect` | TCO, licensing and cost |

Every agent is **read-only**: its only tools are `Read`, `Grep` and `Glob`.

As a plugin, the agents are registered with the plugin prefix, for example `infra-team:infra-design-auditor`.

## Workflow

1. **Design**: for a goal or pasted text, the designer writes the design first; for a design file, the file is the design.
2. **Review**: one reviewer covers every lens the mode, depth and profile route, and the design is frozen by SHA-256.
3. **Lenses or roles**: `quick` and `standard` keep this to one reviewer; `--depth deep` runs every routed role as its own agent in parallel.
4. **Independent audit**: a fresh auditor reads the same design without seeing the designer's or reviewer's work and rules on every gate, in parallel with the reviewer; design checks pass when the design specifies the control concretely, and the reviewer's Critical risk counts only when the auditor reaches the same specific check.
5. **Decision**: the policy checker applies gates G01–G10, profile checks, evidence classes and the score, and computes the verdict.
6. **Deliver**: you get the decision, the reviewer's findings as changes to make, the design checks passed and open, the checks to verify at implementation, and a revised design from the designer that fixes the findings, for a plan as well as a review.

A FAIL needs a counterexample: CONTRADICTED evidence, or an open risk of HIGH or worse severity linked to the check together with observed (VERIFIED or DOCUMENTED) evidence for it.

Missing or unverified evidence is UNKNOWN, never FAIL.

The checker enforces this rule, and since 1.6.0 the evals also require a sound design to earn design-check PASSes and a defect to be named in words ([VERIFICATION.md](VERIFICATION.md)).

A quick or standard review runs three agents that save their own result files, and in the 1.7.0 evals took about 0.36 to 0.39 million input tokens, mostly cache reads, 4 coordinating turns and about 3 minutes for a design file including the revised design, or 0.61 million, 6 turns and about 7 minutes for a plan; `--depth deep` costs several times more.

In the 1.7.1 comparison, plain Claude Code asked the same task in one sentence passed the same graded checks at lower cost, so the skill's measured gain is a checked report and an independent audit, not better findings; see [VERIFICATION.md](VERIFICATION.md).

The design and report are saved to the folder you name, or else to the session's scratch directory, and existing files are never overwritten.

## Output Format

```markdown
## REJECT · review · default profile

Structural decision: REJECT · run provenance: self_attested

### Gates
G03 FAIL — only backup on the same disk as the data (E02, R01)
G05 UNKNOWN — no measured restore time for the 30-minute RTO (E04)

### Next actions
P0 · G03 · Move backups to separate storage · owner: reliability
     acceptance: a timed restore from the new location meets the RTO
     rollback: keep the current dump until the first verified restore

<details><summary>Report JSON (exactly as checked)</summary> … </details>
```

| Verdict | Meaning | Exit code |
| --- | --- | --- |
| APPROVE | Every gate passed with accepted evidence, the audited score is 90 or more, and a runtime receipt proves the runs (Codex only) | 0 |
| CONDITIONAL | No failure, but evidence, a review, the audit or provenance is still missing | 2 |
| REJECT | A gate failed with a counterexample, or the audited score is below 75 | 3 |

Exit code 1 means the reported decision differs from the computed one, and 4 means invalid input.

## Install

**Claude Code (plugin, recommended):** run these commands inside Claude Code.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

On Claude Code 2.1.275 or later, `/plugin install infra-team --marketplace MSeokPark/infra-team` also works in one step.

**Codex, or Claude Code offline:** install from a checkout.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex    # or --platform claude when offline
```

Use one Claude method only: the script refuses to install when the plugin is already installed.

The policy checker and the installer need Python 3.9 or later; the rest of the tooling needs Python 3.11 or later.

Start a new session after installing.

## Usage

A plain sentence works without options.

The mode and profile are inferred from the request.

```text
/infra-team Design a Cilium-based security and monitoring system for our Kubernetes cluster
Design a Cilium-based security and monitoring system for our Kubernetes cluster /infra-team
```

Putting the command first is the reliable form: at the end of a sentence it works because the model chooses to call the skill.

Options set the mode, depth and profile explicitly.

```text
/infra-team:infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team validate --profile air-gapped docs/
$infra-team migration --depth deep docs/postgres-16-upgrade.md
```

With the script install in Claude Code, the command is `/infra-team` instead of `/infra-team:infra-team`.

| Option | Values |
| --- | --- |
| Mode | `plan`, `review` (default), `audit`, `compare`, `migration`, `incident`, `validate` |
| Depth | `quick`, `standard` (default), `deep` |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |

## Relationship to Other Teams

| | infra-team | dev-team | council |
| --- | --- | --- | --- |
| Purpose | Evidence-gated infrastructure decision | Four-lens product and design review | Adversarial go/no-go |
| Roles | Principal, domain architects, specialists, auditor | PM, Architect, Developer, QA | Fixed skeptical panel |
| Output | Verdict, gate evidence and fix list, checked by a policy script | Role perspectives and a synthesis | Verdict with dissent |

Run `dev-team` to shape a proposal, then `infra-team` to decide whether its infrastructure is ready.

## More

- [Full guide](docs/guide.md): OS matrix, plugin layout, Codex receipts, ECC and BMAD handoff, and publishing
- [Gates](skills/infra-team/references/decision-gates.md), [report contract](skills/infra-team/references/report-format.md) and [evals](evals/README.md)
- Korean references are canonical, and the skill answers in the user's language
- Checks: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## License

[MIT](LICENSE)
