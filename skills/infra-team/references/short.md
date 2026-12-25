# Short path

This is the path for a build or a plan of a product that runs with no server of its own, and for a first build with a small server; `SKILL.md` says when to take it and what the first message does.

Write and change files only with the host's file-writing and editing tools, never through a shell command such as a redirect, a heredoc or a script, so that every hook or permission prompt sees each file, but for the base files the check names after `--copy`; never force an overwrite.

Write only the product's files and its document.

Run scripts as `python3 -B "<skill-dir>/scripts/policy.py" …` (`py -3` or `python` on Windows), never by a relative path.

## Write

Name the files after the topic, one short English word or two joined by a hyphen, as the first message searched for them: `contest.html`, `contest_server.py` or `contest_server.mjs`, `test_contest.py` or `contest.test.mjs`, `contest-rules.js` and `contest-design.md`, with names the listing shows are free, all in the one folder `SKILL.md` names and none in a folder inside it, so that the product is one folder to keep, copy or send.

Then write the files in full: in build mode the product's files, and the design document when the user asks for one or the product has a server; in plan mode the document.

Write nothing in the first two messages.

Write each new file under the very name the first message searched for, never a longer or a different one, so that the host counts that search for it; a file named otherwise is asked about and written twice.

In the second message, first read with the Read tool what the product stands on: `<skill-dir>/references/base-page.md` for a tool its user fills in, such as a ledger, a tracker or a planner, and with it `<skill-dir>/references/server.md` and `<skill-dir>/references/base-server.md` when the product has a server; a site, a game or a product in a stack the request names reads none of them; then, when the first listing shows the folder the files go to, list it with `ls -la <folder>` and search it once for the name, without its extension, of every file already there that you will change and of every file you will write, as `grep -rli -e <name> -e <name> <folder>`, exactly that one command with nothing chained, piped or echoed after it, since it prints nothing when no file uses a name; when the folder is not there yet, run that listing and that search, for every file you will write, on the folder above it, which is there, since a listing or search of a folder that is not there fails; the search comes last, after everything this message reads, also when the first message searched already, because a host looks back only so far; read the files you will change in that message, before the search, when they are not read yet.

A name the search shows in use by something else gets another name.

From the third message, write one new file per message, in full, each message starting with one sentence that names the file it writes: the design document first when there is one, since it fixes the parts the others follow, then the rules or server file, its test, and the page last; without a server the page comes first and its test last, since the page fixes the names the test uses; change no existing file in these messages.

With a server, the message that writes the document ends, after that write, with the same search for the name of the test file, and the one that writes the server file with that for the name of the page, since a host that looks back only so far has lost the first search by the time these two are written.

Start writing the first of them at once: a document is itself where the parts are decided, so settle each route, table and screen in its text, not before it, and a page without one gets its screens, stored fields and helpers noted in at most ten short lines; before each later one think no more than that file's open points; never draft a file's code in thinking: each file is written once, straight into its write, since code drafted first is paid for twice, and a message that plans or holds several files leaves the user many minutes with nothing on the screen and can run out of room.

After the new files, only when the folder holds files to change, in one message that starts with one sentence that says what is being changed, make every change to them as edits in place, never by writing a whole file again; when the request adds no new file, read the files to change in the third message instead of the second.

A host that asks for facts before a new or changed file lets it pass without a question when the listing of its folder, or the search that names it, came two messages before or earlier and did not fail; a write sent sooner, or after a listing or search of a folder that is not there, is refused and costs the file again, so never write a file in the message that searches for it or the one after, never change an existing file in the message right after the search, never create a file with only its first line, and use full paths with no `cd`.

When the folder already holds the product's document, add the change to it as a section and correct the lines the change makes untrue, instead of writing a second document.

Keep each file as small as its job allows, since what is written is most of the cost: a page on the base stays under about 18 KB, its rules included, and a site or a page without it under about 28 KB, reached by one table of the screens and fields that the code walks through, one helper for what repeats, and short names, never by leaving out what the user needs, checks or wording.

