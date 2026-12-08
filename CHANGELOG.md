# Changelog

All notable changes to infra-team are recorded here.

Verification evidence for each release is in [VERIFICATION.md](VERIFICATION.md).

## 1.4.2 (2026-12-08)

- `SKILL.md` now passes the absolute paths of the reference files to every delegated agent.

  In a live plugin run the auditor could not find the gate definitions and first ruled on its own criteria, because plugin agents do not know the skill directory.

- `run_eval.py --install plugin` runs the scenarios through the plugin with `--plugin-dir`, using the bare `/infra-team` command.

- `check_cli_discovery.py claude-plugin` confirms in CI that the plugin loads its skill and every agent before sign-in.

## 1.4.1 (2026-12-08)

- infra-team is released under the [MIT License](LICENSE), and both plugin manifests declare `"license": "MIT"`.

- The READMEs follow the layout of the ECC dev-team skill: what the plugin is, when to use it and when not to, the team, the workflow, the output format, install, usage and its relationship to dev-team and council.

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

  `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` follow the same layout as other marketplace plugins such as ECC.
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

## 1.0.0

- First release with 12 native roles per platform, 7 modes, 3 depths, 5 profiles and the G01–G10 gates.
