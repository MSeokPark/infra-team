# Infra Team · Guide

[한국어](guide.ko.md) · [README](../README.md) · [Verification](../VERIFICATION.md) · [Changelog](../CHANGELOG.md)

## Which way a request goes

| The request | What happens | Messages |
|---|---|---|
| nothing, a question such as "should we use Kubernetes?", or a trouble going on now | an answer and no file: three sentences ready to send, a recommendation with its reason, or the likeliest cause with commands that only read | 1 to 2 |
| how to set something up, asked as a question | the design in the answer and no file, with the sentence that turns it into files | 1 |
| review or validate a design or a configuration | one pass as an outsider, an operator, the people whose data it is and whoever relies on its results; the corrected file is written next to the original, then a short answer | 3 |
| audit the security of a design | the same pass, with the threat model as its file | 3 |
| build a page, or an app to try with a small server | the files one at a time, then a check that runs its test and opens it in a browser | 5 to 9 |
| design from a goal, compare, migrate, analyse an incident, take a product to real operation | the document, then the files its first stage applies | 4 to 6 |
| `--depth standard` or `deep`, `--with <lens>`, or words that ask for a team or an independent check | the team below | 6 or more |

All but the last are the default, `quick`: one pass with no agents and no internal record.

The skill runs at low effort for the turn, whatever the session is set to, because its rules hold what a longer deliberation would have to work out; set the `CLAUDE_CODE_EFFORT_LEVEL` environment variable to choose another level.

### The browser check

After the last file, a build runs `policy.py built`, which checks the files, runs the product's own test once and opens the page in a browser already on the computer: Chrome, Chromium, Edge or Brave.

The browser is headless, has a new temporary profile and no network, and is stopped and removed after a few seconds; a product with a server is started on a free port of this computer with its data in a temporary folder.

It carries out the product's main use at phone size, then presses every control, those that delete last, and as the organiser when the server prints a link with a key; a form is sent as it stands and then twice filled in, since some faults show only on the second use.

It reports script errors, a control that fails or shows a programmer's message, a page wider than the phone, hidden parts that show, controls without a name, hard-to-read text in light and dark mode, and requests to other sites.

It saves one picture of the phone and computer views, which the session looks at once before it answers.

It then goes through the product as the person who asked for it, fixes what looks broken and adds up to three things that person would miss first, in one pass.

Set `INFRA_TEAM_BROWSER` to a browser's path to choose one, or to `off` to skip this step; without a browser, or on Windows, the answer says the page was not opened.

## How the team works

At `standard` and `deep`, Infra Team reviews a design by following paths through it.

Each architect takes one lens, follows its kind of path step by step through what the design says, and reports where the path ends.

The session is the principal: it checks the architects' paths against the design, traces what they left, writes the document and rules every check.

A script then searches the design for every quote and derives the decision, so the result does not rest on the session's own summary.

### Lenses

| Lens | The path it traces | Checks it rules first |
|---|---|---|
| principal | a requirement: each stated requirement to the part of the design that meets it | every check |
| platform | a change: install, upgrade, configuration change, node replacement and rollback | G01, G04 |
| network | a packet: ingress, service to service, DNS, egress and failover | G06 |
| security | an identity: who can reach, read or change what, with which credential, and what is logged | G02, G06 |
| reliability | a failure: a node, disk, zone or dependency is lost, then what is restored from where | G03, G04, G05 |
| gpu | a job: scheduling onto a GPU, driver and runtime match, a GPU fault and its replacement | its profile checks |
| database | a write: commit, replication, failover, schema change and restore | its profile checks |
| storage | a block of data: write, replica placement, rebuild, snapshot and restore | its profile checks |
| cloud | a dependency: a provider service, quota, zone or region fails, and the way out | its profile checks |
| cryptography | a key or certificate: issue, use, rotation, expiry and compromise | its profile checks |
| cost | a unit of load: what it consumes, what it costs and what growth does to the bill | its profile checks |

