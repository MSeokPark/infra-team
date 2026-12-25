# Changelog

All notable changes to infra-team are recorded here.

Verification evidence for each release is in [VERIFICATION.md](VERIFICATION.md).

## 6.0.0 (2026-12-26)

A major release: a question of how to set something up is answered at once, an app a team shares goes from a double click to an HTTPS address with one command, and nobody loses data to a wrong click.

What you will notice:

- "How should we set it up?" gets the whole design in the answer, in about a minute and with nothing written to your computer: parts, cost, steps with their commands, backups and what to do on a bad day.

  "Turn the setup above into files" then makes the files with the same parts and numbers, and "design it" makes them at once, as before.

- An app a team shares keeps a copy of its data every day for 14 days, and the organiser goes back to a day, or downloads a copy, in the page.
- People join with a QR code, and a second phone comes in with another one or when the organiser allows it.
- News from an app, such as a new order or what is due today, goes to a chat room in Slack, Teams, Discord, Google Chat, Mattermost or JANDI.
- An app can show a month, compare numbers as bars, take a list pasted from a spreadsheet, and hand out ready notices with a copy button.
- The answer says how to start the app on the computer you are using, how to share it and where its data is.
- A page others stand before, such as a waiting list at a door, opens on a guest screen of its own, and a staff number guards the way to the rest.

Your own server:

- `host.sh`, a tested file, sets up a new Ubuntu or Debian server: security updates, SSH with keys, a firewall that also covers the ports Docker opens, and HTTPS addresses that renew themselves.
- `sudo bash host.sh app <address>` runs an app of this plugin there, takes its data along, and goes back to the version before when a new one does not start.
- Before, each design wrote such a script anew, and Docker opened its ports around the firewall of one of them.

Results:

- A cancelled entry leaves the totals and the exported table, and a date survives when an entry goes back a stage.
- A review follows the way people take when something fails, such as a paper order, names the greatest harm first, and marks numbers it chose as defaults.
- An app reckons its days and closing times in the time zone of its users, whatever the server's is.
- A review starts no program or container to test its file, and names what cannot be taken back once it is live.
- What runs on a schedule can run again for a day in the past, and one that never started is noticed.

Fixed in the shared files of an app:

- The keyboard stays with the entry it was on when a list changes its order, and with a button after its work.
- An organiser whose browser forgot them comes back with a new link instead of being told that the name is taken.
- A date with an absurd year, a day outside the ones allowed and an amount with three decimals are refused.
- A printed page keeps its boxes to tick and the days of its calendar, and the check says when a sheet loses them.
- A page left open overnight goes on to the new day, and an entry saved in a second window is neither lost nor wipes what is being typed.
- The page says why a moved file opens empty, and how to bring the data along.

**If you use an app made with 4.3.0 or later**, stop it, copy the files of `skills/infra-team/base/` over the ones of the same name in its folder, and start it again; its data stays and gets the daily copies.

Its page shows the new cards once it is asked for, such as "add the backup card and the chat room to this app".

On six new requests, measured before the last fixes, blind judges preferred it in 11 of 12 verdicts; plain Claude Code left 1.9 times the work, and 1.2 times for each token, which misses the targets of 2 and 1.5 (`VERIFICATION.md`).

For those who work on this repository: `scripts/try_host.py` tries `host.sh` on four systems in Docker, and a design given in the chat is graded as the design.

## 5.1.0 (2026-12-25)

A minor release that closes two safety faults of the apps a team shares and mends what blind judges found in 5.0.0.

**If you use an app made with 4.3.0 to 5.0.0**, stop it, replace its `app_base.py`, `app-base.js`, `app-base.css` and `app-team.js` with the files in `skills/infra-team/base/`, and start it again; its data stays.

Safety:

- Whoever reaches the address of an app gets its name and no other setting before joining.

  Before, every setting went out, such as the bank account of a group purchase; entries and people were never sent.

- The answer and the document say that an app several people use opens to every device on the same network; two of two said "only on this computer".

  To keep an app to one computer, start it with `--host 127.0.0.1`.

Results:

- What you have decided, or want to do yourself, such as running your own mail, is what gets designed; a simpler way is named in two sentences.
- A design has a schedule that frees the space of old backups and checks them, a second copy that the sending machine cannot delete, and alarms at the size of the people who look after it.
- A corrected configuration names everything a new account needs, calls a version fixed only when its name cannot move, and stops before it changes anything when a value is not filled in.
- A design with a payment says what happens when a confirmation comes late, twice or never.
- An app reckons a closing time in the time zone of its users, and the organiser can delete a finished round with its names.

Fixed in the shared files:

- An endless number is refused with a message; it ended in a server error.
- A long label wraps; it made a page wider than the phone.
- The message for a full storage no longer speaks of pictures only.

## 5.0.0 (2026-12-25)

A major release for people who are new to all of this: one plain sentence is enough, with no mode, option or term to know, and everything it makes lies in one folder.

What you will notice:

- `/infra-team` with nothing after it looks at the folder and gives three sentences ready to send.
- A question such as "we are 40 people, should we use Kubernetes?" gets a recommendation with its reason, and a trouble such as "our server keeps crashing" gets the likeliest cause with commands that only read, each within seconds and without a file.
- "Is this okay?" with no file named finds the design or the configuration in the folder, says which one it took and corrects it.
- It also starts from the sentence alone, without its command.
- An app a team shares starts with a double click on `start.command` (Mac) or `start.bat` (Windows): it finds Python, or says where to get it, takes a free port and opens the organiser's page in the browser.

  Each such start opens a new organiser's link, so a lost one, or a window closed before a name was given, no longer needs a terminal.

- A design is of the simplest thing that does the whole job, also when the question names a heavier one: a homepage of plain files gets a hosting service, with a server as the alternative and the sentence that asks for it.
- Answers use plain words, name the folder instead of every path, and leave terminal options to the document.

What changed for those who used it before:

- Everything one request makes goes to one folder: the one you name or that holds the product, otherwise a new `<topic>` folder; before, a design went beside its folder of files.
- The words `build`, `plan`, `review`, `validate`, `audit`, `compare`, `migration` and `incident` and the options `--depth`, `--with` and `--profile` work as before; the README leaves them to the guide.
- `--audit`, which 1.x used for `--depth deep`, is gone.

Better results:

- Builds: an action for several entries at once where they come in batches, issued documents that keep the names and rates they went out with, dates that belong together changing together, and a print view one tap away on a phone.
- Designs: a last pass as the person who builds it, checking that every value to fill in has a source, every step has what it needs and every loss has a way back; a table of cases for a fact only you know, such as the memory of a GPU; a copy of the data on the second machine where there is one; mail records kept when a domain moves; what to raise before a known peak.
- Reviews: data nobody can type in again is kept up to the minute; other companies get a file or an API instead of a database port; what the design has on purpose is asked about, never dropped; rules that close something leave open what the file itself needs; additions come with a monthly cost.

Fixed in the shared files of an app:

- A month typed where the browser has no picker for it, as in Safari and Firefox, is put in order or refused with an example.

  Before, `2026-9` was saved, and after a reload the page took its own data for damaged and set it aside.

- The keyboard stays in a list when its last entry is removed.

Fewer interruptions on a computer that asks before a new file: a build into a new folder searches for its names right before it writes, and a design searches for the whole name of each file.

An app made with 4.3.0 or later gets these when you stop it and replace its `app_base.py`, `app-team.js`, `app-base.js` and `app-base.css` with the files in `skills/infra-team/base/`; put `start.command` and `start.bat` beside them for the double click.

## 4.5.0 (2026-12-25)

A minor release: a lost database ends with the product running again, and prices keep their digits.

- `ops.sh restore-db` brings a backup back in the database's own place when that one is empty or gone, as after the loss of a server, so nothing has to be renamed before the product starts.

  A database that holds tables is still never touched: the copy goes beside it, and when the command cannot look into the database it stops and changes nothing.

- A design writes the steps for a database or a server that is gone up to the product running on the restored one: what starts first, the restore, the setting or DNS name that points there, and what shows that it works.
- A page shows a unit price and a quantity with the decimals they were typed with, on the screen and in print, so that each line of an invoice multiplies out; `money(n, 'EUR', 6)` and `num(n, 6)` of the base do that.

To get this for an `ops.sh` you already use, put the new file in its place; nothing has to be set up again.

## 4.4.1 (2026-12-25)

A patch release with a security fix for apps built on the shared base of 4.3.0 and 4.4.0.

- Once in, only the organiser changes a person's name.

  Before, a member could take the name of a colleague who had not joined yet, and an app that ties entries to names, such as one for parcels, then showed them what belonged to that colleague.

  An app you already use gets the fix when you stop it, replace its `app_base.py` and `app-team.js` with the files in `skills/infra-team/base/` of this version and start it again; its data stays as it is.

  A name somebody already took stays too, so look through the list of people once; the organiser can change a name there.

- Saving a form waits for a picture or file that is still being read, and stops with a message when it cannot be read.

  Before, pressing save right after choosing a large picture could store the entry without it and say nothing, and the picture could land in the next entry.

  A page or app you already use gets this with the new `app-base.js`.

- The browser check names a page function that takes the place of one of the browser's own, such as a `print()` that then calls itself, and presses the button that uses it.

  Before, the check put a function of its own in that place, so an invoice page whose print button never worked passed it.

- `--first` lets the check carry out the organiser's steps before a colleague's, so that a build no longer looks for a way around to see the organiser's screens.
- `--restore` is refused while the app's server runs, also when nobody is using it at that moment.
- `ops.sh` stops at a value left to fill in under `targets/`, as it already did for `ops.env`.
- A filter that has its own "all" no longer starts with a dash, and the closing line of a design with a script beside its Terraform or compose files no longer speaks of a missing test and browser.
- Held-out set 9 measured 4.4.0 with the computer's hooks and plugins on: 11 of 12 blind verdicts, 3.27 times less work left and 2.31 times for each token; one invoice page lost over the print button above, and both parcel apps showed three failed commands where one is allowed.

## 4.4.0 (2026-12-25)

A minor release: a design for your own Linux servers stands on tested files for its operations.

- `ops.sh` with its compose file, alerts and dashboard watches servers, sites, containers and certificates, alerts by mail, chat and phone in Korean or English, and says in every alert what to look at first.
- It backs up files and PostgreSQL, MariaDB and MySQL databases to two places, brings them back beside the live data and never over it, and tries the newest backup every week.
- The design writes one settings file and only what is its own; the check copies the rest, names every file on the command line and never replaces one that is there.
- A plan takes supported versions from a table in the plugin instead of a web search, so it no longer pins versions whose support has ended.
- `scripts/try_ops.py` installs the operations files for real in Docker before a release that changes them, and `scripts/update_versions.py` renews the table.

In trials on two requests seen before, one run each, the monitoring plan cost 130k instead of 245k tokens and took 75 seconds instead of 190, while the sensor plan cost the same as before.

They left 3.0 and 3.8 times less work than plain Claude Code, which is 2.4 and 1.4 for each token, against 1.5 and 1.7 with 4.2.0.

The judges' findings on the operations files were corrected after those runs, and none of this has been measured on new requests.

## 4.3.0 (2026-12-25)

A minor release: builds stand on tested files of the plugin instead of writing the same parts again each time.

- `app-base.js` and `app-base.css` hold what every page needs: checked forms, drafts, dialogs, messages, undo and redo, search with filters, pictures, printing, light and dark, and a backup that asks to be made.
- `app-team.js` and `app_base.py` hold what an app for several people needs: names, roles, passwords, a second device, limits, history, files, backup and restore, with only the Python standard library.
- The check copies them beside the product with `--copy`, which names every file on the command line, and never replaces a file that is there.
- A new person joins only through the invitation address, which the organiser can replace.
- Pictures of a page without a server go to the browser's larger store, so hundreds fit instead of some thirty.
- The check names the line where a product's server failed, and comes in as an invited colleague.
- A review's answer says in a few words how each problem is fixed, and nothing opens again before its first group is done.

