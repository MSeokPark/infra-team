# Infra Team

[한국어](README.ko.md) · [Guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

A Claude Code plugin and Codex skill that builds small apps and designs and reviews infrastructure: ask in one sentence and get something that runs, a design you can build from with its files, or a review of your own design that says what to fix today and how.

It never touches your infrastructure; it writes only the documents and files you ask for.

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

After about two to five minutes you get a design document and the files that start it, saved in your project, and a short answer that says how to begin.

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

A page opens with a double click; a small app that keeps data for several people comes with one server file that needs nothing installed, a test and a backup command, and colleagues on the office network who have the invitation address can use it from the first start.

What such products have in common, such as forms, undo, backups, names and sign-in, comes from tested files of the plugin that the check puts beside the product, such as `app-base.js`; keep them in the same folder.

A design for your own Linux servers gets its operations the same way: `ops.sh` and its three files watch servers, sites, containers and certificates, alert by mail, chat and phone, back up to two places and try the newest backup every week, and you fill in one settings file.

Before it answers, it runs the app's test and opens the app in a browser at phone and computer size to try its main use.

When it is time for real users, send `/infra-team take this folder to stage 2 (real operation)`: it adds HTTPS, the deployment files, backups kept elsewhere and monitoring.

## What you get

**A design**, here `internal-wiki-design.md` with a folder of the files its first stage applies:

- a summary with the scale it assumes, its monthly cost and what the first stage does not have yet
- assumptions, each with what changes if it is different
- a picture of the parts and flows, and each part with its size, why it was chosen and when to switch
- how it does its job from start to end, who may do what, and where data and secrets live
- the cost of each part, and a build order with what shows each step is done
- running it: updates and how to go back, a backup and a tried restore, alerts and what to do in the likely events
- what can go wrong with how to test it, and what later stages add
- for an application with its own database, such as PostgreSQL or MariaDB, a table specification: each table's columns with types, NULL, key and default, its indexes, the rows it expects and how long they are kept

**The answer**, from a real run (abridged and translated; the answer itself was in Korean):

```text
I made a design and the files to try an internal wiki on one computer. It runs Wiki.js, an open-source wiki,
with Docker and costs nothing. I sized the trial for 5 to 10 people.

Why it is set up this way
- Wiki.js 2.5 + PostgreSQL 16: a free wiki many people already use instead of a new one; company sign-in (SSO)
  can be added later with a setting.
- One Docker Compose file: one command to start or remove it, and the same file moves to a server later.
- Only your computer can open it at first; open it to the office network in .env when colleagues join.
- Try the backup and the restore first, before real content goes in.

Files
- internal-wiki-design.md: build order, access, operations and the next stage
- internal-wiki/compose.yaml, env.example, backup.sh, restore.sh

Questions that change the design
- Do you use Google Workspace or Microsoft 365? The sign-in for real use depends on it.
- Will the trial become the real wiki? I assumed yes, so the content moves with a backup file.
…

To start: install Docker Desktop, then run
cd internal-wiki && cp env.example .env && chmod +x backup.sh restore.sh
…
```

That run took about two minutes.

**A review** writes the corrected version next to your file and answers with the verdict, what was wrong and what it would have done to whom, in the order to fix it, what is right as it is, and what to do first.

## Keep going

- **Answer the questions** in the same session, such as "we have Azure AD and 80 users", and the document is updated in place.
- **Move to the next stage**: "take this to production" writes stage 2 into the same document.
- **Edit it yourself**, then `/infra-team review <document>` checks your version.
- **Review a design you already have**: `/infra-team review docs/redis-sentinel.md` leaves your file as it is and saves the corrected one next to it as `redis-sentinel-revised.md`, with every change marked and the steps that bring a running system there.
- **Get only the answer**: add "just the answer, no file", and each problem comes with its fix in one line.
- **Ask for a second opinion**: `--depth standard` or "have the team check it" brings in architects for platform, network, security and reliability, and a script that checks every quote against the design.

## Modes and options

The mode and profile are inferred from the request; options set them explicitly.

| Mode | The request is | You get |
|---|---|---|
| `build` | something to make that runs, such as a web page, an app or a script | the working files, plus `<topic>-design.md` when it runs a server of its own |
| `plan` | a goal to design | `<topic>-design.md` |
| `review` (default for a file) | a design, change or configuration to inspect | the corrected file as `<design>-revised` next to the original, and a short answer |
| `validate` | a design about to be built | the same, opening with go or no-go |
| `audit` | the security of a design | `<topic>-threat-model.md` |
| `compare` | options to choose between | `<topic>-adr.md` |
| `migration` | a move from one system to another | `<topic>-migration-plan.md` |
| `incident` | a failure to analyse | `<topic>-incident.md` |

| Option | Values |
|---|---|
| Depth | `quick` (one pass, 2 to 7 minutes, the default), `standard` (a team of architects, several times the tokens), `deep` (adds an independent auditor) |
| Profile | `default`, `air-gapped`, `financial`, `kubernetes`, `ai-infrastructure` |
| `--with` | `platform`, `network`, `security`, `reliability`, `gpu`, `database`, `storage`, `cloud`, `cryptography`, `cost` |

```text
/infra-team plan --depth standard Design infrastructure for an internal API with a 30-minute RTO.
/infra-team review --profile kubernetes docs/upgrade.md
/infra-team migration --with database docs/postgres-16-upgrade.md
```

The document goes to the folder you name, otherwise next to the design or into your project folder, or `~/infra-team/` when you run it from your home folder, and never over an existing file.

While it works, each step starts with one short sentence that says what is happening and how long it takes.

Before it writes, the skill lists the folder and searches it for the names it will use, so a setup that asks before a new or changed file, through a hook or a permission prompt, has seen that search and has nothing to ask.

The plugin's own files beside a build are copied by the checking script and not written by Claude, so a hook that looks at each new file does not see them; their names stand in the command before it runs, and a file that is already there is never replaced.

A build runs the checking script after the last file: it checks the files, runs the test and opens the page in a browser already on your computer (Chrome, Chromium, Edge or Brave), with a temporary profile and no network, so the answer says what was tried.

Set `INFRA_TEAM_BROWSER=off` to skip the browser; without one, the answer says the page was not opened.

A setup that questions the first command of a session asks about that one once.

The skill works at low effort, since its rules hold what longer thinking would work out; set `CLAUDE_CODE_EFFORT_LEVEL` to choose another level.

It does more than a plain request, so it mostly costs more and leaves less to do, here as the range over the last test runs (`VERIFICATION.md`):

| Request | Tokens against plain Claude Code | Work left before real use, plain against this |
|---|---|---|
| Build | 1.2 to 1.3 times | 2.3 to 3.6 times as much |
| Plan | 0.9 to 1.1 times | 3.0 to 3.6 times as much |
| Review | 1.6 to 1.8 times | 2.1 to 3.6 times as much |

Plain Claude Code ran at its default setting, and the work left is a blind judge's estimate.

Both sides ran with the computer's other plugins and hooks on, which adds to the cost of each; without them the first column can be higher.

A game with numbers to tune is tested by playing it without a page, and a server never stores a score or a total the page reports but works it out itself.

A plan that is applied as files, such as Helm values or Kubernetes manifests, comes with those files next to the document.

## When not to use it

- You need the change applied, deployed or scaled: it never writes to or operates infrastructure.
- You need application code reviewed: it reads infrastructure designs, not code diffs.
- You need an approval: in Claude Code the same session writes and checks its work, so the result is a self-review; only the Codex review runner, `scripts/codex_review.py`, with an independent auditor and a runtime receipt, can approve.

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

- [Guide](docs/guide.md): which way a request goes, how the team traces a design, what the bundled script checks, how to read every part of the answer, install on every OS
- [Verification](VERIFICATION.md): every measured run, including blind comparisons with Claude Code used without the skill and the runs that failed

## License

[MIT](LICENSE)
