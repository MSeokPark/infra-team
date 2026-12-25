# Plan path

This is the path for a goal to design, for options to compare, a move to plan or a failure to analyse, and for taking a product that already exists to real operation; `SKILL.md` says when to take it and what the first message does.

Write and change files only with the host's file-writing and editing tools, never through a shell command such as a redirect, a heredoc or a script, so that every hook or permission prompt sees each file, but for the base files the check names after `--copy`; never force an overwrite.

Write only your document and the files of its stage.

Run scripts as `python3 -B "<skill-dir>/scripts/policy.py" …` (`py -3` or `python` on Windows), never by a relative path.

## Settle first

Say in one line for yourself what the thing asked for is there to do, such as a staging environment to rehearse a release, a backup to bring the data back, monitoring to tell someone in time: the design does that job completely in the stage it builds, and only what goes beyond it waits for a later stage.

- **The simplest thing that does the whole job** is what you design, also when a newcomer's question names a heavier one: a homepage of plain files goes to a static hosting service and one its staff edit to a hosted site builder, not to a server, and mail, chat or files for a small office to a subscription; the document and the first line of the answer say so with the reason, and what was named comes as the alternative, with when it is the right one and the sentence that asks for it; a request that shows a reason for the server, such as a machine they have, a rule against outside services, a program or data of their own, or that names a product to run, gets the server; and what the user has decided, or wants to do themselves, such as "we want to run our own mail" or "직접 운영하려고 해요", is designed to the end as they said it, with the simpler way and when it is better in two sentences, never the other way round.
- **Size** it for the scale the request gives, or else for its first real users, stated as an assumption: the fewest parts one person can build and run, never a part whose need the request does not show, such as a queue, a cache or a second region, and never one so small that it cannot do its job; the assumed load stays well below the design's own alert thresholds and below what each hop takes with its default limits, such as the messages a broker hands out before the store has confirmed the last ones, and what can grow without limit, such as a topic, a log or an upload, has a cap.
- **Platform**: the one the request names, or the simplest that runs it; do not assume a cluster, a cloud account or a tool the user did not mention, and where the request counts its machines, those are all there are: the design places everything on them, each holds a copy of what the loss of another would take, such as its database, and what would be better on another, such as an admin PC or a file store, is an option with what it adds.
- **A fact only the user has** that sizes a part, such as the memory of a GPU, is a table of two or three cases with the choice for each, the default marked, never one guess.
- **Each kind of person** in it has a way to do their daily work, such as the teacher who uploads a lesson and not only the student who watches it.
- **Software** for a common need, such as a wiki, is a maintained product people already use, never one you write; to try it first, it runs on one computer with one compose file and moves to a server with its data.
- **People** at an organization of more than a few dozen sign in through the directory it already has, such as Microsoft Entra ID or Google Workspace, and get access by their group; a small team gets one account each.
- **What runs on a schedule**, such as a nightly load or a report, takes the day it works for as an argument, so that a past day runs again the same way and twice does no harm; each has an account of its own that reads only its own secrets, waits for what it needs instead of a guessed hour, and tells an outside watcher when it starts and ends, so that one that never started is noticed; one timetable shows them all with the backup and the updates, so that no two heavy ones meet, and a full disk warns before it stops them.
- **Code that others write**, such as a CI job, a plugin or an upload that is processed, runs without a privileged mode or the host's container socket, away from every secret that is not its own, and reaches only the addresses it needs, never the rest of the internal network; where a tool cannot work so, it gets a machine of its own that only named projects may use.
- **Backups** leave the building or the account from the first stage on, and a second copy stays near when bringing everything back over the line takes longer than the work can wait.
- **Many machines** are set up by one repeatable file, such as `host.sh` with one `host.env` on each or an Ansible playbook, never by hand, and an alert names the machine.
- **What exists already**, such as production, a domain or an account, is named where the design touches it, with how the two are joined and kept apart; the records of a domain that moves are copied first, so that its mail goes on.

The choices above are already made for you, so do not weigh them again: before the document, note the parts, their sizes and the file names in at most ten short lines, then start writing at once, and settle what is still open in the section it belongs to; never go through the design, a script or a rule of this file in thinking, since a page thought out first is paid for twice.

