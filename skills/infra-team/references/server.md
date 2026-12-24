# A product with a server

These rules join those of `short.md` when the product keeps data for several people or devices, or the request names a server, a login or accounts.

## Build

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
- Someone who waits for it learns that something new came in, at least by a count in the tab's title and a notification of the browser once they allow it, and the answer says what tells them when the page is closed.
- A search goes through all entries on the server, a time limit counts the hours people work, and where people report a problem or claim money they can add a picture, kept with a cap on size and type and shown only to those who may see the entry.
- What is not finished stays in sight: a car still inside or a thing still lent from an earlier day is on today's list, counts against the limit and is not cleaned away.

Build its safety in, since a newcomer will not ask for it: check and cap every field and the request body on the server, use parameterised queries, show what people typed as text and never as markup, limit how often one address can write, counting only writes it accepts, and how often a login fails for one account, so that an office behind one address is never locked out together, refuse a value the product cannot produce, such as a score above the number of questions, never store a total the page reports, such as a score or a price, but work it out on the server, a game's score by replaying, through the rules and with a step limit, the seed it handed out and the inputs the page sends, and an order's total from its own price table, answer 400 and never a dropped connection to a body it cannot parse or store, time out a request that stalls, keep a password only as a salted scrypt hash and a login in an HttpOnly, SameSite cookie, with Secure when its `--https` option says that a proxy serves it over HTTPS, refuse a write sent from another site's page, keep what one person did before a login out of another person's account and leave none of an account's data in the browser after a logout or a lost session, serve only the files meant to be served, answer `/healthz`, and log no secret.

Answer every request with a status the page can show, also a name with broken characters or a path with a double slash, never with an error 500.

Add one test file that the runtime's own test runner runs with one command, on a temporary database, and that starts the real server on a free port of 127.0.0.1 and stops it within a minute: the page and `/healthz` answer, the main path, a refused input, a forged total where the page reports one, and data that is still there after a restart; and two commands of the server file, one that copies the database safely while it runs and one that removes an item by its id, which the page shows small beside each item, since the owner must be able to take down what others post, also without the page.

Add no container or deployment file unless the request asks: those come with the next stage.

Keep the server to what the core use and its safety need; a feature beyond that use waits for a later request.

## Answer

A build with a server answers in at most fourteen lines: what it does, each file's full path, the command that starts it alone in a `bash` block and the address to open as plain text, where its data is kept, as the folder the server prints at its start, and that it stays after a restart, the line the check gave, and the defaults to confirm as questions; a shared product says instead that the start prints the organiser's link and the address to send to colleagues, what each can do, and that anyone on that network can open it, with the option that keeps it to this computer; it ends with the sentence that takes it to real operation, in the user's words, such as `/infra-team:infra-team <folder>를 회사 서버에 올려서 계속 쓸 수 있게 해줘`, in the language of the request, and so does every such sentence in the document, which the team traces and checks and which adds HTTPS, the deployment files, backups kept elsewhere and monitoring.

It claims nothing the default does not do, such as use from another device while it listens on this computer only.

## Document

With a server, the document opens with a section on using it, for the person who runs it: how to start it, what the organiser does and how, how to back up, restore and move it; it also gives the table specification, each table's columns with type, key and purpose, the API's routes and the safety built in, all within about 80 lines, saying nothing twice; it ends with the next stage, real operation, as an infrastructure team plans it, in about twelve lines a non-developer can follow: what is added, such as HTTPS in front, Docker Compose, backups kept off the machine and an alert when it is down, the three to five failures to design out before real users, specific to this product, and what tells the user to move to that stage.
