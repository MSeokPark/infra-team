# Custom Infra Team

[한국어](README.ko.md) · [Verification](VERIFICATION.md)

Infrastructure design and readiness reviews for Claude Code and Codex. The workflow uses an ECC [`/dev-team`-style](https://github.com/affaan-m/ECC/tree/main/skills/dev-team) team brief, role findings and synthesis, followed by an independent audit and a machine-checked decision. The package can coexist with ECC.

## Install from GitHub

Requirements are Python 3.11+ and a current Claude Code or Codex CLI. The installer uses the Python standard library on macOS, native Windows, Linux and WSL. Clone this repository or download the ZIP from [Releases](https://github.com/MSeokPark/infra-team/releases).

```bash
git clone https://github.com/MSeokPark/infra-team.git infra-team
cd infra-team
python3 scripts/validate.py --package
python3 scripts/install.py install --platform claude --dry-run
python3 scripts/install.py install --platform claude
python3 scripts/install.py install --platform codex
```

The install defaults to user scope and registers 6 core roles and 6 optional specialists. Use `--core-only` to register only the core. A selected policy or task that requires an unavailable specialist produces an incomplete review. To install for one repository, append `--scope project --root /path/to/target-repository`. The root must already exist. Use a new session after install or update.

| Platform | User skill | User agents | Project paths |
|---|---|---|---|
| Claude Code | `~/.claude/skills/infra-team/SKILL.md` | `~/.claude/agents/infra-*.md` | `.claude/skills/infra-team/` and `.claude/agents/` |
| Codex | `~/.agents/skills/infra-team/SKILL.md` | `~/.codex/agents/infra-*.toml` | `.agents/skills/infra-team/` and `.codex/agents/` |

User scope honors `CLAUDE_CONFIG_DIR` and `CODEX_HOME` for platform config locations unless `--root` is set. Codex user skills remain under `~/.agents/skills/`. For Codex project agents, open a trusted repository only after inspecting its configuration and overlapping agent definitions. Use a single scope per project to avoid conflicting definitions. See [Claude skills](https://code.claude.com/docs/en/skills), [Claude subagents](https://code.claude.com/docs/en/sub-agents), [Codex skills](https://learn.chatgpt.com/docs/build-skills) and [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents).

## OS and cloud environments

| Environment | Execution and installation |
|---|---|
| macOS and Linux | Use `python3` and the CLI installed for that host. |
| Windows native | Run the `py -3` examples below in PowerShell. User paths start at `%USERPROFILE%`. |
| WSL | Use `python3` and install the Linux CLI within the distribution. |
| Red Hat and Azure Linux | Use a supported Python 3.11+ interpreter. On hosts with an older default Python, call the newer interpreter explicitly, such as `python3.11`. |
| Azure VMs and other clouds | Follow the procedure for the guest OS, such as RHEL, Azure Linux, Ubuntu, or Windows. The skill has no cloud SDK requirement. |

```powershell
py -3 scripts/validate.py --package
py -3 scripts/install.py install --platform codex --dry-run
py -3 scripts/install.py install --platform codex
py -3 scripts/install.py status --platform codex
```

Use `--platform claude` for Claude Code. Replace `python3` in the remaining examples with `py -3` or the available Python executable on Windows. For a project install, pass the project name or path to `--root`, quoted if it contains spaces. Avoid mixing native Windows and WSL installations in the same target directory.

The common skill files, policy rules, and profile logic are platform-neutral. The host CLI and the controls it enforces depend on its operating-system support. CI covers native Windows, macOS and Ubuntu for installation and unauthenticated Claude Code and Codex discovery. It also runs the package and installer suite in Debian, Fedora, Red Hat UBI 8/9/10, Azure Linux 3, Amazon Linux 2023 and Alpine containers. A container pass establishes compatibility of the Python package and lifecycle, independently of authenticated agent execution on that distribution.

## Run a review

**Claude Code** · start a dedicated session from the target directory.

```bash
claude --permission-mode plan --strict-mcp-config --tools 'Agent,Read,Grep,Glob'
```

Then enter `/infra-team migration --depth standard --profile kubernetes Review the upgrade plan in docs/migration.md.` The native agents only get Read, Grep and Glob. This dedicated CLI command does not expose a shell, so run the Python policy check separately after receiving the report and frozen candidate. Until then report the decision as provisional CONDITIONAL or REJECT.

**Codex** · start a read-only parent session.

```bash
codex --sandbox read-only --ask-for-approval never --disable apps --disable plugins
```

Select `infra-team` in the skill picker or use `$infra-team validate --depth deep --profile air-gapped Review files in docs/.` In clients with a permission picker, select Read only before delegation. The session's sandbox and approval settings apply to its subagents. Native role files disable supported capabilities but cannot override the parent sandbox or inherited MCP servers. Start with the organization's read-only MCP configuration or a dedicated environment without write-capable servers and hooks. For managed installations, use the permitted read-only profile or approval mode. [Codex permissions](https://learn.chatgpt.com/docs/agent-approvals-security)

Agent prompts and filesystem controls have different enforcement scopes. Review supplied artifacts locally. The workflow does not grant access to infrastructure or authorize an implementation. The Python checker reads its inputs and prints output to stdout.

## Install ECC and hand off a design

If ECC is already installed, skip registration for that platform.

**Claude Code** · run these commands inside Claude Code.

```text
/plugin marketplace add https://github.com/affaan-m/ECC
/plugin install ecc@ecc
```

Open a new session and invoke `/ecc:dev-team`. A manually registered copy may appear as `/dev-team`.

**Codex** · use the terminal commands below.

```bash
codex plugin marketplace add affaan-m/ECC
codex plugin add ecc@ecc
codex plugin list --json
```

Open a new Codex session, type `$` or run `/skills`, and select ECC's `dev-team`. Use one ECC installation method per platform. See the [ECC installation guide](https://github.com/affaan-m/ECC#claude-code-details) and [ECC Codex plugin documentation](https://github.com/affaan-m/ECC/blob/main/.codex-plugin/README.md).

Run `dev-team` to define requirements and acceptance criteria. Bring those results into the dedicated Infra Team review session. Once the design is approved, hand the ADR, verification criteria, and rollback triggers to the implementation team. The dedicated Codex command above disables plugins. Launch ECC separately in a session where its plugin is enabled.

## Register another standalone skill

Copy the entire folder containing `SKILL.md` and its supporting files. Use the publisher's marketplace instructions when the skill is packaged as a plugin.

| Platform | User scope | Project scope | Invoke |
|---|---|---|---|
| Claude Code | `~/.claude/skills/<skill>/SKILL.md` | `.claude/skills/<skill>/SKILL.md` | `/<skill>` |
| Codex | `~/.agents/skills/<skill>/SKILL.md` | `.agents/skills/<skill>/SKILL.md` | `/skills` or the `$` picker |

Use this repository's installer for Infra Team so the required native agents are registered alongside the skill.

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

`quick` uses the thinnest review team for the mode. `standard` is the default. `deep` uses every core role. Every mode requires its own independent auditor for approval. Optional specialists are GPU, database, storage, cloud, cryptography and cost.

Profiles are [default](skills/infra-team/profiles/default.json), [air-gapped](skills/infra-team/profiles/air-gapped.json), [financial](skills/infra-team/profiles/financial.json), [kubernetes](skills/infra-team/profiles/kubernetes.json) and [ai-infrastructure](skills/infra-team/profiles/ai-infrastructure.json). Financial is an example customer policy with prescriptive controls. Confirm its applicability with the customer.

```bash
python3 scripts/validate.py route migration --depth standard --profile kubernetes --specialist database
python3 scripts/validate.py check report.json --profile kubernetes --candidate candidate.md
```

Report exit codes are 0 APPROVE, 2 CONDITIONAL, 3 REJECT and 1 invalid input or decision mismatch. Any hard failure yields REJECT regardless of score. An unverified mandatory item, missing audit, missing review, or unchecked candidate fingerprint blocks approval. Review source authenticity, test relevance and true review independence against the original artifacts. See the [policy](skills/infra-team/references/en/policy.md), [report contract](skills/infra-team/references/report-format.md) and [templates](skills/infra-team/templates/).

Try the [sample decision](examples/decision.json) with the [sample candidate](examples/candidate.md). The expected result is CONDITIONAL.

```bash
python3 scripts/validate.py check examples/decision.json --profile default --candidate examples/candidate.md
```

## Validate a Codex decision with native execution evidence

Use this from a repository checkout with a signed-in Codex CLI. The verified path was tested with Codex 0.171.0 and the runner uses Python 3.11 or newer. An ordinary installed policy check supports Python 3.9 or newer, including the macOS system interpreter.

```bash
python3 scripts/codex_review.py examples/synthetic-ready.json --profile default --candidate examples/synthetic-ready.md
```

Supply an existing candidate file and a report containing the approvals scope, review route, and evidence. The runner sends those inputs to Codex, so use material cleared for your configured model. It checks the candidate hash, opens an ephemeral read-only session with network access disabled for tools, and runs design review and audit in separate turns. It verifies native thread UUIDs, role and parent metadata, and successful completion directly against Codex. It takes the gate checks from the independent auditor's output and prints the report, runtime receipt, and validator result to stdout.

`APPROVE` for a schema 2 report requires the verified receipt. A task path shown by the model alone leaves approval blocked. Scores of 90–100 qualify only with all hard gates satisfied. Scores of 75–89 remain conditional and scores below 75 are rejected. To replay an archived result, save the output's `report` and `runs` objects separately and use `scripts/validate.py check report.json --profile default --candidate candidate.md --runs runs.json`. Replaying an unsigned receipt verifies integrity and does not grant approval. The synthetic example's approval has no implications for a production system.

## Update and uninstall

Use the same platform, scope and root as the original installation. Check out the intended release before running update.

```bash
python3 scripts/install.py status --platform codex
python3 scripts/install.py update --platform codex --dry-run
python3 scripts/install.py update --platform codex
python3 scripts/install.py uninstall --platform codex --dry-run
python3 scripts/install.py uninstall --platform codex
```

The ownership manifest and file checksums protect any existing ECC files and refuse unowned destination paths, symlinks, local edits or extra files within the managed skill. If a check fails, retain any local work and reconcile against the original release before retrying. A normal write failure triggers rollback. After an abrupt process termination, inspect the reported paths and recover from the original package or a backup before retrying. The installer makes no changes to runtime config or unrelated agent files.

## Publish and test

CI verifies the native OS and Linux distribution matrix above. For each release, use the same version in `VERSION`, the Git tag, and the ZIP filename. The archive requires no release-specific build step.

```bash
python3 scripts/render_adapters.py --check
python3 scripts/validate.py --package
python3 -m unittest discover -s tests -v
```