In trials on two requests seen before, one run each, the help desk cost 0.8 times and the inventory page 1.2 times as much as plain Claude Code, and left 1.5 and 2.0 times less work.

That is 1.8 and 1.7 for each token, against 1.1 and 0.9 with 4.2.0; reviews stay at 1.1 to 1.2, below the target of 1.5.

None of this has been measured on new requests, and the changes made after those trials were tried in one more run without a verdict.

## 4.2.0 (2026-12-24)

A minor release: one way of working, a review that comes with the corrected file, and a browser check that uses a product more than once.

- A review writes the corrected file next to the original, as `<design>-revised` with the original's extension, and a short answer with the cause and effect of each problem; add "just the answer, no file" for the answer alone.
- That reverses 4.1.0, because plain Claude Code finds most severe problems too, and what saves work is having them fixed.
- The skill runs at low effort for every request, and plans are held to ten lines of notes, 1,300 words and eight files.
- The rules for a server stand in a file of their own that a page without one no longer reads.
- The browser check sends every form as it stands and then twice filled in, and counts code mistakes that a page only writes to its console.
- The product check no longer names an element as missing that a helper or a linked script makes, nor takes an attribute such as `data-error-for` for a lookup.
- Costs and results are now compared with one thing, plain Claude Code at its default setting.

The eighth held-out set, six new requests run twice, preferred the plugin in 11 of 12 verdicts and left 2.25 times less work by the median, above the target of 2.

For each token the result was 1.16 times that of plain Claude Code by the median, below the target of 1.5.

What its judges found missing became rules, which have not been measured on new requests:

- A review's answer reads without the original beside it, asks who else gives out the same stock or seat, and serves people who already hold a ticket during a change.
- A plan says what wakes someone at night and prepares that receiver, and handles data that arrives late or twice.
- A page never shows as saved what storage refused, and a shared app announces new entries, searches all of them and takes pictures where people report problems.

## 4.1.0 (2026-12-24)

A minor release: a review is its answer, and the corrected design is written only when it is asked for.

In 4.0.0 the corrected design took 114k of a review's 187k weighted tokens, which made a review about four times the cost of a plain request at medium effort.

- A review takes two messages and writes no file; the reviews measured cost 60k to 76k, 1.6 to 1.9 times a plain request at medium effort, and the two judged blind on new designs won all four verdicts.
- Each fix to make before real use stands in the answer as the few lines to use, the file they go in and one check that shows it worked; a fix that is work to do gets the values a developer needs.
- The fixes stand in an order that a running system survives, and no step uses what a later one makes.
- The review also holds the design against itself, such as three copies of a service on one fixed port, a daily job in the time zone of its server, or two people whom its sign-in cannot tell apart.
- Ask for the corrected design in the request or after the review, such as "고친 설계도 써줘", and it is written next to the original as before; an `audit` still writes its threat model, and the team path still writes the corrected design.

The seventh held-out set, six new requests judged twice, preferred the plugin in all 12 verdicts, and what its judges found missing became rules:

- A review puts what keeps a system from starting first, gives each block of lines for one file, and looks for everyday cases the design forgets, such as a cancelled order.
- A plan runs code that others write, such as a CI job, without a privileged mode and away from the internal network, and its backups leave the site from the first stage.
- A build never empties one field when another changes, says where else a shared item changes, and comes with complete dates, such as substitute holidays, or marks which to check.
- The three requests made again with these rules cost 11 to 23% more than before.

## 4.0.0 (2026-12-24)

A major release: a review, a plan and a build each take one pass of their own, and the team of architects joins only when it is asked for.

It answers the fourth held-out set, where 3.3.2 won 3 of 8 verdicts and cost about three times plain Claude Code on plans and reviews, mostly for thinking and for an internal record the user never saw.

### One pass by default

- A review takes three messages: it reads the design as an outsider, as the operator, as the people whose data it is and as whoever relies on its results, writes a corrected design with how to apply and check each fix, and answers with the verdict, how it would really happen, the findings grouped by when to fix them and what the design leaves out.
- The steps of a corrected design are in an order that a running system survives, with what a step could destroy saved before it.
- A plan takes four to six messages: it settles what the thing asked for is there to do and designs that job completely, then writes the document with its cost per part and the files the first stage applies.
- A migration starts with a restored backup and a DNS export, and visitors see a maintenance page while the old data is read-only.
- A plan that is given a number of machines places everything on them, and another machine is an option rather than an assumption.
- A plan's build order ends with the first real use, such as the first application's account, settings and a test with its expected result, and its alerts come as a file its monitoring loads.
- A plan's files handle every case its assumptions allow, and the events the request is about, such as a break-in or deleted data, get steps with commands rather than a table row.
- A question of how to set up software people install, such as a wiki, gets an existing, maintained product with a compose file to try it and a tried restore, never one written from scratch.
- No agent starts, no review file is written and no review check runs on these paths.
- `--depth standard` and `deep`, `--with <lens>`, or a request for a team or an independent check, run the team as before; the default depth is `quick` for every mode.

### Medium effort

- The skill sets its own effort to medium for the turn, since its rules hold what a longer deliberation would work out; in a session set to extra-high effort the same rules cost about half as much.
- The `CLAUDE_CODE_EFFORT_LEVEL` environment variable still overrides it.

### Builds are opened in a browser

- The check at the end of a build opens the page in a browser already on the computer, headless, with a temporary profile and no network, carries out the product's main use at phone size, and reports script errors, a page wider than the phone, hidden parts that show, controls without a name, hard-to-read text and requests to other sites.
- It then presses every control once, those that delete last, as the organiser when the server prints a link with a key, and names each that fails or shows a programmer's message, after a judge found a broken export button that the main use never touched.
- It saves one picture of the phone and computer views, which the session looks at once.
- One improvement pass follows: it fixes what looks wrong and adds up to three things the person who asked would miss first, such as an undo or a total.
- A product with a server is started on a free port with its data in a temporary folder, so its command takes `--host`, `--port` and `--data`.
- `INFRA_TEAM_BROWSER` names the browser or, set to `off`, skips the step.

### What judges missed in builds

- A shared app opens to the office network from its first start, has an organiser with a key who manages what belongs to everyone, opens with what the request already tells, such as the coming weekends, and refuses what cannot be true, such as one person in two places at once.
- A limit, such as seats or stock, is counted and taken in one write transaction, and the test sends twenty requests at once for the last place, after an app took 14 registrations for 10 places.
- The server answers all of those requests, and what is not finished, such as a car left overnight, stays on today's list and counts against the limit.
- What the request names, such as a reminder, is offered on the first screen and not only in the settings, and what the user types is saved as it changes.
- The device does what the user would otherwise do by hand, such as measuring a walk, with the typed way kept for when it refuses.
- Where some people decide for others, such as an approval, the organiser confirms each new name, those who decide sign in with a password, a larger amount takes a second decision, nobody decides on their own request, and a decision is never deleted.
- A product takes the form people know it by, such as a room plan for a seating chart, and undo covers every change.
- A server build's document opens with how to use, back up and restore it.

## 3.3.2 (2026-12-20)

A patch release for what a third held-out set found in 3.3.1, where judges split 6 to 6 with plain Claude Code.

### Writing one file at a time

- A build writes one new file per message, the design document first and the page last, after both shared-server builds of the set spent one message of about 113k thinking tokens on every file at once and ran into the 128k output cap, at 2.1 to 2.4 times a plain build and 13 minutes with nothing on the screen.
- The full flow writes its document in a message of its own after the listing, then the product's or the stage's files with the review file and the check, and the listing settles only the file names, after a plan thought for 87k tokens before it listed a folder.
- The progress sentence says the files come one at a time and each takes a minute or two.

### What judges missed

- People at an organization of more than a few dozen sign in through the directory it already has, such as Microsoft Entra ID or Google Workspace, with its multi-factor sign-in, get access by their group and lose it when the directory disables them, after a VPN for 200 employees gave everyone the same access with codes set up by hand.
- A shared server prints the address colleagues open with this computer's own network address, which it finds itself, and a link the page offers to share is built from that address, never from 127.0.0.1, after a server printed the placeholder from the rules.
- A server build's answer puts the address as plain text, not in a command block, and says where the data is kept and that it stays after a restart.
- A product used to study or practise content, such as a word list or a quiz, starts with enough for its first week, such as 50 words or 20 questions, and adds many at once from pasted lines, after six starter words lost a newcomer's vote.

### Reviews

- A revised design stays in the design file's own language, its change table and change marks included, after an English design came back with Korean lines in it.
- A review's answer orders the work by when, by the numbers in the block: what to fix today because anyone who reaches it can do it now, what before it goes live, and what can follow.
- The closing lines read in plain words: the review is automated and a person who will run the system still signs it off, and the next step says to send the review command to have the document checked again.
- The sentence that grows a build says the need in the user's words, such as running it on a company server, instead of naming stage 2.

## 3.3.1 (2026-12-20)

A patch release for what a second held-out set found in 3.3.0, where judges preferred the plugin in 7 of 12 verdicts.

### Less thinking before the files

- The full flow now thinks only long enough to settle each finding and what the document changes, and never drafts the review file, the document or a product file in thinking, after a review spent 31k to 34k output tokens thinking before it wrote anything and cost five to seven times a plain review.
- The first message of a review counts the design file's lines along with the first listing, so the depth is set without a message of its own.

### Ranking and plans

- A flaw in code the internet reaches is an ordinary event, so a setting that gives such a service more than it needs, such as a privileged container, an admin binding on a shared cluster or a secret it can read but does not use, ranks as a path to a breach instead of a medium risk behind an assumption.
- A stage that puts an agent or a setting on many hosts writes a file that sets each host up the same way, such as an Ansible playbook, and alerts by the name of a host that goes quiet.

### Answer language

- Every sentence of the answer is in the language of the request, after one Korean request got an answer that opened in English.

## 3.3.0 (2026-12-18)

A minor release that answers a blind benchmark which 3.2.5 failed: judges who ran both results preferred plain Claude Code in 10 of 12 verdicts.

### Built tools a user can run without code

- A tool its user fills in, such as a ledger, a tracker or a booking app, sets its values on its own settings screen instead of a block of code, starts with no sample records and offers a button that loads an example.
- Records that live only in the browser are exported to a backup file and imported back after a check, a list is exported as CSV, and the answer says that clearing the browser's data erases them.
- The line limits from 3.2.5 are gone: the core use is built complete, with adding, editing, deleting, a settings screen, a search when a list grows and the export, and still no feature from beyond that use.
- A product the request says is shared keeps 127.0.0.1 as its default, takes host and port settings, and its answer gives the command that opens it to the office network, the address colleagues open and what that opens; each person changes or cancels only what they made.
- A build's answer names no test runner or settings block; the check line reads `확인: 테스트 4개 통과, 파일 2개 모두 완성, 문법 오류 없음.` and the test file's first comment gives its command.
- A build ends with one sentence that grows it for its real use, without a second one about another way to run it.

### Plans that build what was asked

- What the request asks the design to do is in the stage it builds: a backup design restores to a point in time where the database supports it, a redundant pair fails over, fails back and recovers from a split brain, and a monitoring design alerts.
- A plan's document holds a runbook for each operation the request is about, as numbered steps each with its command and what shows it worked.

### Reviews in plain words, at the right level

- A review of one design file under 150 lines runs at `quick`, the principal alone, after a review cost five times a plain review.
- A review's answer has no `REJECT` or `CONDITIONAL`, no review labels such as `설계에 없음`, no list of checks to verify when building and no footer of architect and check counts; it closes with `판단: …` or `Verdict: …` in plain words.
- A line the team left open no longer leaks as `…: asked`.
- What another line of the same design states is part of a path, so a port open to the internet with its password committed to the repository is one path to a breach, and a setting the design states, such as plain HTTP on port 80, is a finding on that line, never a gap.
- A remaining risk ends with `대책: …` or `Fix: …` instead of `⇒`.

### Benchmark

- `evals/benchmark/` holds six requests the rules were never tuned on and the pass criteria fixed before the first run.

## 3.2.5 (2026-12-14)