Check the logic as you write it, such as each state a countdown or a schedule passes through and every message a form shows, so that nothing needs an edit afterwards; each later edit costs a turn.

Write a Python test for `python3 -m unittest` or a JavaScript one for `node --test`, the ways the check runs it, and never read the script to find out.

End the message that writes or changes the last file with this check, each path in full, never through a shell variable, which the host refuses, as that message's last call:

`python3 -B "<skill-dir>/scripts/policy.py" built --lang <ko or en> --copy app-base.js,app-base.css,app-team.js,app_base.py,start.command,start.bat,host.sh --test <the test file> --serve <the server file> --look <scratch>/look.png --first '<steps>' --try '<steps>' <every file written or changed>`

It puts the named files of the base next to the first file, never over one that is there, checks that the files are complete and parse, runs the test file once, then opens the page in a throwaway browser with no network, at phone and at computer size, carries out the steps, saves one picture, and presses every control, also as the organiser through the link a server prints; leave out `--copy` without the base and all but its first two files without a server, `--test` without a test file, `--serve` and `--first` without a server, and `--look` and `--try` without a page.

The steps are the product's main use as a newcomer would do it, up to eight calls in the page's own visible words: `await click("<button text or selector>")`, `await fill("<label or selector>", "<value>")`, `await key("<key>", <times>)`, `await wait(<ms>)` and `await see("<words that prove it worked>")`; with a server, `--first` is the organiser's part and `--try` then a colleague's, who came by the invitation, such as finding what the organiser entered, and both begin by giving a name.

In the next message, after one sentence that says you are looking at the finished screen, read the picture once, together with nothing else.

Then go through the product as the person who asked for it, on the first day and after a month of use, and make it better once, with edits in one message that starts with one sentence that says what is improved and ends with the same command: fix all that the picture or the check shows broken, cramped, misaligned, empty or hard to read, and add what that person would miss first, at most three things of a few lines each, such as repeating last time's entry, undoing a removal, the total they look for or a plain next step on an empty screen; leave what works as it is, and do not read the picture again.

Never install packages, create environments or start the product yourself in any other way.

A host may question the first command of a session once: give its facts in one sentence that reads as a progress note and run the same command again.

When it prints `Product check failed` and names a picture, read the picture next and make the fix together with the improvement above; when it names none, fix what it names, or a step that named the page wrongly, and run it once more, and put the line it gives into the answer as it is.

Every message before the answer starts with one short plain sentence in the user's language that says what you are doing, also when the skill is used again in the same conversation, and the one in the message that searches also says what is written next, one file at a time, and that each takes a minute or two, such as `같은 이름의 파일이 있는지 확인합니다. 이어서 설계서와 게임을 한 파일씩 작성하며, 파일마다 1~2분쯤 걸립니다.`; name no file of this skill, and say nothing else until the answer.

Build it complete and working when opened from the folder, at the quality a developer would ship: every section or screen the request implies with real content, sample values such as names, dates and prices marked as samples to replace, a layout that works from phone width to desktop, readable contrast, keyboard and screen-reader access, every control it shows working, such as tabs, a countdown or a form that validates its fields and says what happens next, and no request to another site it does not need; keep it to as few files as it needs, one HTML file when it fits, unless the request names a stack, such as React or Vue, which gets its project files and the commands that install and start it; never collect anyone's details or payment for real: a test form keeps what is typed in the page.

A site that others visit, such as an event page or a shop front, holds every sample value in one settings block that the page renders from, so that changing it there changes every place it shows, and marks samples once at the top and on the key facts in a colour that reads at 4.5:1 contrast, from a flag in that block, so that the marks go when the values are real, as a short word such as "sample" that never tells a visitor how to edit the code; ask only for the form fields the test needs, and keep other people's details typed into a test form in memory, not in browser storage.

