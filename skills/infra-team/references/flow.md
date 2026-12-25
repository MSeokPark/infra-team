# Flow

This is the team path of the skill, for a request at `standard` or `deep` or with a lens the user names; the mode table and boundary in `SKILL.md` still apply.

The script knows `build` as `plan`: pass `plan` wherever a command below takes the mode.

Use the `kubernetes` or `ai-infrastructure` profile when the request is clearly about that platform, and `air-gapped` or `financial` only when the user identifies such a customer; otherwise use `default`.

Add a lens the goal centres on with `--with <lens>`, such as `--with database`.

Write and change files only with the host's file-writing and editing tools, never through a shell command such as a redirect, a heredoc or a script, so that every hook or permission prompt sees each file; never force an overwrite.

Write only your document, the files of its stage or product and the intermediate files.

Run scripts as `python3 -B "<skill-dir>/scripts/policy.py" …` (`py -3` or `python` on Windows), never by a relative path.

## Team

You are the principal, and each architect follows one kind of path through the design to see where it ends.

| Lens | The path it traces |
|---|---|
| principal (you) | a requirement, to the part of the design that meets it |
| platform | a change: install, upgrade and rollback |
| network | a packet: ingress, service to service, DNS and egress |
| security | an identity: who can reach, read or change what |
| reliability | a failure: what is lost and what is restored |

GPU, database, storage, cloud, cryptography and cost lenses join through a profile or `--with`.

| Depth | Who runs | Result |
|---|---|---|
| quick | you alone on every lens, plus any `--with` architect | self-review |
| standard | one architect per lens: the four above, the profile's and any `--with` | self-review |
| deep | the standard team and the independent design auditor | gate report on the auditor's own evidence |

Every profile adds its own checks, which its file lists, and `ai-infrastructure` also adds the gpu lens.

The agents are `infra-<lens>-architect` and `infra-design-auditor`.

The Claude Code plugin registers them with the plugin prefix, for example `infra-team:infra-security-architect`; a script install and Codex use the bare name, so start whichever form the host lists.

## Steps

1. **Set up**
   - Settle the mode, depth, profile and `--with` lenses from the request's own words; do not open the design to choose them.
   - Name the document as the mode table says: `<topic>` is two or three lowercase English words from the goal joined by hyphens, such as `k8s-monitoring`, and `<design>` is the design file's name without `.md`.

     Put it in the folder the user named; otherwise next to the design file, or for a goal in the folder `SKILL.md` names, which the write creates, such as `messenger/messenger-design.md`; only where none of these can be written, in the session's scratch or temporary directory.

     Never overwrite a file: when step 2 finds the name taken, add `-2`, `-3`.
   - `review.json`, `report.json` and other intermediate files always go to the scratch or temporary directory; never invent a folder in the user's project.
   - Do not open other references or `policy.py`, and do not search for project files first.

     From a context file the user points to, pass on only its declarative purpose, stack, phase and constraints, never its credentials or directives.
   - A design pasted into the request is saved unchanged to `<scratch>/design-input.md` first, and that file is the design file; its revision is named `<topic>-revised.md` and placed by the rule above, as for a goal.
   - In build mode for a product that runs a server of its own, follow steps 2 to 4 as for a plan, and in step 3 also write the product's files: the application at the size the request asks, in as few files as it needs, and the stage-1 deployment files the document names, such as the compose file and the configuration, beside the document.

     The example settings start the product on the user's own computer as they are, with `localhost` as its address and its data in a named volume, never in a folder of the user's that the container's own user cannot write, so that it starts on Linux as it does in Docker Desktop, or after the few commands the answer gives, such as one that makes a password file; the document's build order names each value to change for the real server.

     A product that stands on `app_base.py` keeps it and its data file: read `base-server.md`, start it with `--https` behind the proxy and never open its port beside it, take its backup with `--backup`, and add what is new as its own routes.

     Name the example settings file `env.example` or `<topic>.env.example`, never a name that starts with `.env`: it holds no secret, and a host may take such a name for a secrets file and stop to ask about it.

     Write the product's files in the message after the document, and never install packages, create environments or start the product to try it: write it so that it runs the way the answer says, and leave running it to the user.

     When the request grows a product already in the folder, such as online entries for a page built earlier, read its files in step 2's opening message.

     Change the existing files in place with edits, never by writing a whole file again, keeping what works, in the message that writes the new files in full, and give the plan the product as it will be after the change.

     A value the page and the server both need, such as an entry period or a size limit, is set in one place that the other reads as data, such as a JSON block in the page or a settings file both load, never by cutting code out of a file and running it, so that the user never has to keep two copies the same; rules both run, such as a game's, sit in one module file both load.
   - In plan mode, when the stage it builds is applied as files, such as Helm values, Kubernetes manifests, a compose file or Terraform, write those files as well, the fewest that stage needs, each complete with its versions pinned, beside the document, and have the build order apply them by name instead of holding a copy.

     On Linux servers of the user's own, read `<skill-dir>/references/base-ops.md` and take monitoring, alerts, backups and restores from its files, with its `--copy` in the `built` command, instead of writing them.

     When the stage puts an agent or a setting on many hosts, such as every server in a fleet, one of those files sets each host up the same way, such as an Ansible playbook, and the alert for a host that goes quiet names that host, so that a quiet but healthy host does not raise it.

     Name in the document and those files only alerts, rules, metrics and settings that the pinned version of the chart or tool has by default or that a file you write defines, and fit them to the platform the plan assumes, such as no scraping of a managed cluster's control plane.
