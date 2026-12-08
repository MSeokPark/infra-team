# Infra Team · Full guide

[한국어](guide.ko.md) · [Verification](../VERIFICATION.md)

## What is Infra Team?

Infra Team is a **standalone, read-only infrastructure planning and design review skill** for Claude Code and Codex.

Start with one sentence about a new service, a proposed change, or a file to review.

It builds the scope and acceptance criteria, compares the simplest viable alternatives, and identifies security, recovery, and rollout risks.

| Situation | Result |
|---|---|
| New infrastructure design, technology comparison | Requirements, minimal design, alternatives, rationale |
| Kubernetes, cloud or database change review | Compatibility, failure and security risks, verification and rollback criteria |
| Readiness decision | Evidence by gate, open items, verdict |

Install Infra Team by itself and run it in either supported host.

ECC, BMAD, and prior planning artifacts are optional.

The workflow produces a design or review report and leaves implementation changes for a separate task.

## Install

You need a current Claude Code or Codex CLI.

The policy checker (`policy.py`) and the installer need Python 3.9+; `validate.py`, `codex_review.py`, `run_eval.py` and the test suite need Python 3.11+.

The installer and checker use only the Python standard library on macOS, native Windows, Linux and WSL.

### Claude Code plugin (recommended)

The repository root is a Claude Code plugin and marketplace: `.claude-plugin/plugin.json` describes the plugin and `.claude-plugin/marketplace.json` lists it.

Run these commands inside Claude Code:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

On Claude Code 2.1.275+ the one-step form `/plugin install infra-team --marketplace MSeokPark/infra-team` also works.

As a plugin, the skill is invoked as `/infra-team:infra-team <args>`.

The agents are auto-discovered from `agents/` and are named `infra-team:infra-principal-architect`, `infra-team:infra-design-auditor` and so on.

Plugin agents carry no `permissionMode`, because Claude Code ignores it for plugin agents; read-only is enforced by `tools: Read, Grep, Glob` in each agent file.

Use `/plugin` to update or uninstall it.

### Codex and offline Claude Code (installer script)