Platform, network, security and reliability are the core team.

The other six join through a profile or with `--with <lens>`.

### How a path ends

| Ending | Meaning |
|---|---|
| LOSS | data is lost, or cannot be restored within the stated objective |
| BREACH | someone reaches, reads or changes what the design does not intend |
| OUTAGE | the service misses its stated availability |
| STUCK | a change can neither finish nor roll back |
| MISS | a stated requirement is not met |
| GAP | the design does not say what happens |

### What a path may use

A path uses only what the design states and one ordinary event: a single failure, a routine change, or the theft of one credential the design names, with only the access the design gives it.

Whatever else the path needs, such as another actor, a permission or a setting the design does not state, is an assumption.

The architect names the assumption, and the script then counts the path as a GAP.

How a product or a cloud service behaves is knowledge, not an assumption.

### Severity

| Severity | When |
|---|---|
| BLOCKER, CRITICAL | one ordinary event takes the path to LOSS, BREACH or OUTAGE, and the finding names the specific check it defeats |
| HIGH | the design fixes the path to STUCK or MISS, or the design leaves out a control altogether |
| MEDIUM, LOW | a path that needs a second event or an assumption (`assumes`) on a line the design states, and anything else, including a missing detail of a control the design specifies |

### A finding

A finding is one path, written as one JSON object.

| Field | Holds |
|---|---|
| `by` | the lenses that raised it |
| `ends`, `severity` | the ending and the severity above |
| `checks` | the check IDs the path decides |
| `quote` | one unbroken run of words copied from the design, at least 8 characters |
| `path` | trigger, step and ending in under 25 words |
| `assumes` | what the path needs that the design does not state, if anything |
| `fix` | the change, with its values |
| `fixed` | the words in the written document that make the change |
| `open` | a question for the user when the fix would give up a stated requirement; the answer never counts the finding as fixed |

Beside the findings, the review file holds the lists the answer prints.

| Field | Holds |
|---|---|
| `dropped` | the paths the architects traced that do not end badly, with who traced them and why; in a plan, `fixed` holds the words in the document that block the path |
| `decisions` | in a plan, the main decisions, at most six, each looked up in the document; one given twice is kept once |
| `next_steps` | in a plan, at most six things the later stages and the security table add, each with when, looked up like decisions |
| check `reason` | for an open check, what is left to confirm and who confirms it, or `asked` when a question already asks it, so the plan answer does not repeat it |
| `questions` | what only the user can decide: `ask`, the `default` the document assumes and `if_not`, what changes otherwise; the answer shows five |
| `requirements` | for each requirement or claim the design labels with an ID such as R1 or C01: MET with the design's words that meet it, MISS with the findings that show it is not met, or GAP |
| `sound` | the choices that look risky but hold for the stated requirements, each with the design's words and the reason, kept unchanged in the document |

### What the script checks

The session writes its findings and rulings to a file, and `policy.py selfcheck` derives the result from them.