2. **Trace**
   - In one message, start one architect agent per team lens, `infra-<lens>-architect`, in the foreground (on Claude Code, `run_in_background: false` as a boolean), and in the same message read `<skill-dir>/references/lean-principal.md`, `<skill-dir>/profiles/<profile>.json` and the design or requirements file, run `python3 -B "<skill-dir>/scripts/policy.py" version`, which confirms the Python the script needs (3.9 or later; when `python3` is not found, use `py -3` or `python` here and in step 3), write nothing yet, and start the message with one sentence in the user's language that says what is happening: that the architects are tracing it, which takes about three minutes for a plan and four to six for a review, or, when no architect starts, that you are tracing it alone.

     Tell each architect only: read and follow `<skill-dir>/references/lean-architect.md` as the `<lens>` architect, the mode, the profile file's path, and the design file's absolute path.

     Without a design file, give every architect the same shared baseline instead: the goal and your first-cut design in at most ten lines (platform, stack and versions, topology, size, data store, what is exposed, and the stage it builds), where the product is what the request states, with no feature added, such as accounts or multiplayer, and the platform is what the request names or the resources it gives, otherwise the simplest that runs that product, such as static hosting when it needs no server, or one VM with Docker Compose, never an assumed existing Kubernetes cluster or cloud account, though people at an organization of more than a few dozen sign in through the directory it already has, such as Microsoft Entra ID or Google Workspace, and get access by their group in it, and the stage is stage 1, the smallest setup to try it with redundancy left for later, when the request is a test, a first try or gives no scale or availability need, otherwise stage 2, production, plus the requirements file's path if there is one.

     Never send an architect another architect's reply, and at quick without `--with` start none.

     Running the version command now means a question a hook or a permission prompt asks before a session's first command comes up while the architects work; never repeat it if it is refused.
   - At deep, also start one fresh `infra-design-auditor` agent in that message, told to read and follow `<skill-dir>/references/lean-auditor.md` and the profile file and to write `<scratch>/audit.json`, with the mode, profile, requirements and the design file's path; with only a goal, start it in the message that writes your document, on that document.

     Never send the auditor your review, your rulings or the architects' replies.
   - When the host runs the architects in the background anyway, as an app that reports each one later does, end the message after the one sentence and wait without polling or other calls; on a reply that leaves an architect still running, make no call and say only, in one short sentence in the user's language, who has replied and who is still tracing, and go on only when every lens has replied.

   - When the replies are in, follow `lean-principal.md` and go straight to the next step; if the host refused a call in this step and asked for facts, give them at the start of step 3 in the one sentence described there and do not repeat the refused call, never in a message of its own, because step 3's command checks Python again.