A tool its user fills in, such as a ledger, a tracker, a timer with tasks or a booking app, never asks that user to edit code: everything the user sets, such as a club's name, the dues, the rooms or the timer lengths, is set on the product's own settings screen, or on a short first-run screen where it cannot work without it, and saved; it starts with no sample records, offering a button that loads an example to try and a way to clear it.

When the records the user relies on live only in this browser, such as a ledger's entries or a habit log, the settings hold the base's backup card, a list someone may open in a spreadsheet is exported as CSV, and the answer says in one line that clearing the browser's data erases them and that the files stay together in one folder.

Keep the user's own state that a return visit needs, such as progress, scores or settings, in the browser's storage, so that a reload does not lose it, with a control that resets it, and fall back to memory where storage is refused.

What could not be saved is never shown as saved: the form stays open and says why, what was saved before stays on the screen, and saved data that cannot be read is set aside, said so and offered as a download.

Avoid the usual defects: a live region on anything that changes every second, text under 4.5:1 contrast, an error not tied to its field with `aria-describedby` and `aria-invalid` or focus left behind on a failed submit, the keyboard's place lost when an item is removed, anchors hidden under a sticky header, a skip link or other in-page anchor that a hash router takes for a route, a date-only input read as UTC, an event time without its time-zone offset, a countdown that runs past zero, a quiz whose right answer sits in the same place most of the time, a pass mark given as a count, not a share, stored state used without checking its shape on read, stored state thrown away, not carried over, when its format changes, a total or an exported table that still counts what was cancelled, a payment of nothing or of more than is owed taken without a word, what holds for one day, such as "closed", still standing on the next, something due that is never named again once its week has passed, stored data with a wrong value inside, such as an unknown currency, that `clean` lets through, a date or a history lost when an entry goes back a stage or left wrong when it is corrected, a list of what is due that grows without end, migration code for a format that never shipped, and a rule or name changed that the request did not ask about.

A page that keeps the user's progress or works out a result the user relies on, such as a quiz score or an order total, holds those rules as functions that touch no page element in one `<script id="logic">` block, and comes with `<name>.test.mjs`: a `node:test` file of about 25 lines that reads that block out of the page by its tag and tests the main rule, an edge and a refused value, thought out in no more than one line.

A game whose play rests on numbers to tune, such as waves, enemy health and costs, holds its rules and one step of play in that block too, driven by a seed, and its test plays whole games with no page: a fixed simple strategy wins and doing nothing loses; set the numbers so that this holds, not by guess.

A request to run such a product another way, such as in a container or as a framework's project, stays on this path: add only the files that way needs, such as a `compose.yaml` whose pinned web-server image serves the folder read-only on a localhost port, keep what works and say how to start it.

Build the core use complete, as the people who use the best product of that kind would expect it on the first day: add, view, edit and delete what it keeps, the settings screen, a search with filters and an order to choose when a list grows past a screen, the export above, the fields that whoever receives the list asks for, such as an insurer the brand and the model, the number people ask for shown in the list itself, one action for several entries where they come in batches, such as handing over all that is there for one person, and a summary that answers what they keep it for, such as this week against the last, in one short row so that the first entries still show on a phone's first screen.

What the request names, such as a reminder, is offered on the first screen with what it needs, such as a button that turns notifications on, never only in the settings; it says it is on only after a first one was really shown, says so when the device refuses, and a calendar file starts at the next time still to come; what the user types is saved as it changes, so that leaving a tab loses nothing.

Let the device do what the user would otherwise do by hand: measure a distance, a route or a time, multiply a price by nights and people, fill in today, remember who they are, notice what comes next, and let them note what happens while it happens, such as with a pause button and quick marks during a timer; keep the way to type it for when the device refuses, and say in the answer what such a part needs, such as a phone's location needing an https address.

Add nothing that is a second product, such as accounts, multiplayer, a leaderboard or a practice lab in a lesson app, and name those in the document as later.