## Write

In the second message, search once for the whole name, without its extension, of the document, such as `<topic>-design`, and of every file the build order will apply, as `grep -rli -e <name> -e <name> <folder>`, one plain command with nothing chained or piped after it, list that same folder with `ls -la <folder>`, and write nothing; when the folder is not there yet, use the folder above it; write no file whose name that search left out, so name every settings and policy file in it.

In the third, after one sentence that says what is written and that it takes a few minutes, write the document as that message's only call, with no more thought before it than those ten lines.

In the fourth, write the files the first stage applies, the smallest first and each in full, beside the document, or edit the existing product's files in place, then as the last call run this check:

`python3 -B "<skill-dir>/scripts/policy.py" built --lang <ko or en> [--test <test file>] [--copy <base files>] <every file written or changed>`

Write each path out in full, never through a shell variable such as `$W`, which the host refuses with an error the user sees; it checks that the files are complete and parse, scripts included, so check none of them another way, and it runs a product's own test once; when it prints `Product check failed`, fix only what it names and run it once more.

Skip the fourth message when nothing in the first stage is applied as a file.

Then, after one sentence that says you are going through it once more as the person who builds it, make at most ten edits in one message, ending with the same check when a file changed, and read nothing again: every `<...>` has a step that says where its value comes from; every step has what it needs before it, such as a key, a right, a folder or a tool; every file is used by a step and every alert by a file; the loss of any one machine, account or person leaves a way back that is written down; what may be reached from outside, and what the servers may reach, is closed but for what the flow needs; and the document, the files and the answer give the same numbers.

On Linux servers of the user's own, the safe settings, the firewall, Docker, web addresses with HTTPS and updates are the file of `base-host.md`, and monitoring, alerts, backups and restores those of `base-ops.md`, both of which the check copies: write only `host.env.example`, `ops.env.example` and what is the design's own beside them, and never write again what they do.

**A product on `app_base.py` that goes to real operation** needs no container, no proxy and no unit, since `host.sh app <address>` does all of it, so the files are `host.sh` and at most the two settings files, and its document is `<topic>-operation.md`, at most 600 words: where it runs, one they have or a rented one with its size and monthly price, and who can reach it there; the steps from the server to the first colleague signed in, each with its command and what shows it worked; the copies that leave the server and a check from outside that mails when it is down, both at the size of the people who look after it; what to do when something was deleted, an organiser leaves or loses the link, an update goes wrong and the server is gone; and what is still open for its kind of use, such as names nobody checks.

Write only the files that stage needs, at most eight and as short as they work, with one script where two share their settings, such as the Terraform, a compose file, a playbook, a deploy or backup script and an `env.example` with placeholders for every secret: versions pinned in full to the ones `versions.md` lists, each script stopping at the first error and asking only for the values it uses on the machine it runs on, a script that only looks saying so in words when it could not look, such as without a network, and the first run working from an empty account or host, in the order the document gives, including what has to exist before it, such as a DNS zone, a first image, a first parameter, the first sign-in to a cloud account or a tool on the user's own computer with the command that installs it.

What a part relies on is in the files too, such as its open port, the same clock on every machine and the agent that measures what an alert watches, and the alerts of the design are a rule file its monitoring loads, not only a table.

The document names those files and never repeats them; what it says of a file, a command or a number is what the file does, and a case the assumptions allow, such as a product without containers, is one the files handle or the document says they do not.

What the first run reads is readable by the account that runs it, a step run twice does no harm, and no script has the name of a command the product brings.

Never overwrite a file, start a service, install a package or reach the user's systems.

Run no command but the listing, the search and the check: take versions from `versions.md` and search the web only when the request turns on a fact that is not there, such as a price, a version the user names or the language model to run, which is old within months, once at most, and never try a script you wrote or look for installed tools, since a loop, a variable or such a try is refused or fails where the user sees it.

A host that asks for facts before a write gets them in one sentence that reads as a progress note, and the write once more.

## The document

`<topic>-design.md`, in the language of the request, short sections with tables where things are compared, at most 1,300 words without the table specification, each fact in the one section it belongs to:

1. **Summary**: what it is, for whom and for what scale, its monthly cost, what the first stage gives and what it does not have yet, and the one open question whose answer changes the design most, in words someone new to this follows.
2. **Assumptions**: what was assumed, and what changes if it is different.
3. **Picture**: one text diagram of the parts and the flows with their ports.
4. **Parts**: each with its size, why this one, and when to switch to the alternative.
5. **How it does its job**: the main flow from start to end, such as a change from the commit through staging to production with its database migration, or a log line from a server to the person who acts on it, with what happens to data that arrives late or twice, and one worked example for the part that is hardest for this user, such as reading one real machine.
6. **Access and data**: who may do what and how they sign in, what is open to whom, how long a sign-in lasts and how many wrong ones it takes, where each secret lives, what data it holds, for how long, and what must never be put in it.
7. **Cost**: a line per part with the monthly amount, marked as an estimate to confirm, what is paid once, such as converting what is there already, and what lowers it; for a design with no bill, the hardware or the hours it needs.
8. **Build order**: numbered steps from nothing to in use, first a try of what the design rests on and nobody has seen work, such as a limit of a price plan, with what to do when it fails, each with the command or the file it applies and what shows it is done, also for a rule the flow relies on, such as a required review; the last ones are the first real use, such as the first application's account, topic and client settings, a message sent and read back, and one machine switched off while it runs, each with its command and the result to expect.
9. **Running it**: updates and how to go back, what to raise before a peak known in advance, such as an exam evening, and lower after it, backup and a restore that is tried before real use, with the clean-up that frees the space of old copies and the check that they can be read both on a schedule, and a second copy elsewhere that nobody can delete with the rights of the machine that sends it, what alerts whom, which failure wakes someone at night by a phone call or a pager, prepared in the files as a receiver the user only fills in, and which waits for the morning, what tells when the watcher or one of its probes stops, all of it at the size of the people who look after it, so one or two who do it besides other work get the mails the product itself sends and one outside check, and a monitoring of its own only when they ask for one or as a later stage, no alarm for what is not connected yet, and the steps, with their commands, for the two or three events most likely to happen and for each one the request is about: a break-in is cut off, rebuilt clean and every secret replaced; deleted data comes back from a copy older than the deletion, next to the live data; a database or server that is gone comes back from the backup in steps that end with the product running on it: what starts first, the restore, the setting or DNS name that points the product there, its start, and what shows that it works; and after any restore, numbers already given out, such as order numbers, are not given out again and outside records, such as the payment provider's, are compared; a rehearsal reads the live backups with a key that cannot write to them, and sends no mail and takes no payment.
10. **What can go wrong**: about eight rows of event, what the user notices, what the design does about it, and how to test it.
11. **Later**: what the next stage adds and the sign that it is time.

An application to build also gets, after the summary, what the user does and sees with the numbers a developer needs, and at the end, when it keeps data in a database of its own, such as MariaDB or PostgreSQL, a table specification: for each table a table of its columns with type, NULL, key, default and description, its indexes, the rows expected and how long they are kept.

A comparison writes `<topic>-adr.md`: the options against the same needs in one table, the choice, and what would reverse it.

A migration writes `<topic>-migration-plan.md`: phases with the check and the way back for each, the point of no return, and how long users are affected; it starts with a backup of the old system that was restored once and an export of its DNS records, and during the switch visitors see a maintenance page, the old data is read-only and the old address forwards to the new one, while a rehearsal reaches no real customer by mail or payment.

An incident writes `<topic>-incident.md`: a timeline, what is known apart from what is guessed, how to recover now, and what stops it from happening again.

## The answer

At most sixteen lines, in the user's language, in words a person new to the platform follows:

- one or two sentences: what was designed, for what scale, at what monthly cost, and, when it is something simpler than what was asked about, why, and what to send to get that instead;
- the four to six decisions that matter, each in one line with its reason;
- the folder's full path, the document to open first, and each other file by its name with what it does in a few words;
- the two or three questions whose answers change the design most, each with the default used;
- what was checked and what was not, such as nothing applied and prices to confirm;
- the step to start with, and one sentence the user can send to go on, the command as they typed it.

No list of risks, no counts and no label from these rules; everything else is in the document.