| The review says | The script does |
|---|---|
| a finding quotes the design | searches the design for the quote and records its line number |
| the quote is not there | stops with a validation error that prints the closest line, so the quote is copied or the path ends in GAP |
| a finding has `assumes` | counts the path as a GAP, keeps the claimed ending as `ends_if_assumed`, and on a line the design states counts it as MEDIUM at most |
| a finding is CRITICAL or BLOCKER | requires a LOSS, BREACH or OUTAGE ending and a check other than G10, and otherwise counts it as HIGH |
| a check is FAIL | requires a finding that names the check and defeats it: Critical or Blocker, or HIGH ending in STUCK or MISS; otherwise UNKNOWN |
| a design check is PASS | requires a quote found in the design and no HIGH or worse finding naming the check; otherwise UNKNOWN |
| an implementation check is PASS | records UNKNOWN, because a design review holds no test, official document or approval record |
| G10 | records FAIL while a Critical or Blocker finding stands and PASS otherwise, whatever the review rules, with a note when the ruling differs |
| any other check has no ruling | records UNKNOWN |
| a finding has `fixed` | searches the written document below its change table for those words and reports the line, or that the fix is not there |
| a dropped path has `fixed` | searches the document for those words; the answer lists as designed out only the paths it finds |
| a question or decision is a plain string | reads it as the question or the decision, and notes an entry it cannot read |
| a revised design was written | counts the original lines still present and lists the ones that are gone |
| the design labels requirements or claims | requires a trace for each: a MET needs words found in the design and a MISS a finding of the review, anything else is recorded as GAP, and a labelled ID the review leaves out is printed as not traced |
| a choice is listed as sound | finds its words in the design, leaves it out when its line also carries a HIGH or worse finding, and marks it when the written document changed it |
| any review | counts the design's content lines that a finding, a PASS, a requirement trace or a sound choice cites, and lists the lines nothing cites |
| an implementation check's ID appears nowhere in the document | reports the check as having no verification row |

A quote matches when its words appear in the design as one run of whole words.

Case, emphasis marks, quote marks, list markers and table bars are ignored, and so is punctuation outside numbers.

A changed word, a dropped or added word, a changed number or operator, an ellipsis and words joined from two places do not match.

The decision is REJECT when any check is FAIL, and CONDITIONAL otherwise.

A self-review never returns APPROVE.

Every ruling the script changed is listed under `notes` in the report.

### Depth

| Depth | Who runs | Result |
|---|---|---|
| quick (default) | the session alone, in one pass | the document and the answer |
| standard | one architect per lens: the core four, the profile's and any `--with` | self-review |
| deep | the standard team and the independent design auditor | gate report on the auditor's own evidence |

At deep, a fresh auditor reads the same design without seeing the review, the rulings or the architects' replies.

`policy.py assemble` checks the review as above, then rests every gate on the auditor's evidence.

A Critical or Blocker finding of the review decides G10 only when the auditor reaches the same check.

Measured cost and time per depth are in [VERIFICATION.md](../VERIFICATION.md).

### Modes and documents

The mode is worked out from your sentence, so you need not give one; when the result is not what you meant, put it first, such as `/infra-team compare …`.

| Mode | The request is | Document | It holds |
|---|---|---|---|
| `build` | something to make that runs, such as a web page, an app or a script | the working files, plus `<topic>-design.md` when it runs a server of its own | files complete and working when opened, sample values marked to replace, a layout from phone to desktop, keyboard and screen-reader access and every control working, in the stack the request names; a requested document lists the ways to run it and, when its real use needs a server, plans that next stage; the answer ends with sentences to send that add the real feature or run it another way, such as in a container; a first build with a small server of its own is something to try on your own computer: one server file with nothing to install beside the plugin's tested base files, one database file, an invitation address without which nobody new joins, a test, a backup command and the document with its table specification, and the answer ends with the sentence that takes it to real operation; that request, or one that names users, load or uptime, gets the plan below with the deployment files |
| `plan` | a goal to design | `<topic>-design.md` | a summary with the assumed scale and monthly cost, assumptions with what changes otherwise, a picture of the parts, each part's size and alternative, how it does its job from start to end, access and data, the cost per part, the build order, running it, what can go wrong and how to test it, later stages, and a table specification (columns with types, NULL, key and default, indexes, expected rows, personal data and its retention) when the design defines its own database schema |
| `review` (default) | a design or change to inspect | `<design>-revised`, the corrected file with the original's extension, and a short answer | the file itself with only what the findings require changed, each change marked, and the steps to apply it; on the team path a change table stands at the top |
| `validate` | a design about to be built | the same as a review | the same, opening with go or no-go |
| `audit` | the security of a design | `<topic>-threat-model.md` | assets and trust boundaries, the allowed flows and where each is enforced, each threat with its control |
| `compare` | options to choose between | `<topic>-adr.md` | the options in one table against the same requirements, the choice, and what would reverse it |
| `migration` | a move from one system to another | `<topic>-migration-plan.md` | phases with their checks and stop or rollback triggers, and the point of no return |
| `incident` | a failure to analyse | `<topic>-incident.md` | a timeline with its time zone, confirmed facts apart from hypotheses, recovery options with stop conditions |

