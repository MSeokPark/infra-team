# Short path

This is the path for a build or a plan of a product that runs with no server of its own, and for a first build with a small server; `SKILL.md` says when to take it and what the first message does.

## Write

Name the files after the topic, one short English word or two joined by a hyphen, as the first message searched for them: `contest.html`, `contest_server.py` or `contest_server.mjs`, `test_contest.py` or `contest.test.mjs`, `contest-rules.js` and `contest-design.md`, with names the listing shows are free, in that folder itself and never in a new subfolder, so nothing is overwritten.

Then write the files in full: in build mode the product's files, and the design document when the user asks for one or the product has a server; in plan mode the document.

Write nothing in the first two messages.

Write each new file under the very name the first message searched for, never a longer or a different one, so that the host counts that search for it; a file named otherwise is asked about and written twice.

In the second message, when the first listing shows the folder the files go to, list it with `ls -la <folder>` and search it once for the name, without its extension, of every file already there that you will change and of every file you will write, as `grep -rli -e <name> -e <name> <folder>`, exactly that one command with nothing chained, piped or echoed after it, since it prints nothing when no file uses a name; when the folder is not there yet, list and search nothing, since a listing or search of a folder that is not there fails, and send the second message's sentence with a new listing of the folder above it; read the files you will change in that message, before the search, when they are not read yet.

A name the search shows in use by something else gets another name.

From the third message, write one new file per message, in full, each message starting with one sentence that names the file it writes: the design document first when there is one, since it fixes the parts the others follow, then the rules or server file, its test, and the page last; change no existing file in these messages.

Before the first of them, note the parts, such as the routes, the tables and the page's screens, in at most ten short lines, then start writing at once, and before each later one think no more than that file's open points; never draft a file's code in thinking: each file is written once, straight into its write, since code drafted first is paid for twice, and a message that plans or holds several files leaves the user many minutes with nothing on the screen and can run out of room.

After the new files, only when the folder holds files to change, in one message that starts with one sentence that says what is being changed, make every change to them as edits in place, never by writing a whole file again; when the request adds no new file, read the files to change in the third message instead of the second.

A host that asks for facts before a new or changed file lets it pass without a question when the listing of its folder, or the search that names it, came two messages before or earlier and did not fail; a write sent sooner, or after a listing or search of a folder that is not there, is refused and costs the file again, so never write in a message that lists or searches, never change an existing file in the message right after the search, never create a file with only its first line, and use full paths with no `cd`.

When the folder already holds the product's document, add the change to it as a section and correct the lines the change makes untrue, instead of writing a second document.

Keep each file as small as its job allows, since what is written is most of the cost: a page of a tool or a site stays under about 32 KB and a server under about 34 KB, reached by one helper for what repeats, such as building an element, a dialog, a list row or a checked field, by one table of the screens, fields and routes that the code walks through, and by short names, never by leaving out what the user needs, checks or wording.

Check the logic as you write it, such as each state a countdown or a schedule passes through and every message a form shows, so that nothing needs an edit afterwards; each later edit costs a turn.

Write a Python test for `python3 -m unittest` or a JavaScript one for `node --test`, the ways the check runs it, and never read the script to find out.

End the message that writes or changes the last file with this check, each path in full, never through a shell variable, which the host refuses, as that message's last call:

`python3 -B "<skill-dir>/scripts/policy.py" built --lang <ko or en> --test <the test file> --serve <the server file> --look <scratch>/look.png --try '<steps>' <every file written or changed>`

It checks that the files are complete and parse, runs the test file once, then opens the page in a throwaway browser with no network, at phone and at computer size, carries out the steps, saves one picture, and presses every control, also as the organiser through the link a server prints; leave out `--test` without a test file, `--serve` without a server, and `--look` and `--try` without a page.

The steps are the product's main use as a newcomer would do it, up to eight calls in the page's own visible words: `await click("<button text or selector>")`, `await fill("<label or selector>", "<value>")`, `await key("<key>", <times>)`, `await wait(<ms>)` and `await see("<words that prove it worked>")`; with a server, `printed` is what it printed at its start, such as the organiser's key.

In the next message, after one sentence that says you are looking at the finished screen, read the picture once, together with nothing else.

Then go through the product as the person who asked for it, on the first day and after a month of use, and make it better once, with edits in one message that starts with one sentence that says what is improved and ends with the same command: fix all that the picture or the check shows broken, cramped, misaligned, empty or hard to read, and add what that person would miss first, at most three things of a few lines each, such as repeating last time's entry, undoing a removal, the total they look for or a plain next step on an empty screen; leave what works as it is, and do not read the picture again.