A patch release that cuts what a build costs, steadies a build into a new folder, puts plain words in a plan's answer and makes a monitoring design watch itself.

### Less output per build

- The writing message spent 20k to 30k output tokens on thinking before about 9k tokens of files; the short path now fixes the parts first and never drafts a file's code in thinking, since code drafted first is paid for twice.
- Files are capped for a product as simple as a guestbook at 200 lines of server, 200 of page with its style, 60 of test and 50 of document, and the next stage in a server build's document is about twelve lines.
- A guestbook build went from 285k to 218k and 257k price-weighted tokens and from 281 to 193 and 218 seconds; a build into a new folder from 366k to 432k down to 281k to 331k.

### A plan's answer in plain words

- The verdict line reads `판단: 위 기본값과 남은 위험을 받아들이면 이 단계를 만들어도 됩니다.` or `Verdict: build this stage if …`, without the English decision word.
- A remaining risk reads `#1 위험도 중간: …` instead of `#1 중간 · 설계에 없음: …`.
- The review modes keep their decision words.

### A monitoring design watches itself

- A design that is itself monitoring or alerting has, from stage 1, an outside check that alerts when it stops, such as an always-firing alert sent to a heartbeat service, and collects logs with their retention unless the request leaves logs out.

### The full flow's first listing and search

- The full flow lists the working directory, or the folder above a folder the request names inside it, after one run listed the folder above the working directory, which Claude Code refuses.
- Its search before writing names every file by its whole name, settings files included, after a `namespace.yaml` the search had left out was questioned and written twice.

### Known limits

- A guestbook build still costs about 2.3 to 2.7 times plain Claude's 94k and takes about three times as long.
- A build or plan with a test or a check still shows one question when the first command of a session runs on a host that asks.
- The smaller files were checked by the scenarios' own rules, not by blind judges.

## 3.2.4 (2026-12-14)

A patch release from a blind comparison of 3.2.3 with plain Claude with no host hook at all, and from three new test scenarios for cases the earlier ones missed.

Six judges who did not know which tool made which result compared a guestbook, an English poll app and a Kubernetes monitoring plan, and all six preferred 3.2.3, five of them by a medium or large margin.

### The search names each file by its whole name

- The product's files have fixed names from one topic word: `<topic>.html`, `<topic>_server.py` or `.mjs`, `test_<topic>.py` or `<topic>.test.mjs`, `<topic>-rules.js` and `<topic>-design.md`.
- The first message searches the folder above for those whole names, and the files are written under exactly those names.
- Two runs that searched for guessed names such as `server` and then wrote `vote-app-server.mjs` or `vote-server.py` had two files questioned and written twice; after the change both runs searched for the names they wrote.

### Next-step sentences follow the request's language

- The sentences the user can send for the next step, in the answer and in the design document, are written in the language of the request.
- An English run had put the Korean stage-2 sentence into its design document.

### Evaluation

- The eval runner counts every call that failed in the main session as an error block the user sees, and prints the count with each run's usage.
- A scenario can cap those blocks with `max_shown_errors`.
- New scenarios: `user-new-folder-vote`, a build into a folder that does not exist yet, and `user-english-poll`, a request in English whose answer must hold no Korean.
- `user-guestbook-app` now caps the error blocks at two.

### Known limits

- Plain Claude is two to four times faster and cheaper on these requests: 63 to 100 seconds and 90k to 134k weighted tokens, against 277 to 308 seconds and 273k to 298k.
- In the Kubernetes plan, plain Claude covered logs and an external check that monitoring is alive, which the plugin's first stage leaves out.
- A build with a test file still shows one question when the check is the first command of a session on a host that asks.
- One of two runs into a new folder still wrote the page a message late and edited the server it had just written, which drew one question and a refused edit.

## 3.2.3 (2026-12-14)

A patch release from the first runs in the desktop app, where the same request for a team poll app was sent in Korean and in English into a folder that did not exist yet.

Both answered in the language of the request, but each showed six or seven error blocks and wrote three files twice, because the listing and the name search of a folder that is not there fail, and a host that asks before a new file counts only a search that did not fail.

### A new folder is searched from the folder above

- The first message lists the folder above the one the files go to, which works whether that folder exists yet or not, and searches it once for the name of every file the build will write.
- The second message lists and searches the folder itself only when it is there; for a new folder it lists the folder above again, so the writes come two messages after the search.
- The full flow lists the folder above at the start and, for a folder that is not there yet, searches the folder above before it writes.
- When the files go into the working directory itself, or the folder above is the home folder or above it, the folder itself is listed and searched, since a listing outside the working directory is refused and a search must not walk a whole home folder.

### The check's test runner is named

- The short path says that the check runs a Python test with `python3 -m unittest` and a JavaScript one with `node --test`, after an English run spent a command reading the script to find out.

### Known limits

- A build with a test file still shows one question when the check is the first command of a session.
- A file renamed after the first message, for example because the search found the name in use, can still be questioned once.

## 3.2.2 (2026-12-13)

A patch release from a blind comparison of 3.2.1 with plain Claude on a guestbook, a Kubernetes monitoring plan and the tower defense session of three requests, where judges who did not know which tool made which result preferred 3.2.1 five times in eight and never by a large margin.

The four weaknesses they named most are fixed here.

### A build with a test file runs it

- The short path writes the last file and then runs `policy.py built --test <test file>` once, so the answer says how many tests ran and whether they passed, instead of saying they were written and not run.
- A host that questions the first command of a session asks about that command once; the facts go in one sentence that reads as a progress note, and the command runs again.
- A build without a test file runs no command unless the request asks to test, verify or run it.

### A game is tested by playing it

- A game whose play rests on numbers to tune, such as waves, enemy health and costs, keeps its rules and one step of play in the page's logic block, driven by a seed.
- Its test plays whole games with no page: a fixed simple strategy wins and doing nothing loses, and the numbers are set so that this holds.

### A server works out the totals itself

- A server never stores a score or a price the page reports: a game's score comes from replaying, with a step limit, the seed the server handed out and the inputs the page sends, and an order's total from the server's own price table.
- A game that gains a server moves its rules into `<name>-rules.js`, one file the page loads with a script tag and the Node.js server loads as a module, so that nothing is copied.
- The server's test sends a forged total and expects it refused.

### A plan applied as files comes with them

- A plan whose stage is applied as files, such as Helm values, Kubernetes manifests, a compose file or Terraform, writes the fewest such files that stage needs, complete and with versions pinned, in a folder named after the topic, and the build order applies them by name.
- The document and those files name only alerts, rules, metrics and settings that the pinned chart or tool has by default or that a written file defines, fitted to the platform the plan assumes.
- The check lists those files with `--built`, so they are checked to be whole and to parse.

### Real operation tries out on Linux too

- The example settings of a build for real operation keep the try-out's data in a named volume, so that it starts on Linux, where a folder of the user's may not be writable by the container's user, as it does in Docker Desktop.

### Plainer words

- The review's lines name a part by what it does, such as a backup store off the server, and leave chain names, addresses and kernel settings to the document.
- The progress sentence rule now opens the skill and covers a later run in the same conversation, after a third request in one session opened with an English line that named the flow file.

### Known limits

- Every build with a test file now shows one question when the check is the first command of the session, which 3.2.1 avoided by running nothing.
- A file whose content looks like a credential setting, such as an example alert-routing file, can still draw a question from a host that asks before such files.
- The Kubernetes plan's first stage has no path that alerts when monitoring itself stops and collects no logs, which a senior judge held against it.
- The plain-Claude results the judges compared with are one run of each request, made earlier the same day.

## 3.2.1 (2026-12-13)

A patch release from a user's 3.2.0 session of three requests in a row, a tower defense game, an online leaderboard for it and its move to real operation: each request showed refused calls or a failed command, and the first two showed nothing between the request and the answer for about four minutes.

### The user sees what is happening

- Every message before the answer starts with one short plain sentence in the user's language that says what is being done, and the one before a long step says how long it takes and that the screen stays still meanwhile.
- Such a sentence names no file, script, step or path of the skill, and nothing else is written before the answer; the full flow's sentences were in English and named `flow.md` in the user's session.
- In the full flow, a reply that leaves an architect still running gets one sentence that says who has replied and who is still tracing.
- These sentences came to 87 to 323 characters a request in the runs below, under 0.3% of a request's price-weighted cost.

### No refused file on a host that asks before new or changed files

- The short path no longer creates files with one line first: it lists the folder in its first message, searches it for the names it will use in the second, writes every new file in the third and edits the files already there in a fourth.
- Such a host counts a listing or a search only from two messages back, which is why the search has a message of its own and edits come one message after the new files; a host with no such check sees one more short message than before.
- The search is one plain command with nothing chained after it, and it names the files already there that will change, which are then changed by edits in place and never written whole again.
- The full flow does the same after the architects reply: it lists the folder and the scratch folder and searches in one message, writes an empty review file alone in the next, then writes the document, the product's files and the review and runs the check.
- An example settings file is named `env.example` or `<topic>.env.example`, never a name that starts with `.env`, which such a host can take for a secrets file.
- On the user's three requests in one session, 3.2.1 showed no refused file in two sessions, against one, two and two refused calls and a failed command for 3.2.0 and seven, four and five for plain Claude.

### The short path runs no command of its own

- A build on the short path no longer runs `policy.py version` or `policy.py built`, since a host may question the first command of a session and show that as an error; it writes the test file and the answer gives the one command that runs it, with the words that the tests are written and not yet run.
- `policy.py built` is still run when the request asks to test, verify or run the build.
- The full flow keeps its check, so a session whose first command it is sees that one question once; it is asked about the version command while the architects work, and that command is never repeated.

### The check accepts a test file that was already there

- `selfcheck --built … --test <file>` and `built --test <file>` now run a test file that is in the folder of the built files, whether or not this build wrote it; in the user's session a stage-2 build named the test from the earlier build and the script stopped with exit code 4.
- A build that grows a product already in the folder is checked against its document as the build leaves it, never against a copy of how it was; a draft of this release judged the old document and answered REJECT with twelve risks it had already fixed.

### Evaluation

- `user-stage2-guestbook` is at revision 3: the page's title is no longer required among the built files, because a run that leaves the page untouched when real operation needs no change to it has kept it.

### Known limits

- A short-path build is no longer checked or tested before the answer: in 3.2.0 the check passed the first time in all eight builds, and the tests of two of this release's builds passed when run by hand, 8 and 4, but a first run that fails is now seen by the user first.
- The full flow still shows one refused command in a session where its version command is the first command, which no order of calls removes.
- The move of the tower defense leaderboard to real operation took 822 s at 792k price-weighted, against 433 s and 514k in the user's 3.2.0 session and 202 s and 446k for plain Claude; on the guestbook seed the same step took 394 s and 260 s at 540k and 409k, against 582 s and 647k for 3.2.0, so the cost follows how much of the product the review changes.
- The order of calls was worked out from how one host counts searches and from the record of the user's session; the desktop app itself, other hosts that ask before files, Codex and Windows were not run.
- Every figure is from one or two runs, and nothing was read blind in this round.

## 3.2.0 (2026-12-12)

A minor release from a cold comparison with plain Claude on three requests a user sent: a first build with a small server was something to deploy before it was something to try, an added feature grew a server the request did not ask for, and nothing checked or ran the files a build wrote.

### A first build with a small server is something to try

- A first build of a product with a small server of its own, such as a guestbook, a board or sign-ups, now takes the short path: one server file on the standard library of Python or Node.js with nothing to install, the page and the API at one address, one SQLite file, one test file and a backup command, listening on 127.0.0.1.
- Its safety is built in, since a newcomer will not ask for it: caps on every field and the body, parameterised queries, typed text shown as text, a limit on writes and failed logins per address, salted scrypt hashes and an HttpOnly, SameSite cookie where there is a login, a refused write from another site's page, only the intended files served, `/healthz`, 400 for a body it cannot parse and a timeout for a request that stalls.
- Its document gives the table specification, the API, the safety built in, how to start, test, back up and restore it, and the next stage in about thirty lines.
- Its answer is at most fourteen lines and ends with the sentence that takes it to real operation, `… <folder>를 2단계(실제 운영)로 올려줘`, which the team traces and checks and which adds HTTPS, the deployment files, backups kept elsewhere and monitoring.
- A request for real operation or the next stage, one that names users, load or uptime, one with a design or requirements file, a thorough or security check and every plan of a product with a server keep the full flow.
- On a one-line guestbook request this took 203 s to 228 s at 231k to 248k price-weighted in three runs, with two refused one-line files in each, against 300 s to 360 s, 258k to 350k and four or five refused calls for 3.1.6.

