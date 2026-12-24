# Review path

This is the path for a design, a change or a configuration to inspect; `SKILL.md` says when to take it and what the first message does.

It takes two messages: the reading and the answer, which is the review itself, and it writes no file.

Only when the user asks for a corrected design, such as "고친 설계도 써줘", "fix the file" or a revised version, in this request or after a review, does a message between them write one, as the last section says; an audit the user calls `audit`, or a request for a threat model, writes its document the same way.

## Read it as four people

Read the design once as each of these, and note what goes wrong, with the line it rests on:

- **An outsider**: what can anyone on the internet, on the user's network or with one stolen password or key reach, and what does that open next; follow it to the end, such as from a login page to the database.
- **The operator**: what happens at an update, a full disk, a lost machine, an expired certificate, a wrong command and a person who leaves, who notices, and what is restored from where.
- **The people whose data it is and who use it**: what is collected and why, who can see it, how long copies live, what the law asks of whoever keeps it, such as consent, access records and deletion, and what a user meets on an ordinary day, such as an upload over a size limit, a mail that never arrives, a sign-up flooded by bots.
- **Whoever relies on its results**: where a number, a file or a message comes out wrong, old, empty or half done while everything looks fine, such as after a failed or repeated run, in parts read at different moments or in another time zone, and who receives it anyway.

Then hold the design against itself: what one line fixes against what another needs, such as three copies of a service on one fixed port, a daily job in the time zone of its server, or two people whom its sign-in cannot tell apart.

Then read it for what it does not say at all, such as open ports, sizes, versions still supported today, alerts, a restore that was tried and the everyday cases of its own business, such as an order that is cancelled or that no one place can fill.

A setting the design states is a fact to judge, not a detail to ask about; name a product's behaviour only as you know it to be for the version the design names, and say so when you are not sure.

Think in notes, not in sentences: settle each finding as its line, what happens and the fix with its value, and draft no answer and no document in thinking.

## The answer

The answer is the review: a person who reads only it knows what to do and can start today, in the user's language, in plain sentences, with no table except for a list of versions, no finding numbers from your notes and no severity words beyond the group a finding stands in.

1. **Verdict** first, in two or three sentences: whether it can be built or opened as it is, the worst that can happen and to whom, and whether its overall shape is right; for a validate, go or no-go and what is left before go.
2. **How it would really happen**: one chain in at most five short steps, each with its line, from an ordinary event to the damage, when the findings connect.
3. **The findings, grouped by when to fix them**, such as before anyone can reach it, before real use, and soon after: a bold title with the line, one or two sentences on what goes wrong, and the fix with its values.

   Put in the first group only what keeps it from starting or working at all, such as copies that wait for one disk, and what one ordinary event turns into a break-in, lost data or an outage, usually no more than a third of all; what the internet reaches and what runs untrusted code belong there.

   A fix in the first two groups that is a setting, a statement or a command stands there as the few lines to use, with the file they go in, and with the one check that shows it worked; a fix that is work to do, such as a new sign-in, gets the values a developer needs, such as lengths, limits and times.

   Merge findings with one fix, and stop at about fourteen.
4. **What it leaves out**: what the design does not say and has to, one line each with the value to put in.
5. **Right as it is**: two or three choices that look risky or modest and are right for this size, so that nobody changes them.
6. **Questions**, at most four, each with what the answer changes and what the review assumes until then; whether it already runs with real data is one of them when the design does not say.
7. One sentence that a person who will run the system confirms the fixes, since this review is automated, and the sentence that gets the corrected design: the command as the user typed it with `review`, the file's path and the words that ask for it, with what it gives, the whole design with every fix in place and the steps to apply them.

Keep it to what the reader acts on, about 900 words for a design of one or two pages: one block of lines per fix at most, each block for one file or object so that it can be pasted as it stands, and nothing said twice.

## Fixes

These hold for the answer and for a corrected design.

The fixes stand in an order that a system already running survives: what is open to anyone or already leaked, such as a public bucket or a password, is closed or replaced first, today if it is live; what a step could destroy is saved before it, such as a database file inside a container it recreates, a version change says how the existing data moves, no step uses what a later one makes, and nobody is locked out between two steps.

Write only syntax you are sure of for the version named, order rules so that they take effect, and write a placeholder for every secret and address.

Fix what is wrong at the size the design has: never add a part, such as a second server or a cluster, that no finding needs.

## The corrected design, when asked for

When it follows a review in this conversation, take the findings from there, and first list the design's folder with `ls -la <folder>` and search it with `grep -rli -e <design>-revised <folder>`.

After one sentence that says you are writing the corrected design, write `<design>-revised.md` next to the design as that message's only call; add `-2` when the listing shows the name taken, and never change the original.

It is the design as it should now be, in the design's own language, complete, so that someone can build from it without the original:

1. A change table: what changed, from what to what, and why in a few words.
2. The design itself, in its own order and wording: keep each line the findings do not touch exactly as it is, correct the others in place, and add what was missing where it belongs.
3. **How to apply it**: for each fix that is a setting, the lines to put in which file or the command to run, and one check that shows it worked with the result to expect.

An audit writes `<topic>-threat-model.md` instead: what is worth protecting, who can reach it across which boundary, each threat with what blocks it now and what to add, and the same section on how to apply it.

The answer then keeps the settings in the document and names them by what they do, gives the document's full path in place of the sentence that offers it, and ends with the sentence that has the next version reviewed, the command as the user typed it with `review` and that path; after a review in this conversation it is a few lines, and never the review again.