Everything one request makes lies in one folder: the one the request names or that already holds the product, otherwise a new folder `<topic>` in the working directory, that directory itself when it is empty, or `~/infra-team/<topic>` when run from the home directory.

A revised design is saved next to the design file, and no existing file is ever overwritten.

On the team path, every implementation check has a row with what to test or collect and the result that passes: in a verification table, or in a plan's failure and test table or build order.

A revised design keeps every line that no finding touches; on the team path the script lists the original lines that are gone.

On the team path with only a goal, the principal sends every architect the same shared baseline of at most ten lines, each architect traces it and proposes changes for its lens, the principal writes the design, and the findings quote that written design.

### Checks and profiles

| Check | Stage | Subject |
|---|---|---|
| G01 | implementation | required components and version compatibility |
| G02 | design | least privilege and security settings |
| G03 | implementation | data loss prevention and recoverability |
| G04 | design | recovery from a failed upgrade, and rollback |
| G05 | design | required availability and fault tolerance |
| G06 | design | customer security and network policy |
| G07 | implementation | a source for each key technical claim |
| G08 | implementation | external system changes and approval records |
| G09 | design | required functions and operational requirements traced |
| G10 | design | open Critical and Blocker risks |

A design check can be passed or failed from the design text.

An implementation check needs a test, an official document or an approval record, so a design review leaves it open unless the design already fails it.

Profiles are [default](../skills/infra-team/profiles/default.json), [air-gapped](../skills/infra-team/profiles/air-gapped.json), [financial](../skills/infra-team/profiles/financial.json), [kubernetes](../skills/infra-team/profiles/kubernetes.json) and [ai-infrastructure](../skills/infra-team/profiles/ai-infrastructure.json).

Each profile adds its own checks, and `ai-infrastructure` also adds the gpu lens.

The `kubernetes` and `ai-infrastructure` profiles are chosen from the request; `air-gapped` and `financial` apply only when the user names them.

Financial is an example customer policy with prescriptive controls, so confirm its applicability with the customer.

## Reading the answer

A review in one pass answers in plain sentences: the verdict, what was wrong with its line, cause and effect, grouped by when to fix it, what is right as it is, what to do first, and at most three questions.

The fixes stand in the corrected file, in an order that a running system survives.

The corrected file keeps what is sound: a configuration comes back whole and ready to use, with a short comment at each change, and a design in words with each changed or new line marked and the steps that bring a running system there.

A plan in one pass answers in at most sixteen lines: what was designed and its monthly cost, the main decisions, the files, the questions that change the design most and the step to start with.

The rest of this section is about the team's answer, which starts with one or two plain sentences, then the block the script printed, unchanged.

A plan's block holds, in order:

1. The document's full path.
2. What to build: the main decisions.
3. Risks already designed out: the paths the architects traced whose countermeasure words the script found in the document, each path once.
4. What only the user can decide: every question, each with the default the document assumes and what changes otherwise.
5. Later stages and security steps: what the next stages and the security table add, and when.
6. The risks left, the worst first, and what is left to confirm: only what the team itself left open, in the team's plain words, without check names.
7. The status line, which says it is a self-review without counting architects or paths, and the next step as its own paragraph, with the command spelled as the user typed it.

Each list in the examples below is shortened: the script shows up to five pitfalls with a "more" line counting the rest, and every question.

A plan's answer carries no line numbers and no path to the check record; the document and the record hold the line numbers.

