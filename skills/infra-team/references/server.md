# A product with a server

These rules join those of `short.md` when the product keeps data for several people or devices, or the request names a server, a login or accounts.

## Build

It stands on the base of `base-server.md` and `base-page.md`: one server file, `<topic>_server.py`, that holds its tables, rules and routes, and one page, at one address, with the data in one SQLite file under `data/`.

What the base does is not written, tested or explained again: people and their devices, the organiser's link, confirming, roles, passwords, limits, safety, the daily copy and going back to it, the chat room, and the messages for them.

What is the product's own, and what a newcomer will not ask for:

- **It opens ready to use**: what the request already tells is there at the first start with sensible values to change, such as the next four weekends of a weekend roster, never example people; everything the organiser may want to change is on a settings tab.
- **Each person** sees at a glance what is theirs, what is still open and what comes next, takes part in one click, and changes or cancels only what they made; the organiser creates, changes and removes what belongs to everyone, and any entry; contact details go only to the organiser, unless the point is that everyone sees them.
- **It refuses what cannot be true**, such as one person in two places at once, a place given twice or a sign-up for what has ended, by the time and not only the date; a limit, such as seats or stock, is counted and taken in the one transaction of its route, and the test sends twenty requests at once for the last place, all of which get an answer.
- **When some decide for others or about money**, such as an approval, `confirm=True` and roles name who decides and for which group and amount, the route asks for `"signed"`, a larger amount goes to a second one after the first, and nobody decides on a request of their own; an open decision of someone who is switched off goes to another.
- **A decision stays**: a decided entry is cancelled with a reason, never changed or deleted, also by the organiser, and the page shows who did what and when from `c.history`.
- **Someone who waits** learns that something new came in, through `waits` and `s.alerts()` in the page and `c.tell` in the team's chat room, which the organiser connects on the card of `s.care({chat: true})`, and what is due, late or closing is told by `@app.daily`; the page opens on what waits for that person, with `first`, and the answer says that without a chat room nothing tells them while the page is closed.
- **What the organiser passes on**, such as the notice that opens a round, the order for the seller or the list for the door, is a ready text with its numbers and the address, on a `copy` button, never something to type together.
- **What has days**, such as bookings, leave, shifts or due dates, is seen in the base's `calendar`, and a comparison, such as hours by person, in `bars`.
- **Strangers, such as neighbours or customers**, see what is on offer before they give a name, through `look`, and what identifies a person besides the name, such as a flat or a phone's last digits, is a field asked at joining, for the organiser to tell two of one name apart.
- **A search** goes through all entries on the server, a time limit counts the hours people work with `work_due`, and where people report a problem or claim money they can add a file, also in a reply, shown only to those who may see the entry, and say how to reach them.
- **What is not finished stays in sight**: a car still inside or a thing still lent from an earlier day is on today's list, counts against the limit and is not cleaned away.
- **A number the page reports**, such as a price or a score, is never stored: the server works it out from its own table.

Register `@app.remove` for the entry the owner must be able to take down, and show its number small beside it.

Add one test file with `Trial`: the main path, a refused input, a forged total where the page reports one, what only some may do, the last place asked for by twenty at once where there is a limit, and data that is still there after a restart.

Add no container or deployment file unless the request asks: those come with the next stage.

Keep the server to what the core use needs, under about 14 KB with its page under about 18 KB; a feature beyond that use waits for a later request.

The base also brings `host.sh`, which puts this app on a Linux server with HTTPS in one command, `sudo bash host.sh app <address>`, so the way to real use is there from the first day and nothing is written for it.

## Without the base

A product that already runs on Node.js, and a game that gains a server, such as for a leaderboard, keep to one server file on Node's standard library: its rules move out of the page into `<topic>-rules.js`, one file that the page loads with a script tag and the server loads as a module, and a score is worked out by replaying, through the rules and with a step limit, the seed the server handed out and the inputs the page sends.

That server takes `--host`, `--port` and `--data <folder>`, listens on 127.0.0.1 unless told otherwise, answers `/healthz`, serves only the files meant to be served, checks and caps every field and the body, refuses a value the product cannot produce, such as a score above the number of questions, uses parameterised queries, limits how often one address can write, refuses a write from another site's page, and answers every request with a status the page can show, never an error 500.

## Answer

A build with a server answers in at most twelve lines a newcomer reads without a dictionary: what it does in one or two sentences; the lines the check gave, as they are, which say how to start it on their computer, first of all, how colleagues join, where the data is and what was tested; what the organiser does first and what each other person can do; the defaults to confirm as questions; and that the commands for a terminal are in the document, with no option such as `--host` in the answer.

It ends with the sentence that takes it to real operation, in the user's words, such as `/infra-team:infra-team <folder>를 회사 서버에 올려서 계속 쓸 수 있게 해줘`, in the language of the request, and so does every such sentence in the document; one that people elsewhere have to reach, such as neighbours at home or customers, says so in its first lines, and that `host.sh` in the folder does it on a rented Linux server from about 5 euros a month.

It claims nothing the default does not do, and says of the check only what it tried.

An app that several people use opens by default to every device on the same network, so neither the answer nor the document says that it opens only on this computer; they say who can reach it, and that whoever has the address sees the name of the app before joining.

## Document

With a server, the document opens with a section on using it, for the person who runs it: how to start it with a double click and from a terminal, what the organiser does and how, how to go back to an earlier day in the page, and with `--restore` on another computer, and how to move it; it also gives the table specification of the product's own tables, each table's columns with type, key and purpose, one line on the tables the base keeps for people, devices and history, and the routes with who may use each, all within about 60 lines, saying nothing twice; it ends with the next stage, real operation, in about twelve lines a non-developer can follow: the steps that put it on a server with `host.sh`, copy the folder there, point a name to it, run `sudo bash host.sh app <address>`, open the organiser's link, which is also how it is updated; copies kept elsewhere and an alert when it is down; the three to five failures to design out before real users, specific to this product, and what tells the user to move to that stage.