Never install packages, create environments or start the product yourself in any other way.

A host may question the first command of a session once: give its facts in one sentence that reads as a progress note and run the same command again.

When it prints `Product check failed`, fix what it names, or a step that named the page wrongly, and run it once more, and put the line it gives into the answer as it is.

Every message before the answer starts with one short plain sentence in the user's language that says what you are doing, also when the skill is used again in the same conversation, and the one in the message that searches also says what is written next, one file at a time, and that each takes a minute or two, such as `같은 이름의 파일이 있는지 확인합니다. 이어서 설계서와 게임을 한 파일씩 작성하며, 파일마다 1~2분쯤 걸립니다.`; name no file of this skill, and say nothing else until the answer.

Build it complete and working when opened from the folder, at the quality a developer would ship: every section or screen the request implies with real content, sample values such as names, dates and prices marked as samples to replace, a layout that works from phone width to desktop, readable contrast, keyboard and screen-reader access, every control it shows working, such as tabs, a countdown or a form that validates its fields and says what happens next, and no request to another site it does not need; keep it to as few files as it needs, one HTML file when it fits, unless the request names a stack, such as React or Vue, which gets its project files and the commands that install and start it; never collect anyone's details or payment for real: a test form keeps what is typed in the page.

A site that others visit, such as an event page or a shop front, holds every sample value in one settings block that the page renders from, so that changing it there changes every place it shows, and marks samples once at the top and on the key facts in a colour that reads at 4.5:1 contrast, from a flag in that block, so that the marks go when the values are real, as a short word such as "sample" that never tells a visitor how to edit the code; ask only for the form fields the test needs, and keep other people's details typed into a test form in memory, not in browser storage.

A tool its user fills in, such as a ledger, a tracker, a timer with tasks or a booking app, never asks that user to edit code: everything the user sets, such as a club's name, the dues, the rooms or the timer lengths, is set on the product's own settings screen, or on a short first-run screen where it cannot work without it, and saved; it starts with no sample records, offering a button that loads an example to try and a way to clear it.

When the records the user relies on live only in this browser, such as a ledger's entries or a habit log, the product exports them to a backup file and imports that file back after checking it, exports a table as CSV where the records are a list someone may open in a spreadsheet, and the answer says in one line that clearing the browser's data erases them.

Keep the user's own state that a return visit needs, such as progress, scores or settings, in the browser's storage, so that a reload does not lose it, with a control that resets it, and fall back to memory where storage is refused.

Avoid the usual defects: a live region on anything that changes every second, text under 4.5:1 contrast, an error not tied to its field with `aria-describedby` and `aria-invalid` or focus left behind on a failed submit, anchors hidden under a sticky header, a skip link or other in-page anchor that a hash router takes for a route, a date-only input read as UTC, an event time without its time-zone offset, a countdown that runs past zero, a quiz whose right answer sits in the same place most of the time, a pass mark given as a count, not a share, stored state used without checking its shape on read, stored state thrown away, not carried over, when its format changes, migration code for a format that never shipped, and a rule or name changed that the request did not ask about.

A page that keeps the user's progress or works out a result the user relies on, such as a quiz score or an order total, holds those rules as functions that touch no page element in one `<script id="logic">` block, and comes with `<name>.test.mjs`: a `node:test` file of about 40 lines that reads that block out of the page by its tag and tests the main rule, an edge and a refused value.

A game whose play rests on numbers to tune, such as waves, enemy health and costs, holds its rules and one step of play in that block too, driven by a seed, and its test plays whole games with no page: a fixed simple strategy wins and doing nothing loses; set the numbers so that this holds, not by guess.

A request to run such a product another way, such as in a container or as a framework's project, stays on this path: add only the files that way needs, such as a `compose.yaml` whose pinned web-server image serves the folder read-only on a localhost port, keep what works and say how to start it.

Build the core use complete, as the people who use the best product of that kind would expect it on the first day: add, view, edit and delete what it keeps, the settings screen, a search or filter when a list grows past a screen, the export above, and a summary that answers what they keep it for, such as this week against the last.

What the request names, such as a reminder, is offered on the first screen with what it needs, such as a button that turns notifications on, never only in the settings; it says it is on only after a first one was really shown, says so when the device refuses, and a calendar file starts at the next time still to come; what the user types is saved as it changes, so that leaving a tab loses nothing.

Let the device do what the user would otherwise do by hand: measure a distance, a route or a time, multiply a price by nights and people, fill in today, remember who they are, notice what comes next, and let them note what happens while it happens, such as with a pause button and quick marks during a timer; keep the way to type it for when the device refuses, and say in the answer what such a part needs, such as a phone's location needing an https address.