Clone this repository or download the ZIP from [Releases](https://github.com/MSeokPark/infra-team/releases).

`--platform codex` is the Codex install path and copies the roles from `adapters/codex/`.

`--platform claude` remains for offline or air-gapped machines and copies the agents from `agents/`; the skill is then invoked as `/infra-team` and the agents keep their bare names, such as `infra-design-auditor`.

```bash
git clone https://github.com/MSeokPark/infra-team.git infra-team
cd infra-team
python3 scripts/validate.py --package
python3 scripts/install.py install --platform codex --dry-run
python3 scripts/install.py install --platform codex
python3 scripts/install.py install --platform claude    # offline or air-gapped Claude Code only
```

Use one Claude method only.

The script refuses to install for Claude Code when the plugin is installed at the same config directory; run `/plugin uninstall infra-team` first or keep the plugin and skip the script.

The install defaults to user scope and registers 6 core roles and 6 optional specialists.

Use `--core-only` to register only the core.

A selected policy or task that requires an unavailable specialist produces an incomplete review.

To install for one repository, append `--scope project --root /path/to/target-repository`.

The root must already exist.

`install --repair` recovers an interrupted install.

Use a new session after install or update.

| Platform | User skill | User agents | Project paths |
|---|---|---|---|
| Claude Code (script) | `~/.claude/skills/infra-team/SKILL.md` | `~/.claude/agents/infra-*.md` | `.claude/skills/infra-team/` and `.claude/agents/` |
| Codex | `~/.agents/skills/infra-team/SKILL.md` | `~/.codex/agents/infra-*.toml` | `.agents/skills/infra-team/` and `.codex/agents/` |

User scope honors `CLAUDE_CONFIG_DIR` and `CODEX_HOME` for platform config locations unless `--root` is set.

Codex user skills remain under `~/.agents/skills/`.

For Codex project agents, open a trusted repository only after inspecting its configuration and overlapping agent definitions.

Use a single scope per project to avoid conflicting definitions.

See [Claude skills](https://code.claude.com/docs/en/skills), [Claude subagents](https://code.claude.com/docs/en/sub-agents), [Claude plugins](https://code.claude.com/docs/en/plugins), [Codex skills](https://learn.chatgpt.com/docs/build-skills) and [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents).

## OS and cloud environments

| Environment | Execution and installation |
|---|---|
| macOS and Linux | Use `python3` and the CLI installed for that host. |
| Windows native | Run the `py -3` examples below in PowerShell. User paths start at `%USERPROFILE%`. |
| WSL | Use `python3` and install the Linux CLI within the distribution. |
| Red Hat and Azure Linux | Use an interpreter that meets the Python requirements under Install. On hosts with an older default Python, call the newer interpreter explicitly, such as `python3.11`. |
| Azure VMs and other clouds | Follow the procedure for the guest OS, such as RHEL, Azure Linux, Ubuntu, or Windows. The skill has no cloud SDK requirement. |

```powershell
py -3 scripts/validate.py --package
py -3 scripts/install.py install --platform codex --dry-run
py -3 scripts/install.py install --platform codex
py -3 scripts/install.py status --platform codex
```

Use `--platform claude` only for offline or air-gapped Claude Code.

Replace `python3` in the remaining examples with `py -3` or the available Python executable on Windows.

For a project install, pass the project name or path to `--root`, quoted if it contains spaces.

Avoid mixing native Windows and WSL installations in the same target directory.

The common skill files, policy rules, and profile logic are platform-neutral.

The host CLI and the controls it enforces depend on its operating-system support.

CI covers native Windows, macOS and Ubuntu for installation and unauthenticated Claude Code and Codex discovery.

It also runs the package and installer suite in Debian, Fedora, Red Hat UBI 8/9/10, Azure Linux 3, Amazon Linux 2023 and Alpine containers.

A container pass establishes compatibility of the Python package and lifecycle, independently of authenticated agent execution on that distribution.

## Run Infra Team on its own

Give it a goal and any important constraints, or point it at an existing draft or local file.

It can produce a preliminary design and verification plan when the only input is a short request.

Evidence gaps remain open in the result.

| Request | Example arguments |
|---|---|
| New design | `plan --depth quick Design infrastructure for an internal API with a 30-minute recovery target.` |
| Existing design | `review --profile kubernetes Check compatibility and rollback in docs/upgrade.md.` |
| Readiness check | `validate --profile air-gapped Check docs/ for external registry dependencies.` |

**Claude Code** · start a dedicated session from the target directory.

```bash
claude --permission-mode plan --strict-mcp-config --allowedTools "Read,Grep,Glob,Agent,Bash(python3 -B *)"
```

Then enter `/infra-team:infra-team plan --depth quick Design infrastructure for an internal API.` (or `/infra-team plan …` after the offline script install).

The native agents only get Read, Grep and Glob through their `tools` field.

The only shell command allowed is `python3 -B …`, which the skill uses for the bundled checker.

Claude Code reports are self-attested and top out at CONDITIONAL.

**Codex** · start a read-only parent session.

```bash
codex --sandbox read-only --ask-for-approval never --disable apps --disable plugins
```

Select `infra-team` in the skill picker or use `$infra-team plan --depth quick Design infrastructure for an internal API.`.

In clients with a permission picker, select Read only before delegation.

The session's sandbox and approval settings apply to its subagents.

Native role files disable supported capabilities but cannot override the parent sandbox or inherited MCP servers.

Start with the organization's read-only MCP configuration or a dedicated environment without write-capable servers and hooks.

The bundled role files disable `hooks`, `apps`, `plugins` and `memories`; `shell_tool` stays on so roles can read files, and the parent read-only sandbox blocks writes.

For managed installations, use the permitted read-only profile or approval mode.

See [Codex permissions](https://learn.chatgpt.com/docs/agent-approvals-security).

Agent prompts and filesystem controls have different enforcement scopes.

Review supplied artifacts locally.

The workflow does not grant access to infrastructure or authorize an implementation.

The Python checker reads its inputs and prints output to stdout.

## Modes and outputs

| Mode | Output |
|---|---|
| `plan` | Requirements, baseline, minimal viable architecture and proposed design |
| `review` | Evidence-linked findings and open issues |
| `audit` | Threats, controls, recoverability and independent checks |
| `compare` | ADR with the current setup and viable alternatives |
| `migration` | Cutover, stop triggers, rollback and data reconciliation |
| `incident` | Timeline, evidence, and proposed recovery actions |
| `validate` | Design-to-implementation gaps and remaining tests |

`quick` uses the thinnest review team for the mode.

`standard` is the default.

`deep` uses every core role.

Every mode requires its own independent auditor for approval.

Optional specialists are GPU, database, storage, cloud, cryptography and cost.

Profiles are [default](../skills/infra-team/profiles/default.json), [air-gapped](../skills/infra-team/profiles/air-gapped.json), [financial](../skills/infra-team/profiles/financial.json), [kubernetes](../skills/infra-team/profiles/kubernetes.json) and [ai-infrastructure](../skills/infra-team/profiles/ai-infrastructure.json).

Financial is an example customer policy with prescriptive controls.

Confirm its applicability with the customer.

```bash
python3 scripts/validate.py route migration --depth standard --profile kubernetes --with database
python3 scripts/validate.py check report.json --profile kubernetes --candidate candidate.md
```

Report exit codes are 0 APPROVE, 2 CONDITIONAL, 3 REJECT, 1 reported-decision mismatch and 4 invalid input.

A schema 1 report (the Claude Code path) is self-attested and is capped at CONDITIONAL; its `structural_decision` field shows whether every structural check passed.

Only a schema 2 report with a live Codex runtime receipt can reach APPROVE.

The checker verifies consistency, not the truth of the evidence.

Any hard failure yields REJECT regardless of score.

An audited check marked FAIL must carry a counterexample: CONTRADICTED evidence for that check, or an optional `risks` list on the audit check entry citing an OPEN risk of severity HIGH, CRITICAL or BLOCKER together with VERIFIED or DOCUMENTED evidence for that check.

A risk opened on INFERRED or UNKNOWN evidence alone is a gap, not a counterexample, and G10 accepts only CRITICAL or BLOCKER risks.

Otherwise the validator downgrades it to UNKNOWN and adds the blocker "Unsupported FAIL downgraded to UNKNOWN: <check>".

Missing evidence is UNKNOWN, not FAIL.

For schema 2 the score that counts is the auditor's, checked against the auditor-confirmed evidence classes.

An unverified mandatory item, missing audit, missing review, or unchecked candidate fingerprint blocks approval.

Review source authenticity, test relevance and true review independence against the original artifacts.

See the [policy](../skills/infra-team/references/decision-gates.md), [report contract](../skills/infra-team/references/report-format.md) and [templates](../skills/infra-team/templates/).

Try the [sample decision](../examples/decision.json) with the [sample candidate](../examples/candidate.md).

The expected result is CONDITIONAL.

```bash
python3 scripts/validate.py check examples/decision.json --profile default --candidate examples/candidate.md
```

## What to change after a review

The review report compares the recommended direction against the current and minimum-change alternatives.

It connects each blocked item to a component, suggested owner, acceptance check, and evidence.

Proposed rollout changes include stop and rollback conditions.

- **P0 · G01 FAIL** — move to a supported version pair and confirm that the exact candidate matches the applicable support matrix.
- **P1 · G03 UNKNOWN** — capture a passing restore result and measure integrity and the agreed recovery thresholds.
- **Audit or runtime evidence gap** — complete an independent review of the frozen candidate and capture the required evidence.

Run the synthetic blocked example for an evidence-linked Markdown action list:

```bash
python3 scripts/validate.py check examples/blocked-review.json --profile default --candidate examples/blocked-candidate.md --format markdown
```

The example exits with code 3.

The JSON output includes the same list under `next_actions`.

Review a changed candidate as a new snapshot with updated evidence.

## Validate a Codex decision with native execution evidence

Use this from a repository checkout with a signed-in Codex CLI.

The verified path was tested with Codex 0.171.0.

As stated under Install, the runner needs Python 3.11+, while the installed policy check alone runs on Python 3.9+, including the macOS system interpreter.

```bash
python3 scripts/codex_review.py examples/synthetic-ready.json --profile default --candidate examples/synthetic-ready.md
```

Supply an existing candidate file and a report containing the approvals scope, review route, and evidence.

The runner sends those inputs to Codex, so use material cleared for your configured model.

It checks the candidate hash, opens an ephemeral read-only session with network access disabled for tools, and runs design review and audit in separate turns.

It verifies native thread UUIDs, role and parent metadata, and successful completion directly against Codex.

It takes the gate checks from the independent auditor's output and prints the report, runtime receipt, and validator result to stdout.

`APPROVE` for a schema 2 report requires the verified receipt.

A task path shown by the model alone leaves approval blocked.

The independent auditor, which never sees the author's evidence classes, returns a class per evidence ID and the eight-item score.

The final class is the lower of author and auditor, and the threshold uses the auditor's score (`audit.score`); the author's `score` is reported as `claimed_score`.

Scores of 90–100 qualify only with all hard gates satisfied.

Scores of 75–89 remain conditional and scores below 75 are rejected.

To replay an archived result, save the output's `report` and `runs` objects separately and use `scripts/validate.py check report.json --profile default --candidate candidate.md --runs runs.json`.

Replaying an unsigned receipt verifies integrity and does not grant approval.

The synthetic example's outcome depends on the live auditor and has no implications for a production system.

In the 2026-12-07 run every gate passed, but the auditor scored it 71 (the author claimed 98), so the result was REJECT.

## Optional ECC or BMAD handoff

Use this section if you work with ECC or BMAD alongside Infra Team.

Paste in an existing brief, PRD, or acceptance criteria to enrich the review.

You can return the review to any implementation team and use the ECC commands below if you choose that integration.

**Claude Code** · run these commands inside Claude Code.

```text
/plugin marketplace add https://github.com/affaan-m/ECC
/plugin install ecc@ecc
```

Open a new session and invoke `/ecc:dev-team`.

A manually registered copy may appear as `/dev-team`.

**Codex** · use the terminal commands below.

```bash
codex plugin marketplace add affaan-m/ECC
codex plugin add ecc@ecc
codex plugin list --json
```

Open a new Codex session, type `$` or run `/skills`, and select ECC's `dev-team`.

Use one ECC installation method per platform.

See the [ECC installation guide](https://github.com/affaan-m/ECC#claude-code-details) and [ECC Codex plugin documentation](https://github.com/affaan-m/ECC/blob/main/.codex-plugin/README.md).

The dedicated Codex session above disables plugins.

Launch ECC separately in a session where its plugin is enabled.

## Register another standalone skill

Copy the entire folder containing `SKILL.md` and its supporting files.

Use the publisher's marketplace instructions when the skill is packaged as a plugin.

| Platform | User scope | Project scope | Invoke |
|---|---|---|---|
| Claude Code | `~/.claude/skills/<skill>/SKILL.md` | `.claude/skills/<skill>/SKILL.md` | `/<skill>` |
| Codex | `~/.agents/skills/<skill>/SKILL.md` | `.agents/skills/<skill>/SKILL.md` | `/skills` or the `$` picker |

Install Infra Team as a Claude Code plugin or with this repository's installer so the required native agents are registered alongside the skill.

## Update and uninstall

For the Claude Code plugin, use `/plugin` to update or uninstall.

For a script install, use the same platform, scope and root as the original installation.

Check out the intended release before running update.

```bash
python3 scripts/install.py status --platform codex
python3 scripts/install.py update --platform codex --dry-run
python3 scripts/install.py update --platform codex
python3 scripts/install.py uninstall --platform codex --dry-run
python3 scripts/install.py uninstall --platform codex
```

The ownership manifest and file checksums protect any existing ECC files and refuse unowned destination paths, symlinks, local edits or extra files within the managed skill.

If a check fails, retain any local work and reconcile against the original release before retrying.

A normal write failure triggers rollback.

After an abrupt process termination, inspect the reported paths and recover from the original package or a backup before retrying.

The installer makes no changes to runtime config or unrelated agent files.

## Publish and test

CI verifies the native OS and Linux distribution matrix above.

For each release, use the same version in `VERSION`, the Git tag, and the ZIP filename.

Run `python3 scripts/set_version.py <version>` to write the version to `VERSION`, `SKILL.md`, `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; CI runs `set_version.py --check`.

The archive requires no release-specific build step.

`render_adapters.py --check` confirms that `agents/` and `adapters/codex/` match the shared role definitions, and `check_doc_style.py` confirms one sentence per line in the documentation; `validate.py --package` also runs the style check.

```bash
python3 scripts/render_adapters.py --check
python3 scripts/check_doc_style.py
python3 scripts/validate.py --package
python3 -m unittest discover -s tests -v
```
