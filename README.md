# Infra Team

[한국어](README.ko.md) · [Guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

A Claude Code plugin and Codex skill that designs and reviews infrastructure: ask in one sentence and get a design document you can build from, or point it at your design and get it back with its problems fixed.

It never touches your infrastructure; it reads and writes documents only.

## Quick start

Install it inside Claude Code and start a new session:

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

Then ask in one sentence, in any language:

```text
/infra-team We want to try an internal wiki first. How should we set it up?
```

After three to five minutes you get a design document saved in your project and an answer that starts with what to build.

## What to ask

One sentence is enough, and three things make the design fit you better.

| Say | For example | What changes |
|---|---|---|
| What it is for | "to try it first", "for production" | a trial gets the smallest setup that runs, with redundancy left for a later stage; production gets redundancy now |
| What you have | "we only have two VMs", "we already run Kubernetes" | the design uses those resources; without them it picks the simplest platform, such as one VM with Docker Compose, and asks |
| How big | "300 staff", "about 2 TB" | the sizes and the point at which to grow |

```text
/infra-team We only have two VMs. Set up an internal package repository with Nexus.
/infra-team Design a production VPN for 300 staff working from home.
/infra-team review docs/redis-sentinel.md
```

Whatever you leave out becomes an assumption with a default, written in the document and asked at the end of the answer.

A request to make something that runs gets the working files.

```text
/infra-team Make a guestbook web app in this folder.
```

A page is one file to open; a small app that keeps data comes with one server file that needs nothing installed, a test and a backup command, to try on your own computer.

When it is time for real users, send `/infra-team take this folder to stage 2 (real operation)`: the team traces and checks the plan and adds HTTPS, the deployment files, backups kept elsewhere and monitoring.

## What you get

**The design document**, here `internal-wiki-design.md`, in this order:

- a summary with the platform, the scale it assumes and the stage it builds
- stages: 1 a trial, 2 production, 3 growth, each with its sizes, what the next stage adds and when to move on
- assumptions and open decisions, each with the default used and what changes otherwise
- decisions, each with the alternative not taken and when to switch
- topology and flows with ports, security and access, and a security table: each risk, what blocks it now and what to add at which stage
- how people and other systems connect, with the settings each needs
- day-two operations: upgrade and rollback (and what a rollback loses), backup and restore
- failures and tests with the result that passes, and the build order with a minimal configuration to start from
- for an application with its own database, such as PostgreSQL or MariaDB, a table specification: each table's columns with types, NULL, key and default, its indexes, the rows it expects and the personal data it holds with its retention rule

**The answer**, from a real run (abridged and translated; the answer itself was in Korean):

```text
For a trial I designed the smallest setup: Wiki.js 2.5, PostgreSQL 16 and Caddy (HTTPS with an internal
certificate) under Docker Compose on one VM in the internal network. It assumes 10 to 30 users and a few hundred
pages; redundancy comes in stage 2. Until then an encrypted backup goes to another host every day, and only
the internal network and the VPN can reach it.

Design document: /home/you/work/internal-wiki-design.md

### What to build
- Docker Compose on one VM, images pinned by digest
- Caddy ends TLS on 443 with a certificate from the internal CA
- Local accounts in stage 1, SSO in stage 2
- An encrypted dump to another host every day, kept 7 days
…

### Risks already designed out (13)
- A failed upgrade cannot go back to the previous tag ⇒ the document rolls back with the last dump and the previous digest
- Logs and attachments fill the disk and stop database writes ⇒ log rotation and a usage alert
…
and 8 more, all in the document

### For you to decide (5)
- Will the wiki hold confidential or personal data? — default: no — otherwise: SSO, MFA and audit logs move into stage 1
- Is one VM with Docker Compose right, or do you run Kubernetes? — default: one VM with Docker Compose — otherwise: a Helm chart and PVCs
…

### Later stages and security steps (6)
- Stage 2: a standby VM on another physical host, recovery within 4 hours
- Stage 2: SSO (OIDC) and MFA
- Stage 2: central logs kept 30 days
- Stage 3: a managed database and more than one wiki server
…

### Remaining risks (2)
- #1 low · not in the design: the VM fails → no standby → the wiki is down until it is rebuilt and restored
  (assumes: no availability target, accepted in stage 1) ⇒ a standby VM on another physical host in stage 2
…

Verdict: build this stage if the defaults above and the remaining risks are acceptable. This review is
automated: a person who will run the system still signs it off.

Next: answer the questions above and the document is updated; to have it reviewed again after editing it
yourself, send `/infra-team review /home/you/work/internal-wiki-design.md`.
```

The team traced each path through the design before it was saved: the risks it already designed out are listed, the ones left are ranked, and the self-review is capped at CONDITIONAL, never an approval.

## Keep going

- **Answer the questions** in the same session, such as "we have Azure AD and 80 users", and the document is updated in place.
- **Move to the next stage**: "take this to production" writes stage 2 into the same document.
- **Edit it yourself**, then `/infra-team review <document>` checks your version.
- **Review a design you already have**: `/infra-team review docs/redis-sentinel.md` leaves your file as it is and saves `redis-sentinel-revised.md` next to it, with a change table at the top and every changed line marked; the answer lists what to fix first, each with the original line, what breaks, the fix and the revision line.

## Modes and options

The mode and profile are inferred from the request; options set them explicitly.

| Mode | The request is | You get |
|---|---|---|
| `build` | something to make that runs, such as a web page, an app or a script | the working files, plus `<topic>-design.md` when it runs a server of its own |
| `plan` | a goal to design | `<topic>-design.md` |
| `review` (default for a file) | a design or change to inspect | `<design>-revised.md` next to the design |
| `validate` | a design about to be built | `<design>-revised.md` next to the design |
| `audit` | the security of a design | `<topic>-threat-model.md` |
| `compare` | options to choose between | `<topic>-adr.md` |
| `migration` | a move from one system to another | `<topic>-migration-plan.md` |
| `incident` | a failure to analyse | `<topic>-incident.md` |

| Option | Values |
|---|---|
| Depth | `quick` (one pass, about 2 minutes, the default for a plan from a goal in a sentence or two), `standard` (a team of architects, 3 to 5 minutes, the default for reviews, plans from a file and requests for production), `deep` (adds an independent auditor) |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

```text
/infra-team plan --depth quick Design infrastructure for an internal API with a 30-minute RTO.
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
```

The document goes to the folder you name, otherwise next to the design or into your project folder, or `~/infra-team/` when you run it from your home folder, and never over an existing file.

While it works, each step starts with one short sentence that says what is happening and how long it takes.

Before it writes, the skill lists the folder and searches it for the names it will use, so a setup that asks before a new or changed file, through a hook or a permission prompt, has seen that search and has nothing to ask.

A build with a test file runs the checking script once after the last file, which checks the files and runs that test, so the answer says whether the tests passed; a setup that questions the first command of a session asks about that one once.

A game with numbers to tune is tested by playing it without a page, and a server never stores a score or a total the page reports but works it out itself.

A plan that is applied as files, such as Helm values or Kubernetes manifests, comes with those files next to the document.

## When not to use it

- You need the change applied, deployed or scaled: it never writes to or operates infrastructure.
- You need application code reviewed: it reads infrastructure designs, not code diffs.
- You need an approval: in Claude Code the same session writes and checks the review, so the result is a self-review; only the Codex review runner, `scripts/codex_review.py`, with an independent auditor and a runtime receipt, can approve.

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

Python 3.9 or later is needed for the checker and the installer.

Start a new session after installing.

The command is `/infra-team` in Claude Code, `/infra-team:infra-team` when another skill has the same name, and `$infra-team` in Codex.

## Updating

Run these in a terminal, then start a new session:

```bash
claude plugin marketplace update infra-team
claude plugin update infra-team@infra-team
```

A session that was already open keeps running the version it started with.

Run there, the answer ends with a line saying that a newer version is installed.

What changed in each version is in the [changelog](CHANGELOG.md).

## More

- [Guide](docs/guide.md): how the team traces a design, what the bundled script checks, how to read every part of the answer, install on every OS
- [Verification](VERIFICATION.md): every measured run, including blind comparisons with Claude Code used without the skill and the runs that failed

## License

[MIT](LICENSE)
