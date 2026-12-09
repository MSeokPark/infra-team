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
| Every labelled requirement and claim is traced | MET needs the design's words and MISS a finding, anything else is a GAP, and an ID the review leaves out is printed as not traced |
| A choice kept on purpose is checked | it must be in the design, it is left out when its line also carries a HIGH or worse finding, and a revision that changes it is marked |

## Example

From a run on a Redis Sentinel design written by someone who had not seen the skill's instructions (abridged and translated; the answer itself was in Korean):

```text
**REJECT** (self-review; not independently audited, not an approval)

Team: 4/4 architects replied (platform, network, security, reliability); 9 of their paths kept, 1 dropped

Findings (10; quotes checked against the design):
- F01 CRITICAL OUTAGE [G05, G06] line 32: zone-a fails → Sentinels cannot reach each other on 26379 → no leader vote, no failover ⇒ allow TCP 26379 between the Redis nodes [fixed: line 45]
- F02 CRITICAL OUTAGE [G05] line 20: one zone or one replica restart → one replica left → the master refuses writes (min-replicas-to-write 2) ⇒ min-replicas-to-write 1 [fixed: line 33]
- F03 CRITICAL BREACH [G02] line 37: the app password leaks → CONFIG SET, FLUSHALL, REPLICAOF and ACL SETUSER run ⇒ limit the app user to read, write, keyspace and connection commands [fixed: line 51]
- F04 HIGH STUCK [G04] line 47: roll back → 6.2.14 cannot read the RDB 7.2 wrote → rollback fails ⇒ keep a 6.2 RDB from before the upgrade and restore it [fixed: line 65]

Requirements and claims: 8/8 traced, 5 not met: R1 MISS (F01, F02); R2 MET line 41; R3 MISS (F03, F05); R4 MISS (F04, F02); R5 GAP; C01 MISS (F01); C02 MET line 53; C03 MISS (F04)

Sound choices (3, kept on purpose, 3 unchanged in the document):
- line 21: a 32 GiB VM leaves enough copy-on-write room to fork 9 GiB of data
- line 45: replicas first is right, because a newer replica can replicate from an older master
- line 23: TLS on replication meets R3's encryption of that link

Design lines cited by the review: 16/26 (not cited: line 15, 17, 19, 22, 25, 29, 31, 33, 46, 48)

Revised design: 10/10 findings fixed in it, 31/37 original lines kept (changed or removed: line 20, 32, 37, 41, 47, 54)
```

All four planted defects were named, located on their design line and fixed, both deliberately sound choices were kept and not flagged, and the run took 4 coordinating turns, 0.39 million input tokens and about 5 minutes.

## Compared with asking Claude Code directly

Plain Claude Code is a strong reviewer: on three designs written by someone who had not seen the skill's instructions, it named all 13 planted defects, and so did the skill.

The difference is in what comes back:

| | Plain Claude Code (one run each) | infra-team (two runs each) |
|---|---|---|
| Planted defects named | 13/13 | 13/13 in each run |
| Planted defects fixed in the revised design | 10/13 | 12/13 and 13/13 |
| Original design lines kept in the revision | 45 to 62 percent; none of an English design it translated | 79 to 100 percent |
| Revision length against the original | 3.8 to 5.3 times | 2.0 to 3.4 times |
| Deliberately sound choices kept | 2 of 7 | 13 of 14 |
| Each finding on a design line, its quote checked | no | every finding |
| Labelled requirements and claims traced | some, in prose, unchecked | all 8 in every run, checked by the script |
| Decision | the model's judgment | computed from the findings by rule, capped at CONDITIONAL |
| Input tokens and turns | 0.33 to 0.47 million, 5 or 6 | 0.37 to 0.44 million and 4, once 0.52 million and 5 |

In the same runs the skill rated a deliberately sound choice HIGH or worse in 3 of 6 reviews; each was an arguable path on documented behaviour, and plain Claude Code raised one of them too.

Use the skill when you want your own design back with its defects fixed, every requirement accounted for and every claim tied to a line; ask Claude Code directly when you want a fresh rewrite or a quick opinion.

## Depth and cost

| Depth | Who runs | Measured (2.1.0) |
|---|---|---|
| quick | the session alone on every lens | 0.29 million input tokens, 4 turns, about 3 minutes |
| standard (default) | one architect per lens, then the session | 0.37 to 0.43 million, 4 turns, about 4 to 6 minutes |
| deep | the standard team and an independent auditor, with a gate report | not yet measured for 2.x |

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