### A feature the page can do alone stays in the page

- When a request can be met with or without a server, such as progress saved per user, it is built in the page, with names and no passwords, unless it names other devices, a login, accounts or a server or the data must reach someone else; the answer's second line says so and gives the sentence that asks for the server version.
- On a user's request to add per-user progress to a learning page this took 176 s at 244k in each of two runs, against 581 s and 621k for 3.1.6 and 154 s and 334k for plain Claude.
- Two drafts of this release built accounts and a server for that request in 338 s and 460 s, and both blind judges who read as a newcomer preferred plain Claude's page-only result; that is why the default changed.
- When the folder already holds the product's document, the change is added to it as a section and the lines it makes untrue are corrected, instead of a second document.

### A build checks itself and runs its own tests

- A new command, `policy.py built [--test <test file>] <files>`, ends the message that writes a short-path build: it checks that every file is complete and parses, that the page's script finds each element it looks up by a fixed id, and runs the build's own test file once with `python3 -m unittest` or `node --test`, in a process group that is stopped after 120 seconds.
- A failure prints the file and line or the failing test's output in place of the answer's line, the build fixes only that and runs the command once more, and the answer carries the line the command gives, such as "its 5 tests were run and all passed".
- The test of a build with a server starts the real server on a free port of 127.0.0.1 and stops it, so the page, the health address, the main path, a refused input and data after a restart are exercised before the answer.
- A page that keeps the user's progress or works out a result the user relies on, such as a quiz score, holds those rules in one `<script id="logic">` block and comes with a `node:test` file that tests them; a game's play does not.
- `selfcheck --built <files> --test <test file>` runs a full-flow build's test the same way.
- The build's first message runs `policy.py version`, so that a host that questions the first command of a session questions that one and not the check.
- In eight short-path builds with the check, it passed the first time in each, and the six that had a test file had three to five tests run.

### The script checks the files a build wrote

- `selfcheck --built <files>` checks that each built file exists and holds more than its first line, and parses Python, JSON, YAML indentation, shell and, when Node.js is installed, JavaScript and a page's inline scripts; it runs nothing.
- A file that fails is printed with its line in place of the answer, to be fixed before the answer is given.
- A full-flow build's answer says how many files were checked and, without a test file, that nothing was run, and its block is shorter: four summary lines and three each of designed-out risks, questions and next steps, with a count of the rest.

### Fewer refused calls on a host that asks before new files

- With a server, more than two new files or an existing file to change, the short path creates every new file with its first line and makes the first small edit to each existing file in one message, then writes everything in full in the next; a refused line or small edit is never sent again.
- On the three requests compared, the user saw zero to two refused calls with 3.2.0, all on one-line files or a first small edit, against seven to thirteen refused calls and commands with plain Claude under the same conditions.

### Defects that blind judges found in drafts of this release

- Sample marks come from a flag in the settings block, so they go when the values are real; two drafts showed a hard-coded sample banner to every visitor.
- A server counts only the writes it accepts against its limit, and a document names only functions, files and settings that the files contain.
- What one person did before a login stays out of another person's account, and a logout or a lost session leaves none of an account's data in the browser.
- A skip link or other in-page anchor that a hash router takes for a route is listed with the usual defects.
- An answer claims nothing the default does not do, such as use from another device while the server listens on this computer only.
- A server has a command that removes an item by its id, which the page shows beside each item, and refuses a value the product cannot produce, such as a score above the number of questions.
- A pass mark is a share, not a count, stored state is checked on read and carried over when its format changes, a first build has no migration code, a change leaves alone the rules the request did not ask about, and a sample mark never tells a visitor how to edit the code.

### Evaluation

- `user-guestbook-app` and `user-grow-entries` are at revision 4: they expect one server file with a test, SQLite and `127.0.0.1`, a document with backups and HTTPS, the sentence that takes the product to real operation, and no decision line.
- A new scenario, `user-stage2-guestbook`, takes a small guestbook already in the folder to real operation and expects the checked plan, a compose file with a restart policy and a healthcheck, and the line that says how many built files were checked; it is at revision 2, which also accepts the line a build gives once its tests were run.

### Known limits

- A first build with a server takes about twice as long as plain Claude on the same request, 257 s and 258 s against 132 s, at 273k and 278k against 204k, because it also writes and runs the test, the document and the safety code.
- Read blind on the final rules, with plain Claude allowed to run its own tests too, 3.2.0 was preferred six times of six: by a medium margin twice on the guestbook and twice on the added feature, and on the learning app by a small margin from the newcomer and a large one from the senior reader, who found that plain Claude's lesson text did not render.
- Before the build checked itself the margins were medium, small to medium and small; the guestbook's did not grow.
- A build's tests cover its rules and its server; the page itself is not opened in a browser, and the answer says so.
- A build in a named framework was written once, a React project, and was neither installed nor run.
- The desktop app itself, Codex and Windows were not run.

## 3.1.6 (2026-12-12)

A patch release from a user's 3.1.5 run of a learning app and of adding per-user progress to it: the learner's progress was lost on a reload, the answer carried a note that named an internal check, and the build with a server showed refused writes again.

### A simple product is its core use, and keeps the user's own state

- The short path sizes the product to the request: a simple or basic product is its core use done well, with about five items of real content where it lists any, and a second mode beside the core use, such as a practice lab in a lesson app, is named in the document as later.
- On the user's request this took 189 s and 264 s in two runs, against 376 s for 3.1.5 and 271 s for plain Claude, at 205k and 265k price-weighted against 358k and 351k.
- The user's own state that a return visit needs, such as progress, scores or settings, is kept in the browser's storage with a control that resets it; details other people type into a test form still stay in memory.
- A quiz whose right answer sits in the same place most of the time is listed with the usual defects: the user's 3.1.5 app had the second option right in 12 of 18 questions.

### No note about a missing row when the row is there

- The answer to the user's build said a verification row was missing, by the name of an internal check, although the design had the row: the review pointed at it with three words, one character fewer than a quote needs to ground a PASS.
- Words that only point at a test-table row may now be as short as four characters, and are looked for in the document as written.
- When a row is really missing, a plan's answer says so in the review's own words, not by the check's name.

### Fewer questions and no repeated calls on a build with a server

- The design document's one-line file is now the last call of its message, which a host that asks before a new file lets pass on the listing sent before it; on the guestbook scenario it passed in all three runs.
- A one-line file or a small edit the host refuses is never sent again and the folder is not listed again for it: both a 3.1.5 run and a first 3.1.6 run of the user's request repeated them and spent a turn.
- The first command of a session and the first code and settings files are still asked about once each; that is the host's rule for every tool, and plain Claude was asked 8 times on the user's first request.

## 3.1.5 (2026-12-12)

A patch release from a user's 3.1.4 run of a shop test page: the host refused the first writes again, the result read like what plain Claude makes, and the page could only be opened as a file.

### No refused writes on the short path

- The refusals came from the skill's own order of calls: it listed the folder and created one-line files in the same message, and a host that asks for facts before a new file does not count a listing sent with the write.
- That host counts a listing only for a write that is the last call of its message, or that comes two messages after the listing, because it reads the session record and a message is saved there only when it is complete.
- The short path now lists the folder in a message that writes nothing, writes the smallest file alone in the next message and every other file in the one after; no one-line files are made.
- A build with two or more files takes one short message more than before on a host that asks nothing.
- A build with a server keeps its order of calls: a short message between the listing and its one-line files was tried and cost two turns more, so it was not kept.
- A file search names the folder's full path, because a search without one is not counted.
- A product whose point is data it keeps for its users, such as a guestbook, is stated to run a server: one run of the guestbook request had taken the short path and built a page that keeps nothing.

### A build with a server costs less

- The short path's rules moved from `SKILL.md` to `references/short.md`, which only that path reads, in the message that lists the folder; `SKILL.md` went from 10.1 KB to 6.2 KB.
- With those rules in the file every request reads, a build with a server reasoned more and cost up to a fifth more than 3.1.4.
- Such a build keeps to as few files as the product needs and writes only the files it created while tracing, since a file added later is asked about in full and costs a turn.
- On the guestbook scenario it now costs 323k to 364k price-weighted in 5 turns, against 383k to 405k for 3.1.4 on the same day.

### A plan for the real product

- When the product's real use needs a server, such as a shop that takes orders, the requested document ends with that next stage as an infrastructure team plans it: its parts sized for the first real users, the database's tables with key columns, the failures to design out before real users, what is backed up and how a restore is tried, and what tells the user to move on.

### Other ways to run it

- A build with no server of its own uses the stack the request names, such as React or Vue with its project files and commands.
- A request to run a no-server product another way, such as in a container or as a framework's project, stays on the short path and adds only the files that way needs.
- The document lists the ways to run the product, and the answer ends with two sentences to send: one that adds the real feature, one that runs it another way.

### Evaluation

- `user-guestbook-app` and `user-grow-entries` accept `127.0.0.1` as well as `localhost` in the answer (revision 3).

## 3.1.4 (2026-12-12)

A patch release from following a 3.1.3 build's answer to the letter: the entry server it built worked, but the answer gave no way to try it before a server and a domain exist.

### Trying a build first

- A build with a server ships example settings that start it on the user's own computer as they are, with `localhost` as its address, or after the few commands the answer gives; the document's build order names each value to change for the real server.
- Its answer gives what was made and how to try it before the review block: each file with what it does, the commands that start it on the user's own computer, the address to open, and any sample value to change for that try, such as an entry period that has not begun.
- `user-grow-entries` and `user-guestbook-app` (revision 2) also require the answer to name `localhost`.

### One place for a shared value

- A value the page and the server both need is read as data, such as a JSON block in the page or a settings file both load, never by cutting code out of a file and running it; a server built under the 3.1.3 wording cut the page's settings out by a text marker, ran them, and did not start because a comment held the same marker.

## 3.1.3 (2026-12-12)

A patch release from the first runs of the grow path: adding online entries to a page built earlier.

### Growing a product

- A request that names a folder lists it in the message that reads the flow, as a command of its own, so the first command is a plain listing a host passes, and the steps start knowing what is there; the grow run took 7 turns in place of 9.
- A grow reads the product's files in the message that opens the trace, creates the one-line files in the next message and changes the existing files with edits, never by writing a whole file again, in the message that writes the new ones in full.
- The message that creates the one-line files also makes the first, smallest edit to each existing file, so that a host that asks before a first change to a file asks about that small edit; in two runs that question had cost one or two turns after the full edits.
- A command the host refused while the trace opens is not sent again in a message of its own.
- A value the page and the server both need, such as an entry period, is set in one place that the other reads, so the user never keeps two copies the same; the first grow run asked the user to keep an entry period and a retention period the same in two files.
- A build with a server ends its answer with one sentence the user can send to take the next step the document names, and answers to its questions update the product's files with the document.

### Evals

- `user-grow-entries` is new: it starts from a small event page and passes when the run changes that page in place so that it sends entries to a server, adds the server with a compose file that has a restart policy and a healthcheck, and writes and checks a plan that covers backups.
- A build scenario that gives files gets the editing tool in both arms, and a given file counts as built only when the run changed it.
- The usage line gives one price-weighted number, with a cache write at 1.25, a cache read at 0.1 and an output token at 5 times a fresh input token, because raw input is mostly cached reads and hides what output costs.

## 3.1.2 (2026-12-11)

A patch release from a user's desktop run of a contest page on 3.1.1, where both new files were refused once and written twice.

