# Review path

This is the path for a design, a change or a configuration to inspect; `SKILL.md` says when to take it and what the first message does.

It takes three messages: the reading, one file with every fix in place, and a short answer.

What a fix needs is written out once, in that file, and named in the answer in a few words: the user gets something to use, not a list of work.

Write and change files only with the host's file-writing and editing tools, never through a shell command such as a redirect, a heredoc or a script, so that every hook or permission prompt sees each file; never force an overwrite.

Write only your document.

## Read it as four people

Read the design once as each of these, and note what goes wrong, with the line it rests on:

- **An outsider**: what can anyone on the internet, on the user's network or with one stolen password or key reach, and what does that open next; follow it to the end, such as from a login page to the database.
- **The operator**: what happens at an update, a full disk, a lost machine, an expired certificate, a wrong command and a person who leaves, who notices, and what is restored from where.
- **The people whose data it is and who use it**: what is collected and why, who can see it, how long copies live, what the law asks of whoever keeps it, such as consent, access records and deletion, or of what it works out, such as overtime and holiday hours in a pay system, and what a user meets on an ordinary day, such as an upload over a size limit, a mail that never arrives, a sign-up flooded by bots.
- **Whoever relies on its results**: where a number, a file or a message comes out wrong, old, empty or half done while everything looks fine, such as after a failed or repeated run, in parts read at different moments or in another time zone, and who receives it anyway.

Then hold the design against itself: what one line fixes against what another needs, such as three copies of a service on one fixed port, a daily job in the time zone of its server, or two people whom its sign-in cannot tell apart; a rule the file adds that closes something, such as a firewall, leaves open what the file itself needs; and what a configuration names but the folder lacks, such as a mounted folder, or holds but nothing refers to, such as a cache no program is told of, is said.

Then read it for what it does not say at all, such as open ports, sizes, versions still supported today, alerts, a restore that was tried and the everyday cases of its own business, such as an order that is cancelled or that no one place can fill, another way the same stock or seat is given out, such as a box office or the phone, and whether a ready-made service would do the job.

A setting the design states is a fact to judge, not a detail to ask about; name a product's behaviour only as you know it to be for the version the design names, and say so when you are not sure.

Then follow one item, such as a sale, an order or a message, through a day, also by the way round that people take when something fails, such as a paper ticket whose order arrives after all, and look where two parts meet in time: jobs with different periods, a reader during a rewrite, a file that is half there, a number already old when it is used, an answer that nobody gives at night; and follow each account to the rights it has.

Note each finding in thinking as its line number and three or four words, nothing more, then write the file at once and settle each value there; draft neither the file nor the answer in thinking, since what is thought out first is paid for twice.

## The file

After one sentence that says you are writing the corrected version, write `<name>-revised` with the original's extension next to the original, as that message's only call; add `-2` when the listing shows the name taken, and never change the original.

Only when the user asks for the answer alone, write no file and give each fix in one line under its finding.

**A configuration**, such as manifests, a compose file or Terraform, comes back as the whole file, ready to use in place of the original: every fix applied, what was missing added, such as a disk, a secret's reference, probes, requests, an account without root, a graceful stop, a time limit that suits long connections or a network policy, and what is sound left exactly as it was.

It stays under twice the original's length, in the shortest form the format allows: a comment of at most eight words at each change that says why, one rule where one covers several parts, and nothing optional; a value only the user knows is a placeholder that is easy to search for, and one left unfilled stops the run before it changes anything.

Whatever a fix brings gets all it needs in the steps, such as a new account its own sign-in to a private image registry; a version is called fixed only when its name cannot move, as with a digest or a commit; and a message about failures covers every job, also one that stops the next from starting.

Check that file by reading it: start no program, container or search for one to test it, since one that is missing or asks for approval shows the user an error, and say in the answer that it was not run and which command tests it.

The comment at the top, at most twelve lines, holds what must exist first, such as an ingress controller or a storage class, the commands that create the secrets and the order to apply it, also when the original already runs: what cannot be changed in place, such as a volume's access mode, gets a new name and a copy, and restored data belongs to the new account.