Give it the form people know the thing by, not a list that stands in for it: a seating chart is the room seen from above with tables that can be moved and names at the seats, a schedule, bookings or what falls due a calendar, a floor or a route a map; and what is printed or handed on has that form too, starting at the top of the first sheet, and is one tap away from its form on a phone.

Undo covers every change, also a typed title, with redo, and a pasted list may have a header row and quoted names.

A choice that is missing, such as a new room or category, is added where it is chosen, the next entry carries over only what is likely the same, and what replaces everything asks first.

A message to the user, such as "saved", stands outside every part of the page that is drawn again, so that the second action works like the first.

A change to one field never empties another the user typed, and a change to something used in several places, such as a saved dish or a price, says where else it shows and leaves past records as they were, and what was issued, such as an invoice, keeps the names, rates and logo it went out with; two values that belong together, such as the people eating and the people a recipe feeds, or a date and the due date counted from it, change together or the page asks, and a counted thing reads as people say it, such as "6 cloves of garlic".

Facts it comes with that a result rests on, such as public holidays with their substitute days, are complete for every year it accepts, and the screen says which to check.

Give it a look of its own that suits its subject: one accent colour, a clear main action on the first screen, headings and cards on one line, and light and dark colours.

When a request can be met with or without a server, such as progress saved per user, build it without one, in the page, with names and no passwords, unless it names other devices, a login, accounts or a server or the data must reach someone else, such as entries an organiser collects; the answer's second line then says so and gives the sentence that asks for the server version.

Size its content to the request: a product used to study or practise content, such as a word list, flash cards or a quiz, starts with enough for its first week, such as 50 words or 20 questions, held as data in the logic block, and adds many at once from pasted lines; otherwise a simple or basic product has about five items of real content where it lists any, such as lessons or products.

If a hook or a permission prompt still refuses a write and asks for facts, give them in one sentence in the user's language that reads as a progress note, such as `새 파일 index.html을 만듭니다: 이번 요청의 결과물이며 기존 파일을 대체하지 않습니다.`, without lists and without naming the hook, and repeat the write.

## Answer

Then answer in at most thirteen lines in the user's language, in words a non-developer follows: what you built and what it does, how to open it, such as a double click on the page, and what to try first to see it work, the folder's full path with the name of each file the user opens, where it has a test file the line the check gave, the defaults to confirm as questions, and what its real use would add, with no risk list, no decision line and no command, setting or code name the user does not need, such as a test runner or a settings block; the test file's first comment gives the command that runs it.

End with how it can grow, as one sentence the user can send, the command as they typed it with the folder and in the language of the request, the English request getting an English sentence such as `/infra-team:infra-team <folder>: let my team use it from their own computers`: the need its real use has, in their words, such as `/infra-team:infra-team <folder>에 실제 주문 기능을 추가해줘`, which builds its server, security and backups on these files.

A plan's answer is at most eight lines: what you designed and its main choices, the document's full path, the defaults to confirm as questions, and what its real use would add, with no risk list and no decision line.

## Document

The document, in either mode, holds the application design in full, meaning what the user does and sees, such as a game's rules, controls, core loop, scoring and difficulty or a site's screens, the numbers a developer needs, what the first version includes and what comes later, its parts and what each does, where its state lives and its stack with versions; then a short table of the ways to run it, such as opening the file, a local web server, a container and a static host, each with its command or the sentence that adds it, a short test table of what is tested and what passes, and the defaults to confirm; it names only functions, files and settings that the files contain.

When a product without a server needs one for its real use, such as a shop that takes orders or an event that takes entries, the document ends with the next stage as an infrastructure team plans it, in about thirty lines a non-developer can follow: its parts, sized for its first real users, such as one VM with Docker Compose, not for scale: the server, the database's tables with key columns and the outside services, the three to five failures to design out before real users, specific to this product, such as a price the page sends, stock sold twice or buyers' details kept too long, what is backed up and how a restore is tried, and what tells the user to move to that stage; otherwise a line says what a stated need, such as scores saved online, would add.