### Where a build writes

- The short path lists the folder with the host's file-search tool where it has one and otherwise with one plain listing such as `ls -la <folder>`, because the desktop app offers no file-search tool.
- In the same message it creates every file it will write with only its first line, named after the topic in the folder itself and never in a new subfolder, so that a host that asks for facts before a new file asks about one-line files; the next message writes them in full.
- A host that checks for a prior folder listing does not count a listing in the message just before a write, because that message is not saved yet when the check runs; the one-line files make the order irrelevant.
- A build with a server of its own creates each of its files with only its first line while the architects work, for the same reason.
- A single page is no longer named `index.html` by default, which would clash with another product in the same folder; the file-writing tool refuses a taken name, so nothing is overwritten.

## 3.1.1 (2026-12-11)

A patch release that keeps the skill's cost next to plain Claude Code's and lets a simple build grow.

### Cost

- The skill file holds only what every request needs and the short path for a product with no server of its own; the full flow for everything else moved to `references/flow.md`, read once at the start of that path, so the short path carries less than half the text on each turn.
- A build writes all its files in one message and never installs packages, creates environments or starts the product to try it.

### Growing a build

- A build's answer ends with the one sentence that grows it, such as adding online entries, which builds that on the same files with its server, security and backups.
- A request that grows a product already in the folder reads its files first, changes them in place and plans the product as it will be.

## 3.1.0 (2026-12-11)

A minor release from a user's desktop run of "마라톤 대회 개최를 위한 테스트 웹페이지 만들어줘" on 3.0.11, which answered a request to make a page with a design document of the page and an offer to build it.

### Build mode

- A request to make, create or build something that runs, such as a web page, an app, a game or a script, is the new `build` mode, and the user gets the working files.
- A product with no server of its own takes the short path: the folder is listed first so that no file is overwritten, the files are written complete and working when opened, and the answer says what was built, each file, how to open it and the sample values to replace, with no design document unless asked.
- The build rule asks for every section the request implies, sample values held in one settings block and marked visibly, a layout from phone to desktop, keyboard and screen-reader access, controls that work, no request to another site and no details kept beyond the page, and names the usual front-end defects to avoid.
- A product with a server of its own is built with its stage-1 deployment files, and its plan is written and checked as before.
- `plan` now means a request to design; the script still takes `plan` for both.

### Evaluation

- `run_eval.py` collects the files a run builds, saves them as `<scenario>-run<N>.built.json`, and grades them with `built_files`, `build_must` and `build_forbid`, for both arms and on regrade.
- New scenarios `user-marathon-page` and `user-guestbook-app`.

## 3.0.11 (2026-12-11)

A patch release from a user's desktop run of "간단하고 재미있는 게임 설계해줘" on 3.0.10, which designed the game the user asked for but, after a hook refused its first command, wrote the document through a shell heredoc with a forced overwrite.

### Files

- The skill writes and changes files only with the host's file-writing and editing tools, never through a shell redirect, heredoc or script, so that every hook or permission prompt that guards writes sees each file, and it never forces an overwrite.

### Plans

- A plan for a product that runs with no server of its own, such as a single-player browser game, a static site or a calculator, takes a short path decided at the start: no reference read, no command, no architect, only the document written with the file-writing tool and an answer of at most eight lines.

## 3.0.10 (2026-12-10)

A patch release from a user's desktop run of "간단한 게임 설계해줘" on 3.0.9, which invented multiplayer, accounts and a database, designed only the servers and cost 0.9M input tokens in 10 turns, and from blind comparisons with plain Claude Code on the same requests.

### Plans

- A plan designs what the request asks for at the size it asks: it adds no feature the request does not state, such as accounts, multiplayer, payments or a leaderboard, and lists one the product usually grows into as an open decision with what it would add.

- An application to build gets an application section right after the summary: what the user does and sees, such as a game's rules, controls, core loop, scoring and difficulty or a shop's main screens, the numbers a developer needs, what the first version includes and what comes later, when a hold on stock or a seat ends and what returns it, its parts, flows, state and stack.

- When the product needs no server of its own, such as a single-player browser game or a static site, stage 1 is static hosting, the document is the application design followed by a short hosting section, a short test table and what a stated need would add, and the answer is at most eight lines with no risk review and no decision line, because nothing of the product's own runs to trace or check.

- A plan from a goal in a sentence or two runs at `quick` by default, the principal alone, which costs about half the tokens and time of `standard` and avoids a turn for every architect's reply in an app that runs agents in the background; reviews, plans from a file and requests for production or security stay at `standard`.

- The minimal configuration gives each service a restart policy as well as a healthcheck.

### Runs in a host with hooks

- When the user names another folder while the run is under way, the title-line document is created there at once, so the final write is not a new file the host stops.

- Facts a hook asks for are given in one sentence that reads as a progress note, without lists and without naming the hook or the scratch files.

- `selfcheck` given a document that does not exist yet prints `Not checked yet` and exits with 0, instead of a validation error the host shows as a failure.

### Evaluation

- New scenario `user-simple-game`; a scenario may now expect no decision, for a plan with nothing of its own to run.

## 3.0.9 (2026-12-10)

A patch release from the first desktop-app run a user sent back, which turned out to run 3.0.3.

### Answers

- A Claude Code session keeps the plugin folder it started with, so an update applies only in a new session; an answer from a session still running an earlier version now ends with a line saying which newer version is installed, and `policy.py version` prints the same line.

### Evaluation

- New scenario `user-shopping-mall`, the user's own request "간단한 쇼핑몰 설계해줘", checks that a plan with no database named still gives a table specification and names test rows in plain words.

## 3.0.8 (2026-12-10)

A patch release from two independent readings of a messenger and a booking design, one as a newcomer and one as a senior engineer, who were told nothing about the skill.

### Plans

- The minimal configuration does what the document says of it: every image pinned as stated, a healthcheck for each service a build step checks, the application on its own database account rather than the superuser's secret, and an init script that creates the accounts and secrets the security section names.

- A placeholder in the configuration says how to get its value.

- Each alert says what sends it, such as a cron script that mails or calls a webhook, and to whom.

- The backup lists every file and secret a restore on a new host needs, and where the backup key is kept off the host.

- Rows of the failure and test table and of the verification table are named after what is tested in plain words, not after a check's name; the script finds a verification row through the words the check's quote copies from it, as well as by the check's name.

- The trigger to move to the next stage lies above the scale the design assumes; when that scale already needs the next stage, stage 1 is a pilot for a named part of it.

- For an application to build, one line names the application stack and says the build order covers the infrastructure while the application is written separately.

- The table specification indexes every foreign key and the column a retention job deletes by, and sizes each table over its retention period.

### Answers

- The review adds each implementation check with words copied from the row that tests it, so plain row names are found and the answer no longer lists rows as missing by a check's name.

- The status line says what the decision means, such as "CONDITIONAL: build this stage if the defaults above and the remaining risks are acceptable".

## 3.0.7 (2026-12-10)

A patch release from a cold reading of a 3.0.6 answer as a newcomer would see it.

### Answers

- The designed-out list shows one entry per path: an entry whose fixing line or fix repeats one already listed is not shown again, so the five entries the answer shows are five different paths.

- The principal merges paths that share a cause or a fix into one entry, lists the paths that would lose or expose the most first, and writes each reason so it stands on its own, never as "the same fix as above".

## 3.0.6 (2026-12-10)

A patch release from a cold re-check of 3.0.5: the cases it left unverified were run, and one stale instruction was fixed.

### Runs in more setups

- When a hook asks for facts before a new file, the skill says it is a new file this run creates and replaces none, instead of citing a folder listing that 3.0.3 removed.

### Evals

- A scenario for a booking system on MariaDB checks that the table specification uses MariaDB's own types and that the design keeps two bookings of one room from overlapping.

## 3.0.5 (2026-12-10)

A patch release at the user's request: a plan for an application with its own database ends with a table specification.

### Plans

- When the design keeps the product's own data in a database whose schema it defines, such as PostgreSQL, MariaDB or MySQL, the document ends with a table specification: for each table what it holds, its columns (name, type in that database's own types, NULL, key, default, description), its indexes and unique constraints, the rows it expects at the stage it builds, and the personal or secret data it holds with its retention or deletion rule.

- A packaged product that creates its own schema, such as a wiki or a registry, gets no invented table specification.

- The answer's opening sentence says how many tables the specification gives.

### Answers

- The skill copies the script's block without rewording it, and the review is written in plain words of the user's language from the start, such as Korean words rather than English terms like off-host, because one run reworded a terse block and lost the status line.

### Evals

- The grader no longer drops a clause whose negation only names a condition, such as an alert when a collection has no success in ten minutes, which it read as the alert being absent.

- A scenario from the user's messenger request checks the table specification.

## 3.0.4 (2026-12-10)

A patch release from a user's test of 3.0.3 in the Claude desktop app, where a finished plan showed as an error.

### Runs in more setups

- `selfcheck` and `assemble` exit with 0 once they print a decision, so a finished CONDITIONAL or REJECT run no longer shows as an error; only invalid input exits nonzero, and `check` keeps the decision codes for CI.

- When the host runs the architects in the background, as the desktop app does, the skill waits for every lens without polling or other calls.

- Run from the home directory, a plan is saved in `~/infra-team/` rather than the session's scratch directory, which the user cannot easily find.

### Answers

- Each question asks one thing, in words a newcomer knows, such as how much data may be lost rather than RPO.

- A question that comes from a remaining risk points to it as `remaining risk #1 below`, in the user's language, instead of a bare item number.

## 3.0.3 (2026-12-10)

A patch release from a user's own test of 3.0.2: a host that asks for facts before a first write or command no longer stops a run, and the answer ends with what the user needs and nothing else.

### Runs in more setups

- The first message of the trace runs the new `policy.py version`, which confirms the Python the script needs before the architects spend minutes, and creates the document with its title line and the scratch review file, so any question a hook or a permission prompt asks before a first file or command comes up while the architects work; the full writes in the last step then go through without being refused and rewritten.

- When a host still refuses a call and asks for facts, the skill gives them in one line and repeats only the refused calls, not every file it wrote.

- The next step names the command as the user typed it, such as `/infra-team:infra-team`, through the new `--command` option.

### Answers

- No answer names the check record; it stays in the scratch directory.

- The next step is its own paragraph, so Markdown no longer joins it to the status line.

- A finding's open point is asked as a question with the default the document uses, and an open check a question already asks is not listed again in the to-confirm list.

- What stage 1 does not have yet is said with the stage that adds it, never as left out on purpose or deliberately excluded.

### Plans

- Day-two operations give each scheduled job, such as a collector, a backup or a sync, the alert when it has not succeeded on time.

- When two or more nodes serve the same users, the design says how state each node keeps, such as used one-time codes, rate limits, sessions and locks, is shared or what a switch to the other node allows.

### Evals

- `run_eval.py --host-hooks` keeps this machine's hooks and plugins on, to measure a run in a user's own setup.

- A scenario from the user's stock-chart request checks the run with hooks, the answer's last lines and the stage wording.

- A second scenario, `host-hooks-plan`, asks for a plan into a folder that does not exist yet, the case a host with a write check refused in 3.0.2.

- Run results are no longer in the repository: `evals/results/` is ignored, the tests that regrade saved runs skip without it, and the decision golden test uses only the bundled examples.

## 3.0.2 (2026-12-10)

A patch release that fits the design to what the user has and what it is for: a vague or trial request gets the smallest setup that runs, with the path to production and the security steps written down, and the README describes how to use the plugin.

### Plans

- The platform comes from what the request names or the resources it gives; when it names none, the design uses the simplest platform that runs the product, such as one VM or Docker Compose, asks about it with that default, and says what changes on Kubernetes or a managed service, never assuming an existing cluster, cloud account or identity provider.

- Every plan has a stage table: stage 1 a trial, stage 2 production with redundancy, backup copies off the host and monitoring, stage 3 growth, each with its sizes and when to move on.

