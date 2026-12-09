# Infra Team

[한국어](README.ko.md) · [Guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

A Claude Code plugin and Codex skill for **read-only infrastructure design and design review**.

A team of architects traces change, traffic, access and failure paths through your design, a bundled script checks every finding's quote against the design text, and you get a decision with located findings, a revised design and a verification table.

> **Trust boundary:** in Claude Code the same session writes the review and runs the checker, so the result is a self-review capped at **CONDITIONAL**.
>
> Only the Codex review runner, with a runtime receipt and an auditor blind to the author's evidence classes, can reach **APPROVE**.
>
> The script verifies that each finding is grounded in the design and that each ruling follows the rules; it does not verify that the infrastructure works.

## What it does

Give it a goal or a design file.

```text
/infra-team review docs/redis-sentinel.md
/infra-team Design a Cilium-based security and monitoring system for our Kubernetes cluster
```

Each architect follows one kind of path step by step through what the design says and reports where it ends:

| Lens | The path it traces |
|---|---|
| principal (the session) | a requirement, to the part of the design that meets it |
| platform | a change: install, upgrade, configuration change, rollback |
| network | a packet: ingress, service to service, DNS, egress |
| security | an identity: who can reach, read or change what |
| reliability | a failure: what is lost and what is restored from where |

GPU, database, storage, cloud, cryptography and cost lenses join through a profile or `--with <lens>`.

A path ends in LOSS, BREACH, OUTAGE, STUCK, MISS or GAP, and it may use only what the design states plus one ordinary event.

Anything else the path needs is an assumption, and the script counts such a path as a GAP rather than a defect.

## What the script enforces

| Rule | Effect |
|---|---|
| Every finding quotes the design | a quote that is not one unbroken run of the design's words stops the run with the closest line to copy |
| Critical means one event to loss, breach or outage | any other Critical finding is counted as HIGH |
| A FAIL needs a finding that defeats the check | otherwise the check is UNKNOWN, so a missing detail never rejects a design |
| A PASS needs the design's own words | otherwise UNKNOWN; implementation checks stay open for tests and approvals |
| A fix must be in the written document | each finding shows the document line that fixes it, or that the fix is missing |
| A revised design keeps the author's text | the original lines that were changed or removed are listed |

## Example

From a run on a Redis Sentinel design written by someone who had not seen the skill's instructions (abridged and translated; the answer itself was in Korean):

```text
**REJECT** (self-review; not independently audited, not an approval)

Team: 4/4 architects replied (platform, network, security, reliability)

Findings (8; quotes checked against the design):
- F01 CRITICAL OUTAGE [G05, G06] line 32: zone-a fails → the remaining Sentinels cannot reach each other on 26379 → no failover ⇒ allow TCP 26379 between the Redis nodes [fixed: line 43]
- F02 CRITICAL OUTAGE [G05] line 20: one zone fails → one healthy replica → the master refuses writes (min-replicas-to-write 2) ⇒ min-replicas-to-write 1 [fixed: line 31]
- F03 CRITICAL BREACH [G02, G06] line 37: the app password leaks → FLUSHALL, CONFIG SET and ACL SETUSER run ⇒ limit the app user to read, write and connection commands on its keys [fixed: line 49]
- F04 HIGH STUCK [G04, G09] line 47: roll back after promoting 7.2.5 → 6.2.14 cannot read the newer RDB → rollback fails ⇒ keep a 6.2 RDB and rehearse the rollback with it [fixed: line 67]

Revised design: 8/8 findings fixed in it, 33/37 original lines kept (changed or removed: line 20, 32, 37, 47)
```

All four planted defects were named, located on their design line and fixed, both deliberately sound choices were kept and not flagged, and the run took 4 coordinating turns, 0.38 million input tokens and about 4 minutes.

## Depth and cost

| Depth | Who runs | Measured (2.0.0, one run each) |
|---|---|---|
| quick | the session alone on every lens | 0.28 million input tokens, 4 turns, about 2.5 minutes |
| standard (default) | one architect per lens, then the session | 0.35 to 0.39 million, 4 turns, about 3 to 4.5 minutes |
| deep | the standard team and an independent auditor, with a gate report | not yet measured for 2.0.0 |

Input tokens are mostly cache reads; one of the 4 turns on the measuring machine was a local hook retry.

The full results, including the runs that failed, are in [VERIFICATION.md](VERIFICATION.md).

## Modes

| Mode | The request is | You get |
|---|---|---|
| `plan` | a goal to design or build | `design.md` |
| `review` (default) | a design or change to inspect | `design-revised.md` |
| `validate` | a design about to be built | `design-revised.md` |
| `audit` | the security of a design | `threat-model.md` |
| `compare` | options to choose between | `adr.md` |
| `migration` | a move from one system to another | `migration-plan.md` |
| `incident` | a failure to analyse | `incident.md` |

The mode and profile are inferred from the request; options set them explicitly.

```text
/infra-team:infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team:infra-team review --profile kubernetes docs/upgrade.md
/infra-team:infra-team migration --with database docs/postgres-16-upgrade.md
$infra-team review --depth deep docs/upgrade.md
```

| Option | Values |
|---|---|
| Depth | `quick`, `standard` (default), `deep` |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

## When not to use it

- You need the change applied, deployed or scaled: this team never writes to or operates infrastructure.
- You need application code reviewed: it reads infrastructure designs, not code diffs.
- You need an approval from Claude Code alone: use the Codex review runner, `scripts/codex_review.py`.

## Install

**Claude Code (plugin):** run these commands inside Claude Code.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

**Codex, or Claude Code offline:** install from a checkout.

```bash
git clone https://github.com/MSeokPark/infra-team.git && cd infra-team
python3 scripts/install.py install --platform codex    # or --platform claude when offline
```

Use one Claude method only: the script refuses to install when the plugin is already installed.

The checker and the installer need Python 3.9 or later; the rest of the tooling needs Python 3.11 or later.

Start a new session after installing.

With the plugin the command is `/infra-team:infra-team`, with the script install `/infra-team`, and in Codex `$infra-team`.

## Upgrading from 1.x

- `--audit` still works and means `--depth deep`.
- Reports saved by 1.x are still checked against the 1.x routing table.
- A finding now needs a quote copied from the design, and a FAIL needs a finding that defeats the check; see the [changelog](CHANGELOG.md).

## More

- [Guide](docs/guide.md): how a review works, what the script checks, install on every OS, Codex receipts
- [Gates](skills/infra-team/references/decision-gates.md), [report contract](skills/infra-team/references/report-format.md) and [evals](evals/README.md)
- Checks: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## License

[MIT](LICENSE)
