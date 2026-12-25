# Infra Team

[한국어](README.ko.md) · [Guide](docs/guide.md) · [Verification](VERIFICATION.md) · [Changelog](CHANGELOG.md)

Say what you want in one sentence and get files you can use: a plugin for Claude Code and a skill for Codex.

It makes small apps, designs server setups, and corrects a design or a configuration file you already have.

There is no option or mode to learn, and it never touches your servers.

## Start

### Step 1: install

Type these two lines inside Claude Code, one after the other, and start a new session.

```text
/plugin marketplace add MSeokPark/infra-team
/plugin install infra-team@infra-team
```

### Step 2: send one sentence

Pick the line that fits, in any language, and send it as it is or with your own words in it.

| You want | Send | You get |
|---|---|---|
| an app or a page | `/infra-team Make a meeting room booking our team can share` | an app that opens with a double click |
| a server setup | `/infra-team We want to try an internal wiki. How should we set it up?` | the design in the answer: parts, cost, steps with their commands, backups |
| that setup as files | `/infra-team Turn the setup above into files` | a design document and the files that start it |
| something you have checked | `/infra-team Is this okay?` | the corrected file and what was wrong |
| a choice made | `/infra-team We are 40 people. Should we use Kubernetes?` | a recommendation with its reason |
| help with a trouble | `/infra-team Our server keeps crashing` | likely causes and how to tell which |
| an idea of what to ask | `/infra-team` | three sentences that fit the folder you are in |

An answer comes within a minute, and files in about 2 to 10 minutes.

### Step 3: open it

The answer begins with what was made and how to open it.

Everything lies in one folder, which you can move or send as a whole.

### Step 4: keep talking

Say "make the slots 30 minutes long", "80 people will use it" or "put it on a company server so we can keep using it", and it changes the same files or takes them to the next stage.

## Get a better fit

Three things in your sentence make the result fit you better.

| Say | For example | What changes |
|---|---|---|
| What it is for | "to try it first", "for production" | a trial gets the smallest setup that runs; production gets the redundancy it needs now |
| What you have | "we only have two servers", "we already run Kubernetes" | the setup uses those; without them it takes the simplest one |
| How big | "300 staff", "about 2 TB" | the sizes and the point at which to grow |

Whatever you leave out gets a default, which the end of the answer asks you to confirm.

## What you get

**An app** opens with nothing to install, and before the answer its test is run and its main use is tried in a browser at phone and computer size.

A tool for one person is a page that opens with a double click and keeps its data in that browser.

An app a team shares starts with a double click on `start.command` (Mac) or `start.bat` (Windows), and colleagues on the same network who have the invitation address can join at once.

It needs only Python 3.9 or later to run, and says where to get it when it is missing.

An app a team shares brings this without being asked:

| You need | In the app |
|---|---|
| your colleagues in it | show the QR code on the organiser's page or send the address |
| it on your phone too | scan the QR code under "Add another device", or ask the organiser to let you in |
| something back that was deleted | pick a day from the copies made daily and kept for 14 days |
| to hear of news | connect a chat room in Slack, Teams, Discord, Google Chat, Mattermost or JANDI |
| it from anywhere | copy the folder to a rented Linux server and run `sudo bash host.sh app <address>`, which opens it at an HTTPS address |

`host.sh` also sets up security updates, a firewall and the certificate, and goes back to the version before when a new one does not start.

This is the real answer to a request for a meeting room booking a team can share, abridged and translated from Korean.

```text
I made a meeting room booking your team can share. Tap a free slot in the day's timetable to book it; weekly
repeats, changes and cancelling work too. A booking that overlaps another is refused.

- Start: double-click start.command. The organiser's page opens, and closing that window stops the app.
- Try first: give your name, press Book, then set the rooms' names and sizes in the Manage tab.
- Invite colleagues: the window shows the address to send them. Only people with that address can join, and each
  handles their own bookings.
- Mind: a name is what each person typed, so nobody has checked it, and traffic is not encrypted.
- Checked: 4 tests passed. Opened in a real browser at phone and computer size and its main use tried, no errors.
- Are these defaults right? Rooms for 10, 6 and 4 / 09:00 to 19:00 / confirmed at once, with no approval
…
```

**A design** comes in the answer when you ask how to do something, in about a minute, with nothing written to your computer.

If you know that you want the files, ask for the design at once, which costs less than the answer and the files one after the other.

When you ask for a design or for files, such as "design it" or "turn the setup above into files", it is one folder, such as `homepage`, with the design document and the files its first stage applies, and the document holds:

- the scale it assumes and its monthly cost, what the first stage does not have yet, and what changes if an assumption is different
- a picture of the parts, and each part with its size, why it was chosen and when to switch
- who may do what, and where data and secrets live
- a build order, each step with its command and what shows it is done
- running it: updates and how to go back, backup and restore, alerts, losing the server, and the person in charge leaving
- what can go wrong with how to test it, and the next stages with the sign that it is time
- for an application with its own database, such as PostgreSQL or MariaDB, a table specification: each table's columns with types, NULL, key and default, its indexes, the rows it expects and how long they are kept

For your own Linux servers it also brings tested files.

- `host.sh` makes a new server safe and gives the programs on it an HTTPS address.
- `ops.sh` and three files watch servers, sites, containers and certificates, alert by mail, chat and phone, back up to two places and try the newest backup every week.

**A review** writes the corrected version next to your file and answers with the verdict, what was wrong and what it would have done to whom, in the order to fix it, what is right as it is, and what to do first.

## Keep going

- **Answer the questions**: say "80 people, and we use Google accounts", and the same files are changed in place.
- **Add to it**: in the app's folder, say "let us note who attends too", and it is added to that app.
- **Take it to real use**: say "put it on a company server so we can keep using it", and it adds which server you need, the steps to put it there, backups kept elsewhere, alerts and what to do in an emergency.
- **Get only the answer**: add "just the answer, no file".
- **Ask for a second opinion**: say "have the team check it", and architects for platform, network, security and reliability look at it together, for several times the tokens.

## Cost

It does more than a plain request, so it costs more and leaves less to do, here as measured for 6.0.0 on six short sentences it had never seen (`VERIFICATION.md`):

| Request | Tokens against plain Claude Code | Work left before real use, plain against this |
|---|---|---|
| An app | 0.8 to 1.3 times | 0.9 to 1.7 times as much |
| "How should we set it up?" | 1.4 times | 1.6 times as much |
| A design with its files | 3.5 times | 2.4 times as much |
| Review | 1.6 to 1.7 times | 2.1 to 2.5 times as much |

Plain Claude Code ran at its default setting, and the work left is a blind judge's estimate.

Both sides ran with the computer's other plugins and hooks on, which adds to the cost of each.

A design with its files costs the most against plain Claude Code, which answers the same request in the chat, without files: when you need no files, ask "how should we set it up?" instead.

For longer requests that name what the plan is for, 4.4.0 took 0.9 to 1.1 times the tokens and plain Claude Code left 3.0 to 3.6 times as much to do.

## Good to know

- It never overwrites a file that is there.
- It lists the folder and searches for the names it will use before it writes, so a hook that asks before a new or changed file has almost nothing to ask.
- The plugin's shared files are copied by the checking script and not written by Claude, so such a hook does not see them; their names stand in the command before it runs.
- A build runs its test and is tried in a Chrome, Chromium, Edge or Brave already on your computer, with no network, before the answer; `INFRA_TEAM_BROWSER=off` skips that.
- To choose a mode, a deeper review or the checks for an air-gapped or financial place yourself, see the [guide](docs/guide.md).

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