```text
Design document: /work/infra/internal-git-design.md

### What to build
- GitLab CE 18.x Omnibus on one VM, with the runner on its own VM
- Recovery point 24 hours and recovery time 4 hours (assumed)

### Risks already designed out (12)
- An upgrade without a pinned version skips a required stop ⇒ the version is pinned and the upgrade path is checked
- The backup archive fills the data volume ⇒ backups go to their own volume with an alert
and 7 more, all in the document

### For you to decide (6)
- Does the internal audit policy require per-action admin audit events? (remaining risk #1 below)
- How many users and how much repository data? — default: 200 users, under 200 GB — otherwise: the VM size and the number of nodes change

### Remaining risks (2)
- #1 medium · not in the design: an administrator misuses rights → the free edition's audit events are limited → some changes cannot be traced (assumes: the audit policy requires per-action records) ⇒ keep sending application logs to the SIEM, and decide on the paid edition if per-action audit is required

Checked by the team: a self-review, not an independent audit or an approval (CONDITIONAL: build this stage if the defaults above and the remaining risks are acceptable)

Next: answer the questions above and the document is updated; after editing it yourself, run `/infra-team review /work/infra/internal-git-design.md`.
```

A review's block holds, in order:

1. The path of the design reviewed, or of the revision when one was written, then the decision.
2. Fix first: the findings that break the design as written, each with its line, a short quote, how it ends, the fix and the revision line that makes it.
3. Fix next: the findings that need a second event or an assumption, or end in something milder.
4. What the design leaves out, and the checks nobody could confirm.
5. Each labelled requirement before and after the revision, the choices kept on purpose and the checks to verify when building.
6. What only the user can decide and the status line.

```text
Revised design: /work/session-store/redis-design-revised.md

**REJECT: 4 problem(s) break the design as written** (self-review; not independently audited, not an approval)

### Fix first (4)
| # | Original | What breaks | Fix | Revision |
|---|---|---|---|---|
| 1 | line 32 `TCP 6379 only, other ports between nodes denied` | critical · outage: zone-a fails → the Sentinel vote on 26379 is blocked → no failover | allow TCP 26379 between the nodes | line 51 |
| 4 | line 47 `reuse the existing data directory` | high · cannot finish or roll back: 7.2 writes a newer RDB → 6.2 cannot read it → no 15-minute rollback | keep the 6.2 RDB and a 6.2 standby for 24 hours | needs your decision |

### Fix next (4)
| # | Original | What breaks | Fix | Revision |
|---|---|---|---|---|
| 7 | line 41 `cron on the zone-c node every 10 minutes` | medium · not in the design: zone-c fails → backups stop → a second failure loses more than 30 minutes (assumes: a second failure follows) | run the backup from the current replica | line 70 |

### Requirements: original and revision
| Requirement | Original | Revision |
|---|---|---|
| R1 automatic failover within 30 seconds… | not met (#1, #2) | fix written, line 51, 7 |
| R4 rolling upgrade with under 30 seconds of write pause… | not met (#4, #2) | needs your decision |

### Kept on purpose (4)
- line 22: the data can be regenerated and 30 minutes of loss is allowed, so 5-minute snapshots are enough

### For you to decide (6)
- Run a 6.2 standby, or allow losing the sessions written after the upgrade when rolling back? (remaining risk #4 below)

4/4 architects replied · design checks 6: 0 pass, 6 fail, 0 open · revision: fix written for 11 of 12 findings, 33 of 37 original lines kept · 1 need your decision
```

The check record stays in the session's scratch directory, and the answer does not name it.

It holds the checked findings with their line numbers, the rulings, the script's notes and the review as the session wrote it.

## Install

You need a current Claude Code or Codex CLI.

The policy checker (`policy.py`) and the installer need Python 3.9 or later; `validate.py`, `codex_review.py`, `run_eval.py` and the test suite need Python 3.11 or later.

The installer and the checker use only the Python standard library on macOS, native Windows, Linux and WSL.

### Claude Code plugin

The repository root is a Claude Code plugin and marketplace: `.claude-plugin/plugin.json` describes the plugin and `.claude-plugin/marketplace.json` lists it.

