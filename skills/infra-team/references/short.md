# Short path

This is the path for a build or a plan of a product that runs with no server of its own; `SKILL.md` says when to take it and what the first message does.

## Write

Name the files after the topic, such as `contest.html` and `contest-design.md`, with names the listing shows are free, in that folder itself and never in a new subfolder, so nothing is overwritten.

Then write the files in full: in build mode the product's files, and the design document only when the user asks for one; in plan mode the document.

Write the smallest file alone in the next message, as its only call, and every other file together in the message after that, the largest last.

A host that asks for facts before a new file counts a listing of its folder only for a write that is the last call of its message, or two messages after the listing; any other write is refused and costs the file again.

Check the logic as you write it, such as each state a countdown or a schedule passes through and every message a form shows, so that nothing needs an edit afterwards; each later edit costs a turn.

Never install packages, create environments or start the product to try it: write it so that it runs the way the answer says, and leave running it to the user.

Build it complete and working when opened from the folder, at the quality a developer would ship: every section or screen the request implies with real content, sample values such as names, dates and prices marked as samples to replace, a layout that works from phone width to desktop, readable contrast, keyboard and screen-reader access, every control it shows working, such as tabs, a countdown or a form that validates its fields and says what happens next, and no request to another site it does not need; keep it to as few files as it needs, one HTML file when it fits, unless the request names a stack, such as React or Vue, which gets its project files and the commands that install and start it; never collect anyone's details or payment for real: a test form keeps what is typed in the page.

Hold every sample value in one settings block that the page renders from, so that changing it there changes every place it shows, and mark samples once at the top and on the key facts in a colour that reads at 4.5:1 contrast; ask only for the form fields the test needs, and keep other people's details typed into a test form in memory, not in browser storage.

Keep the user's own state that a return visit needs, such as progress, scores or settings, in the browser's storage, so that a reload does not lose it, with a control that resets it, and fall back to memory where storage is refused.

Avoid the usual defects: a live region on anything that changes every second, text under 4.5:1 contrast, an error not tied to its field with `aria-describedby` and `aria-invalid` or focus left behind on a failed submit, anchors hidden under a sticky header, a date-only input read as UTC, an event time without its time-zone offset, a countdown that runs past zero, and a quiz whose right answer sits in the same place most of the time.

A request to run such a product another way, such as in a container or as a framework's project, stays on this path: add only the files that way needs, such as a `compose.yaml` whose pinned web-server image serves the folder read-only on a localhost port, keep what works and say how to start it.

Add no feature the request does not state, such as accounts, multiplayer, a leaderboard or a second mode beside the core use, such as a practice lab in a lesson app: name those in the document as later.

Size it to the request: a simple or basic product is its core use done well, with about five items of real content where it lists any, such as lessons or products; every line you add is time the user waits.

If a hook or a permission prompt still refuses a write and asks for facts, give them in one sentence in the user's language that reads as a progress note, such as `새 파일 index.html을 만듭니다: 이번 요청의 결과물이며 기존 파일을 대체하지 않습니다.`, without lists and without naming the hook, and repeat the write.

## Answer

Then answer in at most twelve lines in the user's language: what you built and what it does, each file's full path, how to open it, the sample values to replace as questions, and what its real use would add, with no risk list and no decision line; say only what the files do, such as where a value is changed.

End with how it can grow, as two sentences the user can send, each the command as they typed it with the folder: the need its real use has, in their words, such as `/infra-team:infra-team <folder>에 실제 주문 기능을 추가해줘`, which builds its server, security and backups on these files, and another way to run it, such as `… <folder>의 shop.html을 Docker로 띄울 수 있게 해줘`.

A plan's answer is at most eight lines: what you designed and its main choices, the document's full path, the defaults to confirm as questions, and what its real use would add, with no risk list and no decision line.

## Document

The document, in either mode, holds the application design in full, meaning what the user does and sees, such as a game's rules, controls, core loop, scoring and difficulty or a site's screens, the numbers a developer needs, what the first version includes and what comes later, its parts and what each does, where its state lives and its stack with versions; then a short table of the ways to run it, such as opening the file, a local web server, a container and a static host, each with its command or the sentence that adds it, a short test table of what is tested and what passes, and the defaults to confirm.

When its real use needs a server, such as a shop that takes orders or an event that takes entries, the document ends with the next stage as an infrastructure team plans it, in about thirty lines a non-developer can follow: its parts, sized for its first real users, such as one VM with Docker Compose, not for scale: the server, the database's tables with key columns and the outside services, the three to five failures to design out before real users, specific to this product, such as a price the page sends, stock sold twice or buyers' details kept too long, what is backed up and how a restore is tried, and what tells the user to move to that stage; otherwise a line says what a stated need, such as scores saved online, would add.