Add nothing that is a second product, such as accounts, multiplayer, a leaderboard or a practice lab in a lesson app, and name those in the document as later.

Give it the form people know the thing by, not a list that stands in for it: a seating chart is the room seen from above with tables that can be moved and names at the seats, a schedule a calendar, a floor or a route a map; and what is printed or handed on has that form too, starting at the top of the first sheet.

Undo covers every change, also a typed title, with redo, and a pasted list may have a header row and quoted names.

A change to one field never empties another the user typed, and a change to something used in several places, such as a saved dish or a price, says where else it shows and leaves past records as they were; two numbers that belong together, such as the people eating and the people a recipe feeds, change together or the page asks.

Facts it comes with that a result rests on, such as public holidays with their substitute days, are complete for every year it accepts, and the screen says which to check.

Give it a look of its own that suits its subject: one accent colour, a clear main action on the first screen, headings and cards on one line, and light and dark colours.

When a request can be met with or without a server, such as progress saved per user, build it without one, in the page, with names and no passwords, unless it names other devices, a login, accounts or a server or the data must reach someone else, such as entries an organiser collects; the answer's second line then says so and gives the sentence that asks for the server version.

Size its content to the request: a product used to study or practise content, such as a word list, flash cards or a quiz, starts with enough for its first week, such as 50 words or 20 questions, held as data in the logic block, and adds many at once from pasted lines; otherwise a simple or basic product has about five items of real content where it lists any, such as lessons or products.

If a hook or a permission prompt still refuses a write and asks for facts, give them in one sentence in the user's language that reads as a progress note, such as `새 파일 index.html을 만듭니다: 이번 요청의 결과물이며 기존 파일을 대체하지 않습니다.`, without lists and without naming the hook, and repeat the write.

## A server

When a game gains a server, such as for a leaderboard, move its rules out of the page into `<topic>-rules.js`, one file that the page loads with a script tag and the Node.js server loads as a module, so that both play by the same rules and nothing is copied.

When the product keeps data for its users, build its server with it, the smallest that does the job on the user's own computer with one command and nothing to install: one server file on the standard library of Python or Node.js, whichever the product already uses, that serves the page and the API at one address, keeps the data in one SQLite file under `data/` and listens on 127.0.0.1 unless its host setting says otherwise.

Its command takes `--host`, `--port` and `--data <folder>`, the last for the folder the database lives in.

When the request says the product is shared, such as by a team, an office, a club or colleagues, it works for all of them from the first start:

- It listens on the office network unless `--host 127.0.0.1` keeps it to this computer, and prints the address for this computer and the one colleagues open, with this computer's own network address, which the server finds itself, such as the local address of a UDP socket connected to a public address with nothing sent; a link the page offers to share is built from the address the server reports, never from 127.0.0.1 or localhost.
- Whoever starts it is its organiser: the first start makes a long random key, keeps only its hash, and prints it once as a link that opens the page as the organiser, with a command that makes a new one; the organiser creates, changes and removes what belongs to everyone and any entry, in the page, and sees contact details, and others see neither, unless the point is that everyone adds such things, such as a board or a poll.
- Everyone else gives a name once, which the page remembers, then takes part in one click, sees at a glance what is theirs and what is still open, and changes or cancels only what they made, through a secret the page keeps and the server stores only as a hash; a second device joins with a one-time code from the first or from the organiser, and the first keeps working.
- When some decide for others or about money, such as an approval, a typed name is not enough: a new name counts only after the organiser confirms it with one click, the organiser names those who decide and for which group and amount, a larger amount goes to a second one after the first, each of them signs in with a password set through a one-time link, and nobody decides on a request of their own.
- A decision stays: a decided entry is cancelled with a reason, never changed or deleted, also by the organiser, and the page shows who did what and when, the organiser's own changes included, under the name each organiser gave when first opening the link, never only as "admin"; someone who leaves is switched off and their open decisions go to another.
- It opens ready to use: what the request already tells is there at the first start with sensible values to change, such as the next four weekends of a weekend roster, never example people.
- It refuses what cannot be true, such as one person in two places at once, a place given twice or a sign-up for what has ended, by the time and not only the date; a limit, such as seats or stock, is counted and taken in one write transaction (`BEGIN IMMEDIATE`), and the test sends twenty requests at once for the last place, all of which get an answer (in Python, `request_queue_size = 128` on the server class).
- What is not finished stays in sight: a car still inside or a thing still lent from an earlier day is on today's list, counts against the limit and is not cleaned away.