Run these commands inside Claude Code:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

On Claude Code 2.1.275 or later the one-step form `/plugin install infra-team --marketplace MSeokPark/infra-team` also works.

The skill is invoked as `/infra-team <arguments>`, or as `/infra-team:infra-team <arguments>` when another skill has the same name.

The agents are discovered from `agents/` and are named with the plugin prefix, for example `infra-team:infra-security-architect` and `infra-team:infra-design-auditor`.

Plugin agents carry no `permissionMode`, because Claude Code ignores it for plugin agents; read-only is enforced by `tools: Read, Grep, Glob` in each agent file.

Use `/plugin` to update or uninstall it.

### Codex, and Claude Code offline

Clone this repository or download the ZIP from [Releases](https://github.com/MSeokPark/infra-team/releases).

`--platform codex` is the Codex install path and copies the roles from `adapters/codex/`.

`--platform claude` is for offline or air-gapped machines and copies the agents from `agents/`; the skill is then invoked as `/infra-team` and the agents keep their bare names, such as `infra-design-auditor`.

```bash
git clone https://github.com/MSeokPark/infra-team.git infra-team
cd infra-team
python3 scripts/validate.py --package
python3 scripts/install.py install --platform codex --dry-run
python3 scripts/install.py install --platform codex
python3 scripts/install.py install --platform claude    # offline or air-gapped Claude Code only
```

Use one Claude method only.

The script refuses to install for Claude Code when the plugin is installed at the same config directory; run `/plugin uninstall infra-team` first, or keep the plugin and skip the script.

The install defaults to user scope and registers the principal, the four core architects, the auditor and the six specialists.

Use `--core-only` to leave the specialists out.

A profile or a `--with` lens whose specialist is not installed is covered by the principal alone, and the report says so.

To install for one repository, append `--scope project --root /path/to/target-repository`.

The root must already exist.

`install --repair` recovers an interrupted install.

Use a new session after an install or an update.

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
| Azure VMs and other clouds | Follow the procedure for the guest OS, such as RHEL, Azure Linux, Ubuntu or Windows. The skill has no cloud SDK requirement. |

```powershell
py -3 scripts/validate.py --package
py -3 scripts/install.py install --platform codex --dry-run
py -3 scripts/install.py install --platform codex
py -3 scripts/install.py status --platform codex
```

Replace `python3` in the remaining examples with `py -3` or the available Python executable on Windows.

For a project install, pass the project name or path to `--root`, quoted if it contains spaces.

Avoid mixing native Windows and WSL installations in the same target directory.

The skill files, the policy rules and the profile logic are platform-neutral.

The host CLI and the controls it enforces depend on its operating-system support.

CI covers native Windows, macOS and Ubuntu for installation and unauthenticated Claude Code and Codex discovery.

It also runs the package and installer suite in Debian, Fedora, Red Hat UBI 8, 9 and 10, Azure Linux 3, Amazon Linux 2023 and Alpine containers.

A container pass establishes compatibility of the Python package and its lifecycle, independently of authenticated agent execution on that distribution.

## Run it read-only

Give it a goal and any important constraints, or point it at a design file.

| Request | Example arguments |
|---|---|
| New design | `plan Design infrastructure for an internal API with a 30-minute recovery target.` |
| Existing design | `review --profile kubernetes docs/upgrade.md` |
| A design centred on one subject | `migration --with database docs/postgres-16-upgrade.md` |
| Independent audit | `review --depth deep docs/upgrade.md` |

**Claude Code** · start a dedicated session from the target directory.

```bash
claude --permission-mode plan --strict-mcp-config --allowedTools "Read,Grep,Glob,Agent,Write,Bash(python3 -B *)"
```

Then enter `/infra-team review docs/upgrade.md`.

The architects only get Read, Grep and Glob through their `tools` field.

The session writes its document, its review file and the report, and the only shell command it needs is `python3 -B …` for the bundled checker.

A Claude Code result is a self-review, or at deep a self-attested gate report, and tops out at CONDITIONAL.

**Codex** · start a read-only parent session.

```bash
codex --sandbox read-only --ask-for-approval never --disable apps --disable plugins
```

Select `infra-team` in the skill picker or use `$infra-team review docs/upgrade.md`.

In a read-only sandbox the skill pipes the review to the checker on standard input and prints the report without writing a file.

In clients with a permission picker, select Read only before delegation.

The session's sandbox and approval settings apply to its subagents.

Native role files disable supported capabilities but cannot override the parent sandbox or inherited MCP servers.

Start with the organization's read-only MCP configuration or a dedicated environment without write-capable servers and hooks.

The bundled role files disable `hooks`, `apps`, `plugins` and `memories`; `shell_tool` stays on so roles can read files, and the parent read-only sandbox blocks writes.

For managed installations, use the permitted read-only profile or approval mode.

See [Codex permissions](https://learn.chatgpt.com/docs/agent-approvals-security).

Agent prompts and filesystem controls have different enforcement scopes.

The workflow does not grant access to infrastructure or authorize an implementation.

## Check a report by hand

```bash
python3 scripts/validate.py route migration --depth standard --profile kubernetes --with database
python3 scripts/validate.py check report.json --profile kubernetes --candidate candidate.md
```

`route` prints the team for a mode, depth and profile.

`check` re-derives the decision of a gate report, the kind a deep review saves.

| Decision | Meaning | Exit code |
|---|---|---|
| APPROVE | every gate passed with accepted evidence, the audited score is 90 or more, and a runtime receipt proves the runs (Codex only) | 0 |
| CONDITIONAL | no failure, but evidence, a review, the audit or provenance is still missing | 2 |
| REJECT | a gate failed with a counterexample, or the audited score is below 75 | 3 |

Exit code 1 means the reported decision differs from the computed one, and 4 means invalid input.

`selfcheck` and `assemble` exit with 0 once they print a decision, whatever it is, so a finished run never shows as an error; only invalid input exits with 4, and the decision is in the answer and the saved report.

In a gate report, an audited check marked FAIL must carry a counterexample: CONTRADICTED evidence for that check, or an OPEN risk of severity HIGH, CRITICAL or BLOCKER cited together with VERIFIED or DOCUMENTED evidence for that check.

A risk opened on INFERRED or UNKNOWN evidence alone is a gap, not a counterexample, and G10 accepts only CRITICAL or BLOCKER risks.

Otherwise the validator downgrades the FAIL to UNKNOWN and adds the blocker "Unsupported FAIL downgraded to UNKNOWN: <check>".

Missing evidence is UNKNOWN, not FAIL.

A schema 1 report, the Claude Code path, is self-attested and capped at CONDITIONAL; its `structural_decision` field shows the decision before the cap.

The checker verifies consistency, not the truth of the evidence.

See the [gates](../skills/infra-team/references/decision-gates.md), the [report contract](../skills/infra-team/references/report-format.md) and the [forms](../skills/infra-team/templates/) for a report written by hand.

Try the [sample decision](../examples/decision.json) with the [sample candidate](../examples/candidate.md); the expected result is CONDITIONAL.

```bash
python3 scripts/validate.py check examples/decision.json --profile default --candidate examples/candidate.md
python3 scripts/validate.py check examples/blocked-review.json --profile default --candidate examples/blocked-candidate.md --format markdown
```

The second example exits with code 3 and prints the action list that the JSON output holds under `next_actions`.

## Codex approval with a runtime receipt

Use this from a repository checkout with a signed-in Codex CLI.

The verified path was tested with Codex 0.171.0.

The runner needs Python 3.11 or later.

```bash
python3 scripts/codex_review.py examples/synthetic-ready.json --profile default --candidate examples/synthetic-ready.md
```

Supply an existing candidate file and a report containing the approvals scope, the review route and the evidence.

The runner sends those inputs to Codex, so use material cleared for your configured model.

It checks the candidate hash, opens an ephemeral read-only session with network access disabled for tools, and runs the design review and the audit in separate turns.

It verifies native thread IDs, role and parent metadata, and successful completion directly against Codex.

It takes the gate checks from the independent auditor's output and prints the report, the runtime receipt and the validator result to standard output.

`APPROVE` for a schema 2 report requires the verified receipt.

A task path shown by the model alone leaves approval blocked.

The independent auditor, which never sees the author's evidence classes, returns a class per evidence ID and the eight-item score.

The final class is the lower of author and auditor, and the threshold uses the auditor's score (`audit.score`); the author's `score` is reported as `claimed_score`.

Scores of 90 to 100 qualify only with all hard gates satisfied.

Scores of 75 to 89 remain conditional and scores below 75 are rejected.

To replay an archived result, save the output's `report` and `runs` objects separately and use `scripts/validate.py check report.json --profile default --candidate candidate.md --runs runs.json`.

Replaying an unsigned receipt verifies integrity and does not grant approval.

The synthetic example's outcome depends on the live auditor and says nothing about a production system.

In the 2026-12-07 run every gate passed, but the auditor scored it 71 where the author claimed 98, so the result was REJECT.

## Update and uninstall

For the Claude Code plugin, use `/plugin` to update or uninstall.

An update applies from a new session, and an answer from a session still running the earlier version ends by saying that a newer version is installed.

For a script install, use the same platform, scope and root as the original installation.

Check out the intended release before running update.

```bash
python3 scripts/install.py status --platform codex
python3 scripts/install.py update --platform codex --dry-run
python3 scripts/install.py update --platform codex
python3 scripts/install.py uninstall --platform codex --dry-run
python3 scripts/install.py uninstall --platform codex
```

The ownership manifest and file checksums protect files the installer did not write, and refuse unowned destination paths, symlinks, local edits or extra files within the managed skill.

If a check fails, retain any local work and reconcile against the original release before retrying.

A normal write failure triggers rollback.

After an abrupt process termination, inspect the reported paths and recover from the original package or a backup before retrying.

The installer makes no changes to runtime config or unrelated agent files.

## Develop and publish

```bash
python3 scripts/render_adapters.py --check
python3 scripts/check_doc_style.py
python3 scripts/validate.py --package
python3 -m unittest discover -s tests -v
```

`policy.py` is the single source for the lenses, endings, rules and reply shapes.

`render_adapters.py` writes the agent files in `agents/` and `adapters/codex/` and the three instruction files under `references/` from it, and `--check` fails when any of them is stale.

`check_doc_style.py` confirms one sentence per line in the documentation, and `validate.py --package` also runs it.

The behaviour evals in [evals/](../evals/README.md) run the skill against planted designs with a signed-in Claude Code CLI and grade each run per planted defect.

For each release, use the same version in `VERSION`, the Git tag and the ZIP filename.

Run `python3 scripts/set_version.py <version>` to write the version to `VERSION`, `SKILL.md`, `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; CI runs `set_version.py --check`.

Run `python3 scripts/update_versions.py` before a release as well: it fetches the supported versions of common software from endoflife.date and GitHub into `references/versions.md`, which a plan reads instead of searching the web, and `--check` fails when that table is more than 60 days old.

When the operations files in `base/` or their versions change, run `python3 scripts/try_ops.py`, which installs them on two Ubuntu servers in Docker, breaks a site, a container, a server and a backup, and reads which alerts arrive; it takes about twenty minutes and removes what it started.

When `base/host.sh` changes, run `python3 scripts/try_host.py`, which puts the example app on four Ubuntu and Debian servers in Docker and checks from a second computer which ports can be reached, that a broken new version is taken back and that everything runs again after a restart; it takes about fifteen minutes and removes what it started.

The archive requires no release-specific build step.