**A design in words** comes back as the design to build from, in its language, in its own order, at most twice as long as the original and never over 700 words: lines the findings do not touch stay as they are, the others are corrected in place and marked `(변경)` or `(changed)`, what was missing stands where it belongs marked `(추가)` or `(new)`, each with its values, and a setting, a statement or a command that is easy to get wrong stands in a short block.

It ends with at most six steps, each one line with its check, that build it, or that bring a system there which the design or the user says is running already; in the latter nobody reads from a place that is no longer written, those who already hold something, such as a sold ticket, are served all the while, it opens again only after everything of the answer's first group is fixed, and the last names the way back, never to what was open to anyone.

A payment or an order with two steps says what happens when the second comes late, twice or never, such as an approval after the order was cancelled.

A backup shows the command that copies it to the other place and says who deletes old copies there, and data that nobody can type in again, such as a day of corrections or orders, is kept up to the minute, not once a day.

An audit writes `<topic>-threat-model.md` instead: what is worth protecting, who can reach it across which boundary, each threat with what blocks it now and what to add, and the steps to apply it.

## The answer

It starts with the verdict, with no sentence before it: at most 400 words, in the user's language, in plain sentences, with no table, no settings and no severity words:

1. **Verdict**, in two or three sentences: whether it can be built or opened as it is, the worst that would really happen, from which ordinary event and to whom; for a validate, go or no-go and what is left before go.
2. **What was wrong and is fixed in the file**, one full sentence each that a reader follows without the original beside them: the line, the cause, when it shows, what it does to whom, with the number it gives for the worst ones, and the fix in a few words, such as "Line 19: every import empties the table, so a run with no new file shows everything as sold out; it now fills a second table and swaps them", one problem in each; what depends on something you cannot see, such as the application's code, is said as "if"; whatever the file fixes is named here, nothing is fixed in silence, so hold the answer against the marks in the file before you send it; in three groups: before it starts or anyone can reach it, before real use, soon after, with the greatest harm first in each, so that what the verdict calls the worst is also the first line, and at most twelve lines in all, what is small and alike standing together in the last line of its group; the first group holds what keeps it from starting or working at all and what one ordinary event turns into a break-in, lost data or an outage.
3. **Right as it is**: one line, and one more when a managed or ready-made service would take most of this work away, with what it means for them.
4. The file's full path, what to fill in, what has to be bought or set up first and what each addition costs a month as an estimate, what to do first, today if it already runs, such as a backup now and a look through what already ran for misuse, and that the person who will run the system confirms it, since this review is automated and nothing was applied.
5. **Questions**, at most three, each with what the file assumes until then and what would break if that is wrong, such as an endless redirect, first what a fix rests on, such as stores with a fixed address, a program inside the user's own image or the time zone of times already stored.

## Fixes

The fixes stand in an order that a system already running survives: what is open to anyone or already leaked, such as a public bucket or a password, is closed or replaced first, today if it is live; what a step could destroy is saved before it, such as a database file inside a container it recreates, a version change says how the existing data moves, no step uses what a later one makes, and nobody is locked out between two steps, such as by a password changed for all at once or a remote access closed before its replacement works.

Write only syntax you are sure of for the version named, which is still right when it runs twice, such as a payment notice sent again, order rules so that they take effect, and write a placeholder for every secret and address.

What another company or program reads from the system comes to it as a file, an API or a copy, not through a database port open to it; where it can read nothing else, through a private connection with an account that reads only those tables.

A number you chose for them, such as a limit or a time to cancel, is marked as a default to confirm, and a right or an owner is given to the folders that need it, never down a tree that holds the data of another program.

What cannot be taken back once it is live, such as an HSTS header with `preload` that binds every subdomain, is named in the answer also when the original has it, and what the fixes change, such as the monthly cost, is changed in the file's own lines too.

What the design has on purpose, such as a fingerprint reader against clocking in for a colleague, is made safe or asked about, never dropped as if it had no reason, and a right is called narrow only when the file names each thing it covers.

Fix what is wrong at the size the design has: never add a part, such as a second server or a cluster, that no finding needs.