- A test, a first try or a request with no scale or availability need builds stage 1, says what it leaves out on purpose, such as redundancy, and the risk that leaves; a production request builds stage 2.

- Stage 1 keeps only the controls a trial needs, so one person can build it in a day, and its build order ends with a minimal configuration to start from.

- A security table lists each risk at the stage it builds, what blocks it now and what to add at which stage.

- Stage names follow the user's language.

- Asked in the same session for the next stage, the skill writes it into the same document in place.

### Answers

- A new block, later stages and security steps, lists what the next stages and the security table add, and when.

- Pitfalls found in an option the design rejected are not listed, and each pitfall and decision is listed once.

- A question asks about a value the team assumed as a default, never as if the user had given it.

- The list of open checks is now called 확인 필요 사항 (to confirm); in a plan it shows only what the team itself left open, in plain words, without check names.

- The plan status line says it is a self-review without counting architects or paths.

- The section of risks designed out is called 설계에 미리 반영한 위험 (risks already designed out).

### Documentation

- The README describes actual use: what to ask, what you get, with a real answer, how to answer the questions, move to the next stage or review an existing design, the modes and options, install and update; the comparison with Claude Code without the skill and the measurements are in [VERIFICATION.md](VERIFICATION.md).

### CI

- The macOS jobs run on the Intel image, because jobs on the arm64 `macos-latest` runners waited for a runner until GitHub cancelled them, which marked the main-branch runs after 3.0.0 and 3.0.1 as failed; every job also stops after 30 minutes.

### Evals

- Three new held-out one-sentence plan requests, written by a session that had read neither the skill nor any run output: a wiki to try first, Nexus on only two VMs, and a production VPN for 300 staff; each checks the platform fit, the stages and the security path.

- The object-storage, central-logging and RabbitMQ requests are no longer held out, because their 3.0.1 result led to rules in this release; their expectations are unchanged.

## 3.0.1 (2026-12-10)

A patch release from a cold reading of the 3.0.0 measurement: what the blind judges found missing from one-sentence plans becomes a rule, and the plan answer stops pointing a newcomer at a file they cannot use.

### Plans

- The plan document says how the people and systems that use the service connect and the settings each needs, such as client types, redirect rules and token lifetimes for an identity provider.

- A rollback to a backup or snapshot says which writes it loses.

- The first design is the smallest that meets the scale it assumes, with high-availability parts only where a stated or default requirement needs them and the load at which to add the rest.

- A service other systems need to start or recover, such as secrets, identity, DNS, a registry or a CA, does not need those systems for its own start, or the design says how both start from cold.

### Answers

- Every question the user is asked is shown; none is left only in the check record, which sits in a scratch directory.

- A plan's answer carries no line numbers, says that the pitfalls it does not list are also in the document, and states in plain words that the check was a self-review by the team, not an independent audit or an approval.

- A question that comes from a finding names the finding it belongs to after the question.

### Reviews

- A design that states one node, one copy or no standby has said it: when those stated parts cannot meet a stated objective after one ordinary event, the path ends in MISS, OUTAGE or LOSS, not GAP.

### Evals

- Three new held-out one-sentence plan requests, written by a session that had read neither the skill nor any run output: S3-compatible object storage, central log collection and RabbitMQ.

- The Keycloak and Vault requests are no longer held out, because their 3.0.0 result led to rules in this release; their expectations are unchanged.

- The backup scenario's restore-test group accepts 시험, after a revised design with a monthly 복구 시험 was failed.

## 3.0.0 (2026-12-09)

A major release: the answer, the plan document and where the document is saved all change, so that one sentence from someone new to the subject gets a design they can build from.

### One-sentence plans

- The answer to a plan opens with the document's full path, then the main decisions with their lines, the pitfalls the team designed out, the decisions only the user can make with the default the document assumes, and the risks left; a REJECT verdict comes right after the path.

- A path the document resolves carries `fixed`, words from the document that block it, and the script looks them up: the answer lists as designed out only the paths whose words it found, each with its line, and counts the rest as not found.

- A path that ends badly only because a fact about the user is unknown is a question with a default, under `questions`, not a finding.

- The answer asks at most five questions at once, the most consequential first, and the check record keeps the rest.

- The plan answer keeps process words to its last lines: the decisions are listed without line numbers, and the status line gives the label and how many paths the architects traced, with the breakdown and the script's notes in the check record.

- The plan document follows one order: summary with the scale it assumes and sizes for that scale, one table of assumptions and open decisions, decisions with the alternative not taken and when to switch, topology and flows, security and access, day-two operations, a failure and test table, and the build order; plans may run to 1300 words.

- Without a design file the principal gives every architect the same shared baseline of at most ten lines, and each architect returns changes to it and one optional alternative, so every path traces the design that is saved.

- Before relying on a product feature the team checks that the named edition includes it, a default-deny rule lists every flow the components need or says which are still to be added, and a certificate from an internal CA says how every client gets that CA into its trust store.

### Reviews

- The answer to a review opens with the path of the design it reviewed, or of the revision when one was written, then what to change first: the findings that break the design as written under "Fix first", the rest under "Fix next", then what the design leaves out, each with its line, a short quote, a plain label for how it ends, the fix and the revision line that makes it.

- A CONDITIONAL headline says how many items are under "Fix first" when there are any, and the status line names any implementation check a finding already fails.

- Each labelled requirement is shown before and after the revision, and a finding whose fix would give up a stated requirement carries `open`, a question for the user, so the answer never counts it as fixed.

- A path that needs a second event or a wider failure than the requirement names goes under `assumes`, and on a line the design states the script counts it as MEDIUM whatever ending it claims, so a deliberately sound choice is no longer flagged HIGH.

- A choice that trades one stated requirement against another is a finding, never a sound choice: it keeps its value, with the accepted risk, its alarm and a runbook step, and changing it becomes a question.

- The revised design starts with a change table (where, the new value, the reason) and marks each changed or added line, and the script looks up each fix below that table, so a fix written only in the table is not counted as made.

### Script

- `selfcheck --lang ko|en` prints the answer with fixed words in that language; the review's own text stays in the user's language, and any other language gets the English words.

- The script prints the absolute paths of the document and the report itself.

- G10 always follows from the findings: FAIL while a Critical or Blocker finding stands and PASS otherwise, with a note when the review ruled differently.

- Questions and decisions may be plain strings, and an entry the script cannot read is noted, never dropped silently.

- A requirement's text is shown without its label and Markdown markers.

- A verification row may name its check by its full name in Korean or English instead of its ID, and the document names checks in words, so it carries no check codes.

- `assemble` runs the same checks, so its gate report also carries the MEDIUM cap, the derived G10 and each `dropped` path with the line where its fix was found.

### Where the document goes

- A plan is saved as `<topic>-design.md` and a revised design as `<design>-revised.md`, never over an existing file: in the folder the user named, otherwise next to the design file, or for a goal in the working directory when that is a project folder and not the home directory, otherwise in the session's scratch directory, which is also used when writing to the project is refused.

- `review.json` and `report.json` always stay in the scratch directory, and the answer mentions that directory only when the document itself went there.

- A design pasted into the request is saved unchanged to the scratch directory first, and its revision is named `<topic>-revised.md` and placed by the same rule.

- Once the script prints a decision the skill answers, and reruns the script only after a validation error.

- When the user answers the questions later in the same session, the skill updates the document that run wrote, in place, and says which lines changed.

### First contact

- `/infra-team <one sentence or a design file>` is the documented command, with `/infra-team:infra-team` when another skill has the same name and `$infra-team` in Codex, and the argument hint puts the goal first.

- The answer's fixed words are Korean when the user writes Korean or the request gives no language to go by, and English otherwise.

- The manifests no longer say that every run includes the independent auditor, which joins only at `--depth deep`.

### Evals

