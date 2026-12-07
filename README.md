# Infra Team

[한국어](README.ko.md) · [Full guide](docs/guide.md) · [Verification](VERIFICATION.md)

A **standalone, read-only infrastructure planning and design review skill** for Claude Code (a plugin, `/infra-team:infra-team`) and Codex (`$infra-team`).
Give it one sentence or a design file.
It builds scope and acceptance criteria, runs role reviewers in parallel, has an independent auditor check the frozen candidate, and returns APPROVE, CONDITIONAL or REJECT with a prioritized fix list.

## Install

You need a current Claude Code or Codex CLI.
The policy checker (`policy.py`) and the installer need Python 3.9+; `validate.py`, `codex_review.py`, `run_eval.py` and the test suite need Python 3.11+.

**Claude Code (plugin, recommended)** · run these commands inside Claude Code:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

On Claude Code 2.1.275+ the one-step form `/plugin install infra-team --marketplace MSeokPark/infra-team` also works.
As a plugin, the skill is invoked as `/infra-team:infra-team <args>` and the agents are named `infra-team:infra-principal-architect`, `infra-team:infra-design-auditor` and so on.

**Codex** · install from a checkout:

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex
```

**Claude Code offline or air-gapped** · `python3 scripts/install.py install --platform claude` copies the skill and agents instead; it is then invoked as `/infra-team` and the agents keep their bare names.
Use one Claude method only: the script refuses to install when the plugin is installed at the same config directory.

Add `--scope project --root <repo>` for one repository, `--core-only` to skip specialists.
Use `update`, `uninstall` or `status` later; `install --repair` recovers an interrupted install.
Start a new session afterwards.

## Use

```text
/infra-team:infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team validate --profile air-gapped docs/
```

With the script install, use `/infra-team` instead of `/infra-team:infra-team`.

Modes: `plan`, `review`, `audit`, `compare`, `migration`, `incident`, `validate`.
Depth: `quick`, `standard` (default), `deep`.
Profiles: `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure`.

For a dedicated read-only Claude Code session that can still run the bundled checker:

```bash
claude --permission-mode plan --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

## What a verdict means

| Path | Highest possible verdict | Why |
|---|---|---|
| Claude Code (schema 1) | CONDITIONAL | The same session writes the report, so it is self-attested. `structural_decision` shows whether every structural check passed. |
| Codex review runner (schema 2) | APPROVE | Native run IDs are captured by the runtime; the auditor, blind to author labels, sets final evidence classes and the approval score. |

Any FAIL means REJECT regardless of score.
An audited FAIL must carry a counterexample: CONTRADICTED evidence for that check, or a `risks` entry on the audit check citing an OPEN risk of severity HIGH, CRITICAL or BLOCKER.
Otherwise the checker downgrades it to UNKNOWN and adds a blocker; missing evidence is UNKNOWN, not FAIL.
The checker verifies structure and consistency, not whether the evidence is true.
Exit codes: 0 APPROVE, 2 CONDITIONAL, 3 REJECT, 1 reported-decision mismatch, 4 invalid input.

```bash
python3 scripts/validate.py check examples/blocked-review.json --profile default \
  --candidate examples/blocked-candidate.md --format markdown
```

## More

- [Full guide](docs/guide.md): OS matrix, plugin layout, Codex receipts, ECC/BMAD handoff, publishing.
- Reference documents are written in Korean and are canonical; the skill answers in the user's language.
- [Gates](skills/infra-team/references/decision-gates.md), [report contract](skills/infra-team/references/report-format.md) and [evals](evals/README.md).
- Tests: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`.
