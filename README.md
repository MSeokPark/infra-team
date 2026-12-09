# Infra Team

[한국어](README.ko.md) · [Guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

A Claude Code plugin and Codex skill for **read-only infrastructure design and design review**: ask in one sentence, or point it at a design file.

A team of architects traces change, traffic, access and failure paths through the design, a bundled script checks every finding against the design text, and you get a design document in your project with an answer that says what to build, what to decide and what is left.

> **Trust boundary:** in Claude Code the same session writes the review and runs the checker, so the result is a self-review capped at **CONDITIONAL**.
>
> Only the Codex review runner, with a runtime receipt and an auditor blind to the author's evidence classes, can reach **APPROVE**.
>
> The script verifies that each finding is grounded in the design and that each ruling follows the rules; it does not verify that the infrastructure works.

## Quick start

Install it inside Claude Code and start a new session:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Then ask in one sentence, in any language:

```text
/infra-team I want an internal Git server for our company network
```

You get a design document saved in your project, here `git-server-design.md`: the scale it assumes and sizes for that scale, one table of assumptions and open decisions with the default it used, each decision with the alternative not taken and when to switch, topology and flows, security and access, day-two operations, a failure and test table, and a build order.

The answer starts with the design (from a real run, abridged and translated; the answer itself was in Korean):

```text
I designed the server as GitLab CE 18.x on the internal network only: one GitLab VM and a separate
VM for CI runners, with no access from the internet. It assumes about 200 users and 1,000
repositories; those are defaults to confirm.

Design document: /home/you/work/git-server-design.md

### What to build
- GitLab CE 18.x Omnibus on one VM, CI runners on a separate VM
- HTTPS 443 and Git SSH 22, host admin SSH moved to 2222
- AD LDAP sign-in and 2FA for everyone
- Nightly gitlab-backup, with the secrets kept apart from the backups

### Caught by the team and designed out (12)
- An unpinned upgrade skips a required stop ⇒ the version is pinned and checked against the upgrade path
- A replacement VM lacks the same package version and the old SSH host keys ⇒ both are kept with the backup
- Moving admin SSH in the wrong order locks admins out ⇒ the build order opens the new port before closing the old one
…

### For you to decide (6)
- What recovery point and time can you accept? — default: 24 hours and 4 hours — otherwise: back up more often or add a warm standby VM
- Do CI jobs build Docker images? — default: no — otherwise: add a separate, isolated runner VM
…

### Remaining risks (2)
- #1 medium · not in the design: an administrator misuses their rights → CE keeps few audit events → some changes
  cannot be traced to a person (assumes: an internal policy requires per-action admin audit) ⇒ keep shipping the
  application logs to the SIEM, and move to Premium if detailed audit is mandatory
…

Checked by the team (4 architects traced 15 paths): a self-review, not an independent audit or an approval (CONDITIONAL)
Next: answer the questions above and the document is updated; after editing it yourself, run
`/infra-team review /home/you/work/git-server-design.md`.
Check record: /tmp/<scratch>/report.json
```

Answer the questions and the document is updated, or edit it yourself and review it.

## Review a design you have

```text
/infra-team review docs/redis-sentinel.md
```

The design is left as it is; the revision is saved next to it as `redis-sentinel-revised.md`, with a change table at the top and every changed or added line marked.

The answer starts with what to change first (from a real run on a design written by someone who had not seen the skill's instructions, abridged and translated):

```text
Revised design: /home/you/work/docs/redis-sentinel-revised.md

**REJECT: 4 problem(s) break the design as written** (self-review; not independently audited, not an approval)

### Fix first (4)
| # | Original | What breaks | Fix | Revision |
|---|---|---|---|---|
| 1 | line 32 `only TCP 6379 allowed between the nodes` | critical · outage: zone-a fails → the firewall blocks the Sentinel vote on 26379 → no failover | allow TCP 26379 between the Redis nodes | line 51 |
| 2 | line 20 `min-replicas-to-write 2` | critical · outage: one replica drops out → the master refuses writes and stays master | min-replicas-to-write 1 | line 7 |
| 3 | line 37 `~orders:* +@all` | critical · unintended access: the app password leaks → ACL SETUSER, CONFIG SET and FLUSHALL on every prefix | limit the app user to read, write and keyspace commands | line 62 |
| 4 | line 47 `reuse the existing /var/lib/redis` | high · cannot finish or roll back: 7.2.5 writes a newer RDB → 6.2.14 cannot read it → no 15-minute rollback | keep a 6.2 RDB from before the upgrade and a synced 6.2.14 standby for 24 hours | needs your decision |

### Fix next (4)
…

### Requirements: original and revision
| Requirement | Original | Revision |
|---|---|---|
| R1 (availability): one zone fails, … | not met (#1, #2) | fix written, line 51, 7 |
| R2 (recovery): data is regenerable, … | met, line 41 | kept, line 68 |
| R4 (change): rolling upgrade, … | not met (#4, #2) | needs your decision |
…

### Kept on purpose (4)
- line 19: one Sentinel per zone with quorum 2 keeps a majority when a zone is lost
- line 21: a 32 GiB VM leaves copy-on-write room for the BGSAVE fork
…

4/4 architects replied · design checks 6: 0 pass, 6 fail, 0 open · revision: fix written for 11 of 12 findings,
33 of 37 original lines kept · 1 need your decision
Check record: /tmp/<scratch>/report.json
```

## Compared with asking Claude Code directly

Plain Claude Code is a strong designer and reviewer, and it finds problems as well as the skill does; the difference is what comes back.

All runs below had this machine's hooks and plugins turned off, one run per arm unless noted, plans on 3.0.1 and reviews on 3.0.0; the full results, including the runs that failed, are in [VERIFICATION.md](VERIFICATION.md).

**One-sentence plans**, on three requests held out for 3.0.1 (S3-compatible object storage, central log collection, RabbitMQ):

| | Plain Claude Code | infra-team |
|---|---|---|
| What you get | an answer in the chat that is the design, 793 to 1,105 words | a design document in your project, 1,186 to 1,488 words, and a 441 to 530 word answer |
| Pitfalls an experienced engineer expects (8 per request), marked handled by both of two blind judges | 9 of 24 | 17 of 24 |
| Build order, sized values | 2 of 3, 1 to 14 values | 3 of 3, 13 to 23 values |
| Blind judges preferring it, as an engineer who has run the product | 0 of 6 | 6 of 6 |
| Blind judges preferring it, as the newcomer who asked | 1 of 6 | 5 of 6 |
| Input tokens, turns, time | 0.09 million, 2, about a minute | 0.25 to 0.30 million, 3 or 4, about 4 minutes |

On the 3.0.0 requests (Keycloak, Harbor, Vault), counted by hand, plain Claude Code met 24 of 24 pitfalls and the skill 23; the judges then named what the skill's designs left out, such as client settings for an identity provider and a secrets service that needs the cluster it serves, and 3.0.1 made each a rule.

The judges credit the skill's document with sizes and when to scale up, assumptions with their defaults, a build order with a check for each step, failure tests, and how clients connect, and plain Claude Code with easier reading.

They still found product mistakes in the skill's designs, such as two services on one port and a file backup of a running log store, and most named process words in the chat answer, which a newcomer cannot act on.

**Reviews**, on three held-out designs with planted defects and deliberately sound choices:

| | Plain Claude Code | infra-team |
|---|---|---|
| Planted defects named | 13 of 13 | 12 of 13; a second run of the missed one named it |
| Planted defects fixed in the revision, by hand | 13 of 13 | 12 of 13 |
| Original design lines kept in the revision | 48 to 67 percent | 88 to 91 percent |
| Revision length against the original | 4.2 to 4.8 times | 2.2 to 2.7 times |
| Deliberately sound choices kept | 3 of 7 | 7 of 7, none flagged |
| Each finding on a design line, its quote checked | no | every finding |
| Decision | the model's judgment | computed from the findings by rule, capped at CONDITIONAL |
| Input tokens, turns | 0.15 to 0.16 million, 3 | 0.26 to 0.28 million, 3 |

Use the skill when you want a design document to build from, with its assumptions and the questions that would change it, or your own design back with its defects fixed and its sound parts kept; ask Claude Code directly when you want a quick opinion or a fresh rewrite for a third to a half of the tokens.

## What the script enforces

| Rule | Effect |
|---|---|
| Every finding quotes the design | a quote that is not one unbroken run of the design's words stops the run with the closest line to copy |
| Critical means one event to loss, breach or outage | any other Critical finding is counted as HIGH, and a path that needs an assumption on a stated line as MEDIUM |
| A FAIL needs a finding that defeats the check | otherwise the check is UNKNOWN, so a missing detail never rejects a design |
| A PASS needs the design's own words | otherwise UNKNOWN; implementation checks stay open for tests and approvals |
| A fix must be in the written document | each finding shows the document line that fixes it, or that the fix is missing |
| A pitfall shown as designed out must be in the document | only the paths whose countermeasure words the script finds are listed |
| A revised design keeps the author's text | the original lines that were changed or removed are counted |
| Every labelled requirement and claim is traced | MET needs the design's words and MISS a finding, anything else is a GAP, and an ID the review leaves out is printed as not traced |
| A choice kept on purpose is checked | it must be in the design, it is left out when its line also carries a HIGH or worse finding, and a revision that changes it is marked |

## How it works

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

Anything else the path needs is an assumption, and a fact only you can give, such as your scale, becomes a question with the default the document uses.

## Depth and cost

| Depth | Who runs | Measured (3.0.x, hooks off) |
|---|---|---|
| quick | the session alone on every lens | 0.16 to 0.17 million input tokens, 3 turns, about 1.5 to 2 minutes |
| standard (default) | one architect per lens, then the session | a review 0.26 to 0.28 million, 3 turns, about 3.5 to 4.5 minutes; a plan 0.24 to 0.30 million, 3 or 4 turns, about 3 to 4 minutes |
| deep | the standard team and an independent auditor, with a gate report | not yet measured for 3.x |

Input tokens are mostly cache reads.

Measured the same way, 2.1.0 costs about the same; the higher numbers published for it included this machine's hook retries.

## Modes

| Mode | The request is | You get |
|---|---|---|
| `plan` | a goal to design or build | `<topic>-design.md` |
| `review` (default for a file) | a design or change to inspect | `<design>-revised.md` next to the design |
| `validate` | a design about to be built | `<design>-revised.md` next to the design |
| `audit` | the security of a design | `<topic>-threat-model.md` |
| `compare` | options to choose between | `<topic>-adr.md` |
| `migration` | a move from one system to another | `<topic>-migration-plan.md` |
| `incident` | a failure to analyse | `<topic>-incident.md` |

The document goes to the folder you name, otherwise next to the design or into your project folder, and never over an existing file; the check record stays in the session's scratch directory.

The mode and profile are inferred from the request; options set them explicitly.

```text
/infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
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

The command is `/infra-team` in Claude Code, `/infra-team:infra-team` when another skill has the same name, and `$infra-team` in Codex.

## Upgrading from 2.x

- `claude plugin marketplace update infra-team` and then `claude plugin update infra-team@infra-team`, run in a terminal, bring the plugin to 3.0.0; start a new session afterwards.
- The document is now saved in your project, a plan as `<topic>-design.md` and a revision as `<design>-revised.md` next to the design; the check record stays in the scratch directory.
- The answer leads with the document's path and then the design or what to fix first, and the team line comes last.
- The review fields `decisions`, `questions` and `open` are new and optional, and G10 now always follows from the findings; see the [changelog](CHANGELOG.md).

From 1.x, `--audit` still means `--depth deep`, and reports saved by 1.x are still checked against the 1.x routing table.

## More

- [Guide](docs/guide.md): how a review works, what the script checks, how to read the answer, install on every OS, Codex receipts
- [Gates](skills/infra-team/references/decision-gates.md), [report contract](skills/infra-team/references/report-format.md) and [evals](evals/README.md)
- Checks: `python3 scripts/validate.py --package && python3 -m unittest discover -s tests`

## License

[MIT](LICENSE)