Build its safety in, since a newcomer will not ask for it: check and cap every field and the request body on the server, use parameterised queries, show what people typed as text and never as markup, limit how often one address can write, counting only writes it accepts, and how often a login fails for one account, so that an office behind one address is never locked out together, refuse a value the product cannot produce, such as a score above the number of questions, never store a total the page reports, such as a score or a price, but work it out on the server, a game's score by replaying, through the rules and with a step limit, the seed it handed out and the inputs the page sends, and an order's total from its own price table, answer 400 and never a dropped connection to a body it cannot parse or store, time out a request that stalls, keep a password only as a salted scrypt hash and a login in an HttpOnly, SameSite cookie, with Secure when its `--https` option says that a proxy serves it over HTTPS, refuse a write sent from another site's page, keep what one person did before a login out of another person's account and leave none of an account's data in the browser after a logout or a lost session, serve only the files meant to be served, answer `/healthz`, and log no secret.

Answer every request with a status the page can show, also a name with broken characters or a path with a double slash, never with an error 500.

Add one test file that the runtime's own test runner runs with one command, on a temporary database, and that starts the real server on a free port of 127.0.0.1 and stops it within a minute: the page and `/healthz` answer, the main path, a refused input, a forged total where the page reports one, and data that is still there after a restart; and two commands of the server file, one that copies the database safely while it runs and one that removes an item by its id, which the page shows small beside each item, since the owner must be able to take down what others post, also without the page.

Add no container or deployment file unless the request asks: those come with the next stage.

Keep the server to what the core use and its safety need; a feature beyond that use waits for a later request.

## Answer

Then answer in at most thirteen lines in the user's language, in words a non-developer follows: what you built and what it does, each file's full path, how to open it and what to try first to see it work, where it has a test file the line the check gave, the defaults to confirm as questions, and what its real use would add, with no risk list, no decision line and no command, setting or code name the user does not need, such as a test runner or a settings block; the test file's first comment gives the command that runs it.

End with how it can grow, as one sentence the user can send, the command as they typed it with the folder and in the language of the request, the English request getting an English sentence such as `/infra-team:infra-team <folder>: let my team use it from their own computers`: the need its real use has, in their words, such as `/infra-team:infra-team <folder>에 실제 주문 기능을 추가해줘`, which builds its server, security and backups on these files.

A build with a server answers in at most fourteen lines: what it does, each file's full path, the command that starts it alone in a `bash` block and the address to open as plain text, where its data is kept and that it stays after a restart, the line the check gave, and the defaults to confirm as questions; a shared product says instead that the start prints the organiser's link and the address to send to colleagues, what each can do, and that anyone on that network can open it, with the option that keeps it to this computer; it ends with the sentence that takes it to real operation, in the user's words, such as `/infra-team:infra-team <folder>를 회사 서버에 올려서 계속 쓸 수 있게 해줘`, in the language of the request, and so does every such sentence in the document, which the team traces and checks and which adds HTTPS, the deployment files, backups kept elsewhere and monitoring.

It claims nothing the default does not do, such as use from another device while it listens on this computer only.

A plan's answer is at most eight lines: what you designed and its main choices, the document's full path, the defaults to confirm as questions, and what its real use would add, with no risk list and no decision line.

## Document

The document, in either mode, holds the application design in full, meaning what the user does and sees, such as a game's rules, controls, core loop, scoring and difficulty or a site's screens, the numbers a developer needs, what the first version includes and what comes later, its parts and what each does, where its state lives and its stack with versions; then a short table of the ways to run it, such as opening the file, a local web server, a container and a static host, each with its command or the sentence that adds it, a short test table of what is tested and what passes, and the defaults to confirm; it names only functions, files and settings that the files contain.

With a server, the document opens with a section on using it, for the person who runs it: how to start it, what the organiser does and how, how to back up, restore and move it; it also gives the table specification, each table's columns with type, key and purpose, the API's routes and the safety built in, all within about 80 lines, saying nothing twice; it ends with the next stage, real operation, as an infrastructure team plans it, in about twelve lines a non-developer can follow: what is added, such as HTTPS in front, Docker Compose, backups kept off the machine and an alert when it is down, the three to five failures to design out before real users, specific to this product, and what tells the user to move to that stage.

When a product without a server needs one for its real use, such as a shop that takes orders or an event that takes entries, the document ends with the next stage as an infrastructure team plans it, in about thirty lines a non-developer can follow: its parts, sized for its first real users, such as one VM with Docker Compose, not for scale: the server, the database's tables with key columns and the outside services, the three to five failures to design out before real users, specific to this product, such as a price the page sends, stock sold twice or buyers' details kept too long, what is backed up and how a restore is tried, and what tells the user to move to that stage; otherwise a line says what a stated need, such as scores saved online, would add.