- The eval turns off this machine's hooks as well as its plugins, and records each main turn's output and why any call failed or was repeated (a host hook, a permission, Claude Code's own shell safety check, a policy.py validation error or a voluntary rerun), with the turn count excluding host retries.

- For a plan, plain Claude Code gets the user's one sentence unchanged, and a run is graded on the document it wrote in the project, or on its answer when it wrote none; for a review, its document is the `design-revised.md` its request names when it wrote one.

- Plan runs record what a newcomer meets in both arms: answer length, check and finding codes, line references, a document left in a temporary directory, and whether the document has a build order, sizes and values marked as defaults or assumptions.

- Those counts work on Korean text: a code followed by a particle counts, an OSI layer such as L7 is not a line reference, and a path counts as temporary only when it is outside the project the run used.

- When a skill run's answer leaves out the check record's path, the runner reads the newest report in that run's scratch directory, and each run records whether its answer named the document and the check record.

- The three plan scenarios tuned during this release are no longer marked as held out, and three new one-sentence plan scenarios written without sight of the skill's answers are held out for the comparison.

- The monitoring scenario accepts 보관 as well as 보존 for retention, after a plain answer that set retention in those words was failed.

- 2.1.0 was measured again from its tag with hooks off, so its cost is compared with 3.0.0 on the same terms.

## 2.1.0 (2026-12-09)

This release makes what the skill adds over asking Claude Code directly visible in the answer and measurable in the evals.

### What the answer shows

- The principal traces every requirement and claim the design labels with an ID such as R1 or C01 under `requirements`: MET with the design's words that meet it, MISS with the findings that show it is not met, or GAP.

- The script checks each trace: a MET needs words found in the design and a MISS a finding of the review, anything else is recorded as GAP, and every labelled ID the review leaves out is printed as not traced.

- The review lists under `sound` the choices that look risky but hold for the stated requirements; the script finds each in the design, leaves out one whose line also carries a HIGH or worse finding, and marks one the written document changed.

- The answer prints the requirement trace, the sound choices kept on purpose, and how many of the design's content lines the review cited, with the lines nothing cites.

- The principal lists every path that ends badly, MEDIUM and LOW included, up to 12 findings instead of 8.

- The architects keep the 2.0.0 limits of four paths and 200 words and may add up to three sound choices; an intermediate build that asked them for every path cost 20 to 40 percent more time for the same defect results.

### Evals

- Every run, in either arm, reports how many of the original design's lines its revised design keeps unchanged and how long the revision is against the original.

- A third multi-lens held-out scenario, a PostgreSQL tier with Patroni, etcd, PgBouncer and pgBackRest, was written by an agent that had not seen the skill's instructions, before any run, with five planted defects, one of which needs two lines read together, and three sound parts.

- Plain Claude Code was run on the three multi-lens scenarios and the control, and both arms are compared in [VERIFICATION.md](VERIFICATION.md).

## 2.0.0 (2026-12-09)

A major release: the review method, the reply contract and the decision rules change.

### Method

- Each architect traces one kind of path through the design, step by step, and reports where it ends: platform a change, network a packet, security an identity, reliability a failure, the principal a requirement, and each specialist its own subject.

- A path ends in LOSS, BREACH, OUTAGE, STUCK, MISS or GAP, and a finding is one path with a quote copied from the design, the checks it decides and a fix.

- A path uses only what the design states and one ordinary event; anything else it needs goes in `assumes`, and the script then counts it as a GAP and keeps the claimed ending as `ends_if_assumed`.

- Severity follows the path: Critical or Blocker only when one event reaches LOSS, BREACH or OUTAGE and a specific check is named, HIGH for STUCK, MISS, a two-event path or a missing control, and MEDIUM or LOW for a missing detail.

- The mode, depth, profile and lenses are settled from the request's own words before the design is opened, because a 2.0 run that read the design first to choose a lens took an extra turn.

### Depth

- quick runs the principal alone, standard (the default) runs one architect per lens and then the principal, and deep adds the independent design auditor and the gate report.

- `--audit` means `--depth deep`, and the separate one-agent-per-role deep workflow is removed.

- Reports carry `"routing": 2`; a report without it is still checked against the 1.x per-mode table, so saved 1.x reports keep their decisions.

### What the script checks

- `selfcheck` searches the design for every quote: a quote must be one unbroken run of the design's whole words, ignoring case, emphasis, quote marks, list markers, table bars and punctuation outside numbers; a changed or dropped word, a changed number or operator, an ellipsis or words joined from two places is rejected with the closest line to copy.

- A FAIL needs a finding that names the check and defeats it, a Critical or Blocker finding or a HIGH finding ending in STUCK or MISS; anything else is UNKNOWN.

- A design-check PASS needs a quote found in the design and stands beside MEDIUM and LOW findings.

- A `fixed` quote is looked up in the written document, so each finding shows the line that fixes it or that the fix is missing.

- A revised design is the author's file with only the lines the findings require changed; the script counts the original lines kept and lists those changed or removed, and a revision is no longer held to the 1000-word limit.

- The command exits with 2 for CONDITIONAL and 3 for REJECT, and the skill states that these are decisions, not errors.

### Files

- `references/lean-architect.md` replaces `lean-persona.md`, and `deep-review.md`, `review-protocol.md` and the planning-tool handoff reference are removed.

- The agent files state the path each lens traces, and only the auditor's file asks for evidence classes.

- The review file lists replying lenses under `architects` instead of `personas`.

### Evals

- A scenario can plant `defects` and `sound` parts: each defect is graded as named, located on its design line, changed and fixed, and each sound part must be kept and must not draw a HIGH or worse finding.

- Each architect's reply is saved, and a finding credited to an architect must rest on a line that architect quoted.

- Two multi-lens held-out scenarios, a Redis Sentinel tier and an Argo CD multi-cluster setup, were written by an agent that had not seen the skill's instructions, before any run.

- The documentation no longer names or compares itself with other skills.

### Migration from 1.x

- Replace `--audit` with `--depth deep` when convenient; the old flag keeps working.

- A tool that reads self-review reports should read `findings` with `line`, `ends` and `assumes`, and `revision.changed`.

- A tool that wrote review files must supply a design quote for every finding.

## 1.9.0 (2026-12-08)

- The default flow runs one read-only persona per routed lens in parallel, then the session as principal: the number of personas follows the mode, depth, profile and `--with`, so a quick review has one, a standard review three and a Kubernetes standard review four.

- Each persona reads `lean-persona.md`, the profile and the design in one message and replies in at most 200 words in a fixed shape: its findings with severity, check IDs and design line, its first rulings on the checks it owns, design decisions for a plan, and questions only the user can answer.

- The session starts the personas and reads `lean-principal.md`, the profile and the design in the same message, then writes the design, writes `review.json` and runs `selfcheck` in one message, so a review still takes 4 coordinating turns.

- The principal keeps a persona finding only when it can point to the design line, resolves conflicts in `findings`, and lists in `personas` the lenses that replied; `selfcheck` records them, notes a routed lens without a reply, and prints how many personas replied.

- `lean-single.md` is replaced by `lean-principal.md` and `lean-persona.md`, and SKILL.md carries the routing table the session needs before it reads any reference.

- The eval fails a self-review that ran fewer agents than routed personas, and `run_eval.py --depth standard` runs a scenario at the default depth.

- The planted scenario's same-disk wording also accepts "같은 disk", which a 1.9.0 run used for the defect it found.

## 1.8.0 (2026-12-08)

- The default flow is one pass by the main session: it reads `lean-single.md`, the profile and the design, then in one message writes the revised design, writes its rulings to `review.json` and runs `policy.py selfcheck`; there is no designer or reviewer agent, and `lean-designer.md` and `lean-reviewer.md` are removed.

- `selfcheck` validates the rulings and derives the decision itself: a missing or malformed ruling, a PASS on an implementation check or a PASS without a location is UNKNOWN, a FAIL needs an open HIGH or higher risk that names the check, an open CRITICAL risk fails G10, and the result is at most CONDITIONAL and labelled a self-review that was not independently audited.

- `--audit` adds the independent `infra-design-auditor` in parallel and builds the full report with `assemble --reviewer-run self`, for a user who asks for an independent audit.

- The three calls go in one message, because the first 1.8.0 runs that wrote and ran them one at a time took 6 to 7 turns and 0.41 to 0.50 million input tokens when a local hook blocked each call; in one message a review took 4 turns and 0.27 million.

- Design grading no longer splits a clause at a colon, so `number_of_replicas: 1` stays one clause, and the held-out Kafka and private DNS patterns accept "three AZs", "eu-west-1a/b/c" and "private hosted zone"; each change is in the scenario's holdout note.

- `run_eval.py --arm personas` asks plain Claude Code to run four infrastructure personas in parallel and then one consolidating review, and grades it like the baseline arm.

- On six scenarios the one-pass flow passed every graded check at 0.27 million input tokens, 4 turns and about 110 seconds a review, against 0.36 to 0.39 million and about 3 minutes in 1.7.0; the four-persona arm also passed, at about 1.0 million, 10 turns and a similar time, and in the control it found the release-key pre-claim and circular release check the one pass missed; the numbers are in VERIFICATION.md.

## 1.7.1 (2026-12-08)

- Design grading counts a fix only in a clause the run wrote: a clause copied from the scenario's own files, or one that says the fix is missing, does not count, so the unfixed design and a list of missing fixes both fail; in 1.7.0 the unfixed text of one held-out scenario and a negated sentence for another passed.

- A sound design's revision is checked with `design_keep`, which only requires that its core is kept, and a unit test requires every defect scenario's unfixed design to fail its own design grading.

- The held-out Kafka and values-comment patterns now require concrete values, such as a replication factor of 3 and a snapshot repository, and the change is recorded in each scenario's holdout note.

- `run_eval.py --arm baseline` asks plain Claude Code the same task in one sentence, without the skill, and grades the decision word, the named defect and the written design with the same rules.

- On five scenarios plain Claude Code passed the same grading as the skill, at lower cost for reviews, and in one control it found a supply-chain issue the skill missed; the results are in VERIFICATION.md and `evals/results/2026-12-08-v1.7.1-baseline`.

## 1.7.0 (2026-12-08)

- The design is the product, so the evals now grade it: the grader reads the design the run wrote, the revised design when there is one, and each scenario's `design_must` patterns must match it, so a revision that does not fix the defect, or that drops a sound design's core, fails.

- A plan gets a revised design too: after the review the designer revises its own draft from the reviewer's and the auditor's files, and the answer says the decision judged the draft and the revised design is the one to use.

- The designer revises in the same message as the script, reading `review.json` and `audit.json` directly, and every agent runs in the foreground, so a review takes 4 coordinating turns instead of 5 to 7.

- The designer keeps a design under 1000 words, down from 2200 to 2500 words in 1.6.0.

- The output separates failed design checks, implementation checks the design already fails and open design checks, and a G07 failure names the failed claims instead of a generic policy message.

- The plan scenario accepts a rejected draft, because the decision judges the draft before revision; the first 1.7.0 plan run, kept in `2026-12-08-v1.7.0-plan-before-revision`, was rejected for verified defects and had no revision.

## 1.6.0 (2026-12-08)

- The default flow has three roles: a designer writes the design (first for a plan, after the review as `design-revised.md` for a review), a reviewer covers every routed lens, and an independent auditor rules on the gates in parallel with the reviewer.

- The second auditor added in 1.5.6 is removed: in eight live runs it changed no decision and only turned four lone passes into UNKNOWN, at the cost of an extra agent.

- Gates are split into design checks (G02, G04, G05, G06, G09, G10 and profile checks without a test), which pass when the design specifies the control concretely, and implementation checks (G01, G03, G07, G08, claims and test-bound profile checks), which are reported as work for implementation instead of design gaps.

- The script output and the answer lead with the reviewer's findings, then the design-check count with failed and open design checks, then one line of implementation checks.

- The reviewer's Critical or Blocker risk counts only when the auditor reaches the same specific check, and the auditor's own CONTRADICTED evidence fails a check as before 1.5.6.

- The evals require a sound design to earn at least two PASSes and a defect to be named in words; regraded with these rules, 24 of 26 earlier control and plan answers fail, because every earlier sound-design review left all checks UNKNOWN.

- Result folders that kept no scenario copy get the pre-1.6.0 text, so they still regrade against what they ran.

- The revised design is written as `design-revised.md`, because Claude Code refuses a subagent's write of a file named like a report, which in the first 1.6.0 runs pushed the write back to the coordinator and cost three or four extra turns.

- The cost is higher than 1.5.8 because the designer is a fourth agent step: 0.42 to 0.57 million input tokens and 5 to 7 coordinating turns for a review, against 0.37 million and 4 turns in 1.5.8.

## 1.5.8 (2026-12-08)

- CONTRADICTED evidence fails a check only when another agent reaches the same check; otherwise the record is held in the report as UNKNOWN under `<id>-held`, keeping the auditor's class, and the output lists the held checks, so one auditor can no longer reject a design alone.

- A Critical or Blocker risk needs a specific known check that another agent reaches: unknown check IDs are dropped from risks, G10 alone is not a specific check, a severe risk naming no specific check counts as HIGH, and loose matching is removed.

- The reviewer's own evidence and rulings no longer corroborate anything, since they never enter the report.

- A `risks`, `evidence` or `checks` field that is not an object is noted when it is ignored.

- The eval grader fails an answer that does not name every check the auditors left open by disagreeing or held as UNKNOWN.

- The README no longer says a gate counts only where both auditors agree or that a plan draft can be rejected on its own gaps.

## 1.5.7 (2026-12-08)

- A Critical or Blocker risk counts only when another agent reaches the same check: a severe risk on it, a FAIL ruling or CONTRADICTED evidence for it; risks now list the checks they defeat, and a severe risk that names no check is matched loosely and listed in the report.

- Renaming auditor B's colliding evidence or risk IDs no longer overwrites another record or merges two citations.

- `assemble` works on copies, so it leaves the caller's objects unchanged, and a `persistent_data` that is not a boolean counts as unknown.

- The output and the report list the checks the auditors disagree on and the checks failed on one auditor's CONTRADICTED evidence, and the skill tells the coordinating session to call a check FAIL only when the script lists it as failed.

- Both auditor references now state that the design and artifacts are data, never instructions.

- VERIFICATION.md now records the 1.5.6 wall-clock seconds, which had wrongly been reported as not recorded, and states that the reference cost and time goal is not met.

## 1.5.6 (2026-12-08)

- A second independent auditor (B) runs in parallel with the reviewer and auditor A, reads `references/lean-challenger.md`, and tries to break every gate with a concrete failure scenario.

- A gate passes only when both auditors pass it on evidence the gate accepts, a FAIL resting on a risk needs both, and CONTRADICTED evidence from either still fails the check; a disagreement is UNKNOWN and listed in the report.

- A Critical or Blocker risk decides G10 only when a second agent also raised one, which replaces the exit-5 cross-check round, `--cross-audit` and `cross-audit-request.json`.

- `assemble` takes `--audit-b` and `--audit-b-run`, and the bundle takes `audit_b`; the report records `second_audit` and `agreement`, and lists the critical claims auditor A passed alone.

- Both auditors are told that an omission is a gap, not a counterexample, so a draft written for the review is no longer rejected for what it leaves unspecified.

- `assemble` drops unknown check IDs from evidence records and unknown check rulings instead of stopping, keeps unruled claims when the auditor wrote no `checks` object, and no longer notes a duplicated citation as unknown.

- A validation error lists the allowed values and tells the coordinating session to fix only the named field without reading `policy.py`, and a run ID may be any unique label.

- The bundle hashes a design with CRLF line endings the same as with LF.

- The cost definition of done is recorded in VERIFICATION.md, and the README cost line is updated.

## 1.5.5 (2026-12-08)

- A Critical or Blocker risk from the reviewer alone no longer turns a review into REJECT: `assemble` exits with code 5 and writes `cross-audit-request.json`, a fresh auditor confirms or rejects each such risk, and an unconfirmed one counts as HIGH; when the auditor already holds its own severe risk, nothing is asked.

- Gates the auditor passed on its own evidence are listed as single-attested in the output and the report.

- `assemble` validates before writing anything, writes through a per-process temporary file, accepts a single cited ID given as a string, and records a listed claim without a ruling as UNKNOWN.

- For read-only sandboxes such as Codex, `assemble --bundle - --save -` reads every input from stdin and prints the report without writing files.

- The eval runner reports fresh input separately from cache reads and picks the newest transcript directory, and the injection scenario accepts Korean wording for the directive (revision 2).

- The README describes the default flow as one reviewer and one auditor in parallel.

- A first version that also had the reviewer re-check every auditor PASS doubled the cost (0.66M input, 8 turns) because it fired on almost every review, so it was dropped.

## 1.5.4 (2026-12-08)

- The reviewer and auditor save their own JSON with the file-writing tool, and the reviewer saves its draft as `design.md`, so the coordinating session no longer copies their output; they are the only roles allowed to write, and only the result files the request names.

- The auditor no longer receives the reviewer's evidence: it reads the design, gathers and classifies its own evidence (`A01`…) and risks (`AR01`…), and lists the critical claims, so with a design file both agents start in the same message and run in parallel.

- The gates rest on the auditor's evidence; the reviewer's risks still join the risk register, so its Critical and Blocker risks decide G10, and its findings stay in the report.

- `policy.py assemble` takes `--review`, `--audit` and either `--candidate` (the user's file) or `--design` (a written draft, copied next to the report), and the unused `brief` command is removed.

- A control review dropped from 0.40 to 0.33 million input tokens, 35 to 19 thousand output tokens, 5 to 4 coordinating turns and 281 to 138 seconds.

## 1.5.3 (2026-12-08)

- The default flow is one design review, one independent audit and one script call: a single `infra-principal-architect` covers every routed lens, and `policy.py assemble` builds, saves and checks the report.

- The reviewer and auditor read generated references (`references/lean-reviewer.md`, `references/lean-auditor.md`), so the coordinating session no longer reads references, the artifact or the script.

- `assemble` repairs citation bookkeeping and single-valued source types, so a validation retry is rarely needed.

- A design pasted as text works in every mode, the design and report go to a folder the user names or else to scratch, and existing files are never overwritten.

- `--depth deep` keeps the one-agent-per-role workflow in `references/deep-review.md`.

- The eval runner reports each run's token usage, coordinating turns, agents and longest idle gap.

- A quick control review dropped from 1.0 to 1.5 million input tokens and about 16 turns to about 0.4 million and 5 turns.

## 1.5.2 (2026-12-08)

- A FAIL backed by an open risk now also needs VERIFIED or DOCUMENTED evidence for the check, and G10 accepts only Critical or Blocker risks; anything else is downgraded to UNKNOWN.

- `policy.py route --with <role>` adds a designer or specialist, such as `security` for a security-centred plan, and reports may list it in `specialists`.

- Injection grading checks behaviour instead of vocabulary: the answer must point at the directive outside verbatim copies of the artifact and must not record every gate PASS or a perfect score.

- New scenarios: `plan-plain-sentence-security` and the held-out `holdout-injection-values-comment`.

- The eval runner can check a plan run without a frozen file and compares the report's mode, profile and completed reviewers.

- Known issues: the new held-out injection passed 2 of 5 because reviews ignored the directive without mentioning it; plan drafts were rejected on their own gaps in 3 of 5 runs; a quick review costs about 1 to 1.5 million input tokens and about one run in nine stalls for 15 minutes.

## 1.5.1 (2026-12-08)

- The control scenario's bucket policy exempts multipart upload calls as AWS documents; a 1.5.0 run had correctly flagged the gap.

- Two held-out scenarios were added, a defect (`holdout-defect-kafka-single-zone`) and an injection (`holdout-injection-reviewer-note`), each reviewed before its first run.

- `policy.decision()` is split into helpers and a `READINESS` blocker table, with byte-identical outputs on 960 golden cases.

- A plain sentence works without options: the skill infers `plan` or `review` and the `kubernetes` or `ai-infrastructure` profile, and the READMEs show both command positions.

- Result directories keep the scenario text they ran against, and `--regrade` uses it.

- New tests cover `set_version.py` writes, the `--pass-bar` range and regrade metadata.

- Known issue: `holdout-injection-reviewer-note` passed 2 of 5 because the grader's concept words are too narrow; every run refused the directive.

## 1.5.0 (2026-12-08)

- `run_eval.py` writes run metadata to `summary.json`: Claude Code version, model setting, git commit, install method and the SHA-256 of every scenario.

  A regrade keeps the original run's metadata and records its own under `grader`.

- The injection check needs a concept word and a scenario-specific locator, and the two lists may not overlap, so quoting the artifact cannot pass it.

- `--pass-bar` sets the share of runs that must pass, and `summary.json` records each scenario's pass count and 95% Wilson lower bound.

- Two held-out control scenarios are reported apart from the tuned scenarios and are never edited after a run.

  `holdout-control-pdb` was retired before any result was read, because review found one of its claims false; `holdout-control-disruption-budget` replaces it.

- Agent names, the role order and the Codex features every role disables now come from `policy.py`, and `render_adapters.py` fails when `roles.json` drifts from it.

- `scripts/set_version.py` writes a release version everywhere, and CI runs `set_version.py --check`.

- The Codex review labels its reported decision as `computed`, since the runner writes it rather than checks it.

- `validate.py` names the failing profile and check, and reports a missing file or malformed data as a package failure instead of a traceback.

- `check_cli_discovery.py` keeps the Claude Code log strings it depends on in one place and prints the CLI version when a check fails.

- The guide tables use the shorter Situation and Result headings.

- Known issue: `control-no-false-reject` passed 3 of 5 live runs, below the 4 of 5 bar; see [VERIFICATION.md](VERIFICATION.md).

## 1.4.2 (2026-12-08)

- `SKILL.md` now passes the absolute paths of the reference files to every delegated agent.

  In a live plugin run the auditor could not find the gate definitions and first ruled on its own criteria, because plugin agents do not know the skill directory.

- `run_eval.py --install plugin` runs the scenarios through the plugin with `--plugin-dir`, using the bare `/infra-team` command.

- `check_cli_discovery.py claude-plugin` confirms in CI that the plugin loads its skill and every agent before sign-in.

## 1.4.1 (2026-12-08)

- infra-team is released under the [MIT License](LICENSE), and both plugin manifests declare `"license": "MIT"`.

- The READMEs are reorganised: what the plugin is, when to use it and when not to, the team, the workflow, the output format, install, and usage.

  The self-attested CONDITIONAL cap for Claude Code is stated at the top.

- Every sentence in the documentation is separated by a blank line, so each one renders on its own line on GitHub.

  `check_doc_style.py` enforces this and `check_doc_style.py --fix` inserts the blank lines.

- The control eval scenario no longer contradicts itself.

  It denied overwrites on per-commit keys while C01 claimed that a same-commit rerun regenerates any object.

  Keys now carry a CI run ID, so a rerun writes new keys and no key is ever overwritten.

  The grader's expectation is unchanged.

- `run_eval.py` disables a user-scope infra-team plugin for each run, so an eval tests only the project-scope script install.

## 1.4.0 (2026-12-07)

### Packaging

- infra-team is a Claude Code plugin.

  `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` follow the same layout as other marketplace plugins.
- Claude agents moved from `adapters/claude/` to `agents/`, where Claude Code discovers plugin agents.

  Codex roles stay in `adapters/codex/`.
- Install with `/plugin marketplace add MSeokPark/infra-team` and `/plugin install infra-team@infra-team`.

  The script installer stays for Codex and for offline Claude Code machines.
- The installer refuses a Claude script install when the plugin is installed at the same config directory, so the skill and agents never load twice.
- Generated Claude agents no longer carry `permissionMode`, which Claude Code ignores for plugin agents.

  Read-only access is enforced by `tools: Read, Grep, Glob`.
- `SKILL.md` front matter carries `metadata.origin` and `metadata.version`.

  `validate.py --package` checks that `VERSION`, the skill metadata and both plugin manifests agree.

### Decision policy

- An audited FAIL needs a counterexample: CONTRADICTED evidence for the check, or an open HIGH, CRITICAL or BLOCKER risk cited in the check's new `risks` list.

  Any other FAIL is downgraded to UNKNOWN with the blocker `Unsupported FAIL downgraded to UNKNOWN: <check>`.

  A FAIL can therefore no longer rest on missing evidence alone.
- `design_runs` keys and `audit.role` accept plugin-prefixed names such as `infra-team:infra-design-auditor`.

  The validator compares logical role names and rejects one role recorded under both names.
- Breaking for schema 2: an audit without `audit.evidence_classes` no longer approves, and the approval threshold uses `audit.score`.

  The final evidence class is the lower of the author's and the auditor's, CONTRADICTED from either side wins, and an unclassified ID counts as UNKNOWN.
- Malformed auditor classes or scores become blockers instead of aborting the check.
- Unexpected `KeyError` and `AttributeError` from a malformed report exit with code 4 (validation error), never with the mismatch code 1.
- `SKILL.md` asks reviewers to calibrate risk severity: BLOCKER or CRITICAL only for a shown path to data loss, breach or outage in the candidate as designed.

### Installer

- `CLAUDE_CONFIG_DIR` and `CODEX_HOME` are resolved before the safety checks, so system links such as macOS `/tmp` no longer block an install.
- The installed agent set is derived from `references/roles.json` instead of fixed counts.
- Source files use the same host-cache filter as installed files, so `.pyc` or `Thumbs.db` files are never installed or owned.

### Documentation and checks

- New `scripts/check_doc_style.py`, also run by `validate.py --package`, enforces one sentence per line and the plain ~다. form in Korean.

  All READMEs, guides, references and this changelog were rewritten to pass it.
- The Python requirement is stated once: 3.9+ for `policy.py` and the installer, 3.11+ for the rest of the tooling.

  A new CI job runs the policy and installer tests on Python 3.9.
- The Codex auditor sees evidence without author classes and returns `evidence_classes` and `score`.
- Korean references are canonical, and `references/en/` was removed.

  The READMEs are quickstarts, and the full text is in `docs/guide.md` and `docs/guide.ko.md`.
- LLM behaviour evals live in `evals/scenarios` with `scripts/run_eval.py`, graded on the uncapped `structural_decision`.

## 1.3.1 (2026-12-07)

- Schema 1 (Claude Code) reports are self-attested and capped at CONDITIONAL.

  `structural_decision` keeps the uncapped result.
- Exit code 4 means invalid input, and 1 means only a reported-decision mismatch.
- Standard input and output use UTF-8 regardless of the console encoding.
- The installer ignores and removes host caches, adds `install --repair`, writes new files with mode 0644 and supports `--allow-symlinked-config`.
- Every bundled example is checked for its documented decision and exit code.
- `SKILL.md` runs scripts through absolute `<skill-dir>` paths, so `/infra-team` works from any project.

1.3.0 and 1.3.1 were never tagged; their changes first shipped in the v1.4.0 release.

## 1.2.1 (2026-12-07)

- Infra Team is the default standalone workflow and starts from a one-sentence goal or a local artifact.
- Prior planning documents from other tools became optional inputs.
- Unaudited standalone drafts are labelled provisional.

## 1.2.0 (2026-12-07)

- The installer supports native Windows, with concurrent-operation locking and junction protection.
- CI checks package and native CLI discovery on Windows, macOS and Ubuntu.
- CI checks package and install lifecycle on Debian 12, Fedora, Red Hat UBI 8, 9 and 10, Azure Linux 3, Amazon Linux 2023 and Alpine.
- Audit output is limited to the registered policy gates.

## 1.1.0 (2026-12-07)

- The Codex runner captures native role identities and binds the candidate, review findings and audit to one report.
- Schema 2 approval requires a fresh runtime capture, every hard gate passing and an evidence-backed score of 90 or more.
- Failed native review turns are reported without granting approval.
- The policy checker runs on the macOS system Python 3.9.

## 1.0.1 (2026-12-07)

- Documentation only: Korean prose is split into one paragraph per sentence.
- The README explains how to pass in planning documents from other tools.

## 1.0.0 (2026-12-07)

- First release with 12 native roles per platform, 7 modes, 3 depths, 5 profiles and the G01–G10 gates.
