# Changelog

All notable changes to infra-team are recorded here.

Verification evidence for each release is in [VERIFICATION.md](VERIFICATION.md).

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