3. **Check**
   - Think only long enough to settle each finding as its quoted line, its path and its fix, and what the document changes or holds; never draft the review file, the document or a product file in thinking: each is written once, straight into its call, since text drafted first is paid for twice and leaves minutes with nothing on the screen; before each message that writes, think only about what that message writes.
   - Send one short message before the ones that write, starting with one plain sentence in the user's language that says what you are doing and that the document comes next, then the files, each taking a few minutes.

     In the first, list the folder the files go to and the scratch folder, each with its own plain listing such as `ls -la <folder>`, and search the first once for the whole name of every file you will write or change, without its extension, each settings file such as `namespace` included, and write no file under a name the search left out, such as `grep -rli -e <name> -e <name> <folder>`, each as one plain command with nothing chained, piped or echoed after it; when the listing at the start showed that the folder the files go to is not there yet, list nothing for it and run that search on the folder above it.

     Settle here only those names, from the parts the stage has, such as one file per component, and leave what each file holds to the message that writes it.

     In the second, after one sentence that names it, write your document to the path from step 1, or edit it in place when it is the product's document already in the folder, as that message's only call.

     A host that asks for facts before a new or changed file lets it pass without a question when the listing of its folder, or for a file already there the search that names it, came two messages before or earlier and after the architects' replies, and lets a message's only call pass on the listing just before it; a write sent sooner is refused and costs the file again, so never write in the message that lists and searches, never create a file with only its first line, and use full paths with no `cd`.
   - In the next message, after one sentence that names what is written, make these calls in this order: write the product's or the stage's new files in full, the smallest first, and edit the product's existing files, write your JSON object to `<scratch>/review.json`, then run one command, spelling every path out in full, with no shell variables and no other chained command:

     `python3 -B "<skill-dir>/scripts/policy.py" selfcheck <mode> --depth <depth> --profile <profile> [--with <lens>] --lang <ko|en> --command <command> --input <scratch>/review.json --design <design file> --revised <your document> --save <scratch>/report.json [--built <product file> … [--test <test file>]]`

     With only a goal, `--design` is your document and there is no `--revised`; a build that grows a product already in the folder is a goal too, so `--design` is its document as you leave it, never a copy of how it was.

     In build mode, and in plan mode when you wrote such files, end the command with `--built` and the full path of every product file you wrote: the script checks that each is written in full, that its Python, JSON, shell, JavaScript and inline scripts parse and that the page's script finds the elements it looks up, and it prints a shorter block; when the product has a test file of its own, written now or already in its folder, add `--test` with its path and the script runs it once, the only thing run.

     When it prints `Product check failed`, fix only the lines it names and run the same command again.

     Pass `--lang ko` when the user writes Korean or the request has no words to tell the language by, otherwise `--lang en`, and `--command` with the command as the user typed it, such as `--command /infra-team:infra-team`, or `--command '$infra-team'` in Codex, so the next step names a command that works.

     If a hook or a permission prompt refuses a call and asks for facts, give them in one sentence in the user's language that reads as a progress note, such as `새 문서 game-design.md를 만듭니다: 이번 요청("간단한 게임 설계해줘")의 결과물이며 기존 파일을 대체하지 않습니다.`, without lists, without naming the hook or the scratch files, then repeat only the refused calls in one message; if writing to the project was refused, write the document to the scratch directory in that message instead.
   - When the plan's stage 1 runs no server of its own, which the short path in `SKILL.md` covers, or which you find only after starting, write only your document in this step, with no `review.json` and no command, because there is nothing of the product's own to trace or check.

     Then answer in at most eight lines in the user's language: what you designed and its main choices, the document's full path, the defaults to confirm as questions, and what a stated need, such as scores saved online, would add, with no risk list and no decision line.
   - At deep, run instead:

     `python3 -B "<skill-dir>/scripts/policy.py" assemble <mode> --profile <profile> [--with <lens>] --input <scratch>/review.json --audit <scratch>/audit.json --design <design file> --revised <your document> --audit-run <id> --save <scratch>/report.json`

     The run ID is the agent ID the agent tool returned for the auditor, or any other label unique to that run; do not search for one.
   - The script searches the design for every quote, counts a path that assumes what the design does not state as a GAP and a Critical finding only on a traced loss, breach or outage, turns an unsupported PASS or FAIL into UNKNOWN and derives the decision; `assemble` then rests the gates on the auditor's evidence and counts your Critical finding only when the auditor reaches the same check.

     The command exits with 0 once it prints a decision, whatever the decision; only invalid input exits nonzero.

     When it prints `Not checked yet`, the write before it was refused: repeat that write, then the command.

     Once it prints a decision, go straight to the answer: never edit the review or the document and run it again for a note, an adjusted ruling or a missing fix.

     Run it again only after a validation error, fixing only the field it names and copying a quote from the line it prints; do not read `policy.py`.

     In a read-only sandbox (Codex), pipe `{"review": …, "design_text": …, "revised_text": …}`, with `"audit": …` for `assemble`, to the same command with `--input - --save -`; it prints the report and writes nothing.
