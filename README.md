# Infra Team

[한국어](README.ko.md) · [Full guide](docs/guide.md) · [Verification](VERIFICATION.md)

A **standalone, read-only infrastructure planning and design review skill** for Claude Code (`/infra-team`) and Codex (`$infra-team`). Give it one sentence or a design file. It builds scope and acceptance criteria, runs role reviewers in parallel, has an independent auditor check the frozen candidate, and returns APPROVE, CONDITIONAL or REJECT with a prioritized fix list.

## Install

Python 3.9+ (3.11+ for the Codex review runner) and a current Claude Code or Codex CLI.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform claude    # or --platform codex
```

Add `--scope project --root <repo>` for one repository, `--core-only` to skip specialists. Use `update`, `uninstall` or `status` later; `install --repair` recovers an interrupted install. Start a new session afterwards.

## Use

```text
/infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team validate --profile air-gapped docs/
```

Modes: `plan`, `review`, `audit`, `compare`, `migration`, `incident`, `validate`. Depth: `quick`, `standard` (default), `deep`. Profiles: `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure`.

For a dedicated read-only Claude Code session that can still run the bundled checker:

```bash
claude --permission-mode plan --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

## What a verdict means

| Path | Highest possible verdict | Why |
|---|---|---|
| Claude Code (schema 1) | CONDITIONAL | The same session writes the report, so it is self-attested. `structural_decision` shows whether every structural check passed. |
| Codex review runner (schema 2) | APPROVE | Native run IDs are captured by the runtime; the auditor, blind to author labels, sets final evidence classes and the approval score. |

Any FAIL means REJECT regardless of score. The checker verifies structure and consistency, not whether the evidence is true. Exit codes: 0 APPROVE, 2 CONDITIONAL, 3 REJECT, 1 reported-decision mismatch, 4 invalid input.

```bash
python3 scripts/validate.py check examples/blocked-review.json --profile default \
  --candidate examples/blocked-candidate.md --format markdown
```

## More

- [Full guide](docs/guide.md): OS matrix, Codex receipts, ECC/BMAD handoff, publishing.
- Reference documents are written in Korean and are canonical; the skill answers in the user's language.
- [Gates](skills/infra-team/references/decision-gates.md), [report contract](skills/infra-team/references/report-format.md) and [evals](evals/README.md).
- Tests: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`.