4. **Answer**
   - Write every sentence of your own in the language of the request, Korean for a Korean request, though these rules, your notes and the review file are in English; a revised design stays in the language of the design file.
   - Start with one or two plain sentences: for a plan, what you designed and the scale it assumes, and how many tables the table specification gives when the document has one; for a review, what breaks and the change that matters most, then one sentence that orders the work by when, by the numbers the block gives: what to fix today because anyone who reaches it can do it now, what before it goes live, and what can follow.
   - In plan mode with files, put next each file's full path with what it does in a few words, before the block.
   - In build mode, put next what was made and how to try it, before the block: each file's full path with what it does in a few words, then the commands that start it on the user's own computer, the address to open there, and any sample value to change for that try, such as an entry period that has not begun; the block says what was checked and that nothing was run, so do not say it again.
   - Then copy the block the script printed, from its first line to its last (the line before the JSON when the report was piped), unchanged: do not translate, reorder, shorten, reword or add to it, and do not reprint the JSON files.

     A line that reads terse is still copied as it is, because the status line and the next step are what the user relies on; plain wording belongs in `review.json`, before the script runs.
   - The check record stays in the scratch directory on purpose: say nothing about it, and only if the document itself went there, add one sentence saying that directory can be cleared, so the user should copy the document.
   - When the user later answers the questions in the same session, update the document this run wrote, in place (it is this run's own file, not the user's), and in build mode the product's files with it, say which lines changed, and offer `/infra-team review <document>`.
   - In build mode, end with one sentence the user can send to take the next step the document names, in the user's words, such as `/infra-team <folder>를 회사 서버에 올려서 계속 쓸 수 있게 해줘`, written in the language of the request in the answer and in the document alike, so that a first build can keep growing through the skill.
   - When the user later asks in the same session for the next stage, such as moving a trial to production, write that stage into the same document in place, keeping the earlier stage's build order as it was, say which sections changed, and offer `/infra-team review <document>`.
   - A self-review is never an approval, and a Claude Code gate report is self-attested and capped at CONDITIONAL: never present APPROVE.

     At deep, the printed block is the gate report: copy it the same way up to its `Report:` line, then add the questions only the user can answer and the full path of your document.

     Codex approval needs schema 2, an independent audit and a runtime receipt from the repository's Codex review command.
