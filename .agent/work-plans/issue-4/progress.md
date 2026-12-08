---
issue: 4
---

# Issue #4 — Automate PNG export and check SVG author, copyright and licence metadata

## Issue Review
**Status**: complete
**When**: 2026-12-08 12:00 -05:00
**By**: Claude Code Agent (claude-sonnet-5-5)

**Issue**: #4

### Scope Assessment

**Well-scoped?** Yes, with a caveat. Export and metadata checking is one coherent piece, but with the backfill of 16 SVGs and a hook it may be better as two PRs: (1) export script plus metadata check, (2) backfill. The caveat is that the Open list must be answered first.
**Right repo?** Yes. It is project-specific tooling for this drawings repo.
**Serves**: none written down. The project has no goals or design document (`project_setting.sh doc ... goals` is unset), so no flag. In plain terms it serves keeping each drawing's PNG and licence/authorship metadata trustworthy.
**Design picture?** No change. There is no design document; the README is the only description and will need the author-file section.
**Dependencies**: none identified. Blocked only by owner answers below.

### Principle Alignment

| Principle | Status | Notes |
|---|---|---|
| Enforce what matters, as simply as possible | Watch | A pre-commit hook is not versioned by git, so a fresh clone or worktree has no hook until something installs it. Decide how it gets installed (a script, or the `pre-commit` framework) or the check silently never runs. A CI-only metadata check is the reliable backstop. |
| Enforce what matters, as simply as possible | Watch | "Hook refuses a commit that includes author.toml" is a second guard on top of the gitignore. Reasonable since `git add -f` bypasses ignore, but keep it a single path test. |
| Only what's needed | Watch | Contributor field, interactive prompt for the author file and README (c) change are each optional extras; the issue already leans later or leaves them open. Keep them out of the first PR unless decided. |
| A change includes its consequences | Watch | Regenerating or re-exporting PNGs and the README (c) line are consequences of the export and metadata work; the Open list already covers them. |
| Leave a trail | OK | Decisions and open questions are recorded in the issue body. |

### ADR Applicability

| ADR | Triggered | Notes |
|---|---|---|
| ADR-0004 / ADR-0005 (enforcement hierarchy, layering) | Yes | Local hook plus CI is the layered pattern they describe; matches the "both" lean. |
| Others | No | Nothing else in the workspace ADRs applies to a drawings repo. |

### Consequences

- README needs the author file description and fields, and how to install the hook.
- `.gitignore` needs the author file entry.
- `inkscape:export-filename` in the SVGs is deliberately ignored, so no change to the SVGs is needed for that.

### Recommendations

- Open items that block planning: **Where it runs** (decides whether the checker must work without Inkscape and how it is installed), **PNG freshness** (fingerprint versus re-render decides the export script's output format and the CI check), **DPI** (decides the export command line), and **Backfill** (decides whether the script must be able to insert a metadata block, not only check).
- Open items that do not block planning and can be parked: **Missing author file** prompt (start with stop-with-instructions), **Existing PNGs** (default keep), **Contributor field**, **README (c) line**.
- Resolve the non-blocking items with the lean stated in the issue unless the owner objects, so planning can start once the four blockers are answered.
- Note that the metadata date rule (year of first commit) depends on full git history; the CI check needs a non-shallow checkout.

### Actions
- [ ] Open items that block planning: **Where it runs** (decides whether the checker must work without Inkscape and how it is installed), **PNG freshness** (fingerprint versus re-render decides the export script's output format and the CI check), **DPI** (decides the export command line), and **Backfill** (decides whether the script must be able to insert a metadata block, not only check).
- [ ] Open items that do not block planning and can be parked: **Missing author file** prompt (start with stop-with-instructions), **Existing PNGs** (default keep), **Contributor field**, **README (c) line**.
- [ ] Resolve the non-blocking items with the lean stated in the issue unless the owner objects, so planning can start once the four blockers are answered.
- [ ] Note that the metadata date rule (year of first commit) depends on full git history; the CI check needs a non-shallow checkout.

## Checkpoint
**Status**: complete
**When**: 2026-12-08 10:06 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: issue-actions
**Decision**: proceed

Owner's answers to the four items the Issue Review marked as blocking planning:

- Q1 Where it runs: "Pre-commit only" (no CI workflow).
- Q2 PNG freshness: "Fingerprint" (SVG fingerprint written into the PNG's metadata at export).
- Q3 DPI: "300 DPI everywhere".
- Q4 Backfill: "Script inserts it" (the fill script adds the metadata block to all 16 existing SVGs; the owner types the titles in Inkscape).

Parked with the issue's leaning, shown to the owner in the same dialog with no objection: the hook stops with instructions when the author file is missing (no interactive prompt yet); existing PNGs are kept as exported; no contributor field yet; the README © line changes later.

Consequence for the plan: with no CI, nothing checks a commit made without the hook installed; the Issue Review's non-shallow-checkout note for CI no longer applies.

## Plan Authored
**Status**: complete
**When**: 2026-12-08 10:08 -05:00
**By**: Claude Code Agent (claude-sonnet-5-5)
**Plan**: `.agent/work-plans/issue-4/plan.md` at `1d79f6d`

One stdlib Python script (fill, export, check) plus a versioned plain git pre-commit hook. The PNG carries a tEXt fingerprint of the SVG minus its metadata, so backfill does not force re-exports. An old unfingerprinted PNG passes only while its SVG's drawing is unchanged from HEAD. Four open questions for the owner (Q1-Q4).

## Plan Review
**Status**: complete
**When**: 2026-12-08 10:10 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: needs-work

**Issue**: #4 — Automate PNG export and check SVG author, copyright and licence metadata
**Plan**: `.agent/work-plans/issue-4/plan.md` at `1d79f6d`
**Branch**: `feature/issue-4`

### Evaluation

| Dimension | Verdict | Notes |
|---|---|---|
| Scope | Good | 4 new files, 3 edits, plus a separate 16-SVG metadata-only backfill commit. Right size for one branch or two PRs. |
| Issue alignment | Needs work | Every "Decided" item and every parked item is covered. Serves: "Project has no goals or design document: none. In plain terms, it keeps each drawing's PNG and its authorship and licence metadata trustworthy." (checked: `project_setting.sh doc ... goals/design` both unset; not flagged). But the reasoning behind the fingerprint, and Q1, Q2 and Q4 as put to the owner, rest on a premise that does not hold (findings 1 and 2). |
| File targeting | Good | Files are right. The workspace's `test=none` setting is a consequence held outside this repo (finding 4). |
| Consequences | Needs work | `satellite.svg` needs a PNG in the backfill commit itself, not "when next changed" (finding 2). |
| Principle alignment | Good | Stdlib only, one hook, check never rewrites; tests planned for each check rule; prior art (Inkscape CLI, the pre-commit framework) looked at and taken or rejected with reasons; design picture: none, stated. |
| ADR compliance | Good | ADR-0004/0005: local hook only, no CI, is the owner's recorded decision; the plan notes it in the README. Nothing else applies. |
| ROS conventions | N/A | Drawings repo, no ROS code. |

### Findings

1. **[Issue alignment / Consequences] Major: an Inkscape save changes the fingerprint, so typing a title forces a re-export.** Step 4 removes `<metadata>` so that "a title typed later does not change the picture". Checked here: `ben_top.svg` round-tripped through Inkscape 1.2.2 (headless `--export-type=svg`) changes bytes outside `<metadata>`: the `xmlns:*` declarations are reordered, `sodipodi:namedview` gains `inkscape:showpageshadow`, `inkscape:pagecheckerboard` and `inkscape:deskcolor`, and `sodipodi:docname` changes. The metadata-stripped sha256 went from `052c28dd6783` to `6149f4e57cab`. A real GUI save will also rewrite `inkscape:version` and the namedview zoom, centre and window position. So once the owner types the 16 titles in Inkscape (Q1's recommended order), every one of the 15 unfingerprinted PNGs fails step 5's "drawing unchanged since HEAD" rule and must be re-exported at 300 DPI. Every later open-and-save in Inkscape, even with no drawing change, also asks for a re-export. The unit test "fingerprint ignores metadata edits" would pass against a hand-edited fixture while the real workflow fails. Q2 asks the owner to choose "exclude metadata so the old PNGs need no re-export" over a whole-file hash. As written, that saves re-exports only if the backfill and titles go in without Inkscape touching the file, which contradicts the issue's decided "the author types titles in Inkscape". Open questions for the owner, not a prescription: accept that typing titles re-exports all 15, in which case the exclusion buys little over a whole-file hash; or widen what the fingerprint ignores (Inkscape view state, version, namespace order), which means a canonical-XML fingerprint, not a byte one; or have the titles filled outside Inkscape. Q1 and Q2 should be put to the owner again with this stated.
2. **[Consequences] Moderate: `satellite.svg` fails the backfill commit.** Q4 says `satellite.svg` "will fail the check once it is next changed". The backfill (step 7) changes it, so with the hook installed the backfill commit fails on a missing `satellite.png`, whatever happens with the titles. Step 7's claim that the backfill needs no export is true for 15 files, not 16. Q4 should be re-asked as: is `satellite.png` exported in the backfill commit, or is `satellite.svg` left out of the backfill?
3. **[Issue alignment] Minor: `fill` must treat the self-closing empty form as empty.** `nautilus.svg` already has `<dc:title />`, and an Inkscape 1.2.2 save turns every `<dc:title></dc:title>` into `<dc:title />`. Fill and check should treat `<x/>`, `<x></x>` and whitespace-only content as empty for every field. Add a fixture for each form to the step 8 tests.
4. **[Consequences] Minor: the workspace setting `test=none` goes stale.** `projects.d/marine_robotics_drawings` records `build=none` and `test=none`, and `.agents/README.md` quotes that. The plan adds a test command (`python3 -m unittest discover -s tests`) and updates the agent guide but not the setting. The setting lives in the workspace repo, so it is a follow-up there (`project_setting.sh set marine_robotics_drawings test=...`), listed in the plan's Consequences table.
5. **[Issue alignment] Minor: the licence check only tests presence.** Step 5 fails when the licence is "missing or empty". The issue fixes CC BY-SA 4.0 as repo policy, so a different licence URL would pass. Either the check compares the `rdf:resource` with the constant, or the plan says why presence is enough.
6. **[Issue alignment] Nit: the rights wording and the year.** `rights` comes from the author file and is the same for every drawing, while `dc:date` is per file. If the owner's rights wording contains a year, every drawing gets that year. The README section on the author file should say whether the rights wording carries a year.
7. **[File targeting] Nit: test plumbing.** `tests/test_drawings.py` has to import `scripts/drawings.py`, which is not a package (sys.path or importlib), and the temporary git repos need a committer identity of their own so they do not depend on the environment. Small, but the plan names the test command, so it should work from a clean shell.
8. **[Approach] Nit: wording in step 5.** "`<name>.png` is not also in the commit's tree (staged or already in HEAD) and is missing" reads as a double condition. The intent seems to be "the PNG is not in the index". Also say that the PNG, like the SVG, is read from the index (`git show :<name>.png`), and that a PNG staged alone is not compared with its committed SVG (a known gap; fine if stated).

Checked and fine: `git rev-parse --git-common-dir` returns a path relative to the cwd (`../.git` from a subdirectory of the main clone), so `Path(...).resolve()` is right if the subprocess shares Python's cwd. A relative `core.hooksPath` resolves per worktree (git 2.43). No non-sample hooks exist in `.git/hooks` that `core.hooksPath` would silently disable. Python 3.12 has `tomllib`. Inkscape 1.2.2 is installed. The repository is not shallow. All 16 SVGs already declare `dc`, `cc` and `rdf`.

### Summary

The plan covers every decision on the issue with a small stdlib design and good tests. Its central rule, a fingerprint that ignores metadata so the old PNGs survive, does not hold once Inkscape saves a file, and Inkscape is how the issue says titles get typed. Q1, Q2 and Q4 need to go back to the owner with that and the `satellite.svg` timing stated before implementation.

### Recommended Actions

- [ ] Restate Q2 and Q1 to the owner with finding 1's evidence: typing titles in Inkscape changes the metadata-stripped fingerprint, so it re-exports all 15 PNGs unless the fingerprint ignores more, or titles are typed outside Inkscape.
- [ ] Restate Q4: `satellite.svg` blocks the backfill commit itself; export `satellite.png` in that commit, or leave the file out of the backfill.
- [ ] Treat self-closing and whitespace-only fields as empty in fill and check, with tests.
- [ ] Add the workspace `test=` setting update to the Consequences table as a follow-up in the workspace repo.
- [ ] Decide whether the check compares the licence URL with the repo constant.
- [ ] README: say whether the rights wording carries a year.
- [ ] Tests: state how `drawings.py` is imported and give the temporary repos their own git identity.
- [ ] Rewrite step 5's PNG presence rule plainly, and say that PNGs are read from the index.

## Checkpoint
**Status**: complete
**When**: 2026-12-08 11:19 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: plan
**Decision**: revise

Owner's answers at the plan checkpoint (Plan Review verdict needs-work, at plan 1d79f6d):

- Q1, on Plan Review F1 (an Inkscape save changes the metadata-stripped fingerprint): "Titles via the script". The owner gives the 16 titles to the fill command (e.g. as a list), so the backfill never goes through Inkscape and the old PNGs keep their fingerprint-less state unchanged. Later edits in Inkscape re-export normally. Keep the metadata-stripped byte fingerprint; no canonical-XML fingerprint.
- Q2, hook behaviour: "Export, then stop". The pre-commit hook re-exports the PNGs for staged drawings with headless Inkscape (no window), then stops the commit so the owner sees and stages them. It never stages files itself. (The plan had a check-only hook.)
- Q3, backfill: "Agent runs it in this PR". The owner creates author.toml and supplies the 16 titles; the agent runs fill, exports satellite.png in the same commit (Plan Review F2), and commits the backfill as a separate reviewable commit in this PR. The agent never creates or edits author.toml.
- Q4, plan details, all approved: (a) a plain git hook installed by a script, not the pre-commit framework; (b) edit the agent guide .agents/README.md to describe the new scripts; (c) fold in the review's minor findings F3 (self-closing and whitespace-only elements count as empty), F5 (licence must be exactly the CC BY-SA 4.0 URL), F6 (no year in the shared rights wording; the year comes from the per-file date), F7 (test import and temporary-repo identity), F8 (clearer PNG rule, PNGs read from the index).

Review F4 (the workspace's test=none setting for this project) is outside this repo; the host raises it with the owner separately.

## Plan Authored
**Status**: complete
**When**: 2026-12-08 11:30 -05:00
**By**: Claude Code Agent (claude-sonnet-5-5)
**Plan**: `.agent/work-plans/issue-4/plan.md` at `d426dbc`

Revision after the Plan Review and owner checkpoint. Fill takes titles from a TOML file (`--titles`), never invents one. The pre-commit hook checks metadata first, then exports stale PNGs headlessly and stops the commit listing them (never stages; fails with instructions without Inkscape). Backfill is a separate agent commit that needs the owner's author.toml and titles file, and exports satellite.png. Folds in F3, F5, F6, F7, F8; F4 is outside this repo.

## Plan Review
**Status**: complete
**When**: 2026-12-08 11:21 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: ready

**Issue**: #4 — Automate PNG export and check SVG author, copyright and licence metadata
**Plan**: `.agent/work-plans/issue-4/plan.md` at `d426dbc`
**Branch**: `feature/issue-4`

Second review, of the revision after the plan checkpoint. Repository: rolker/marine_robotics_drawings.

### Evaluation

| Dimension | Verdict | Notes |
|---|---|---|
| Scope | Good | 4 new files, 3 edits, then a separate backfill commit (16 SVGs plus `satellite.png`). One branch. |
| Issue alignment | Good | Every checkpoint answer is carried out: titles given to `fill --titles` from an owner file, fill never invents or overwrites one (Q1); byte fingerprint with `<metadata>` removed kept, no canonical XML (Q1); hook checks metadata, exports stale PNGs headlessly, stops, never stages (Q2); agent runs the backfill as its own commit, exports `satellite.png` in it, never touches `author.toml` and stops if either owner input is missing (Q3); plain hook plus install script, agent guide updated, F3/F5/F6/F7/F8 folded in (Q4). Serves: "Project has no goals or design document: none. In plain terms, it keeps each drawing's PNG and its authorship and licence metadata trustworthy." (no project goals or design recorded; not flagged). The issue body itself still states the superseded decisions (finding 1). |
| File targeting | Good | Files are right; `.agents/README.md` sections named. |
| Consequences | Good | Previous findings resolved: satellite.png in the backfill commit (F2); the workspace `test=none` setting listed as outside this repo and raised by the host (F4). |
| Principle alignment | Good | Stdlib only, hook never stages, tests for every rule including the hook flow with a fake Inkscape; prior art stated; design picture: none, stated. One trail gap (finding 1). |
| ADR compliance | Good | ADR-0004/0005: local hook only is the owner's recorded decision, noted in the README. Nothing else applies. |
| ROS conventions | N/A | Drawings repo, no ROS code. |

### Findings

Previous review's findings, checked against this revision: F1 resolved by titles through the script, with fill's post-write check that bytes outside `<metadata>` are unchanged; F2 resolved (step 10); F3 resolved (step 3 and tests); F4 outside this repo, in the Consequences table; F5 resolved (exact URL); F6 resolved (no year in `rights`, README says so); F7 resolved (`importlib`, `GIT_CONFIG_GLOBAL=/dev/null`, `-c user.*`); F8 resolved (PNG states defined, both read from the index, staged-PNG-alone gap stated).

New, from a cold read:

1. **[Issue alignment / Leave a trail] Moderate: the issue still states the superseded decisions.** Issue #4's "Decided" sections say "Title: typed by the author in Inkscape. The script does not fill it." and "the author types the titles in Inkscape". The plan-checkpoint answers (titles through `fill --titles`, hook exports then stops, agent runs the backfill) are recorded only in progress.md. The plan's self-check says "Decisions already recorded on the issue; plan cites them", which is not yet true, and a code review that reads the issue will see the title fill as out of scope. Add a dated "Decided 2026-12-08 (plan checkpoint)" block to the issue, or edit the two lines, before implementation.
2. **[Approach] Minor: step 10 installs the hook in the owner's clone.** `install_hooks.sh` sets `core.hooksPath` in the shared repository config, so it changes the main clone and every worktree once they carry `scripts/hooks`. Step 8 and the README make it the owner's one-time step per clone, and the checkpoint's Q3 approved running fill, export and the commit, not installing the hook. Open question: confirm with `python3 scripts/drawings.py check` on the staged backfill (no install needed), or ask the owner whether the agent may install it.
3. **[Approach] Minor: renamed SVGs escape the check.** Step 6 selects staged SVGs with `git diff --cached --name-only --diff-filter=ACM`. `git diff` detects renames by default, so a `git mv a.svg b.svg` shows as `R` and is not listed (checked with git 2.43 in a scratch repo: ACM output empty, `--name-status` shows `R100`). Include `R` or pass `--no-renames`, and add a rename case to the check tests.
4. **[Approach] Minor: where an inserted block declares its namespaces.** Step 3 inserts a whole block when `<metadata>` or `<cc:Work>` is absent, "declaring missing `dc`/`cc`/`rdf` namespaces". If they are added to the `<svg>` start tag, bytes outside `<metadata>` change: the post-write check would abort, and the fingerprint would change. Say they are declared on the inserted `<metadata>` element (or `rdf:RDF`), and let the post-write check be "fingerprint before equals fingerprint after", so fill and the fingerprint share one definition of "outside metadata". None of the 16 SVGs is affected (checked: each has one `<metadata>`, one `<cc:Work>`, and declares `dc` in its opening tag); it applies to the in-progress drawings without metadata and to new ones.
5. **[Approach] Nit: the titles-file rules on a subset or a re-run.** "Keys that match no SVG are errors": against all SVGs in the repo, or only the files being filled? An entry for a drawing whose title is already set is ignored silently or reported? And step 10 checks "an entry for each of the 16 SVGs": if another drawing reaches the branch first, the backfill should cover every `*.svg` present then.
6. **[Approach] Nit: the `author.toml` refusal must run with no SVG staged.** Step 6 lists it under "For each staged SVG". It is a single path test on the staged list, independent of SVGs; add a test where only `author.toml` is staged.

### Summary

The revision carries out every owner answer from the plan checkpoint and resolves all eight previous findings. What remains is a trail gap (the issue still states the old title decision) and small precision points in the check and fill rules that the implementer can fold in. Ready for implementation once the issue's Decided section is brought up to date.

### Recommended Actions

- [ ] Update issue #4's Decided section with the plan-checkpoint answers (titles via `fill --titles`, hook exports then stops, agent runs the backfill).
- [ ] Ask the owner whether the agent may install the hook in the clone, or verify the backfill with `drawings.py check` without installing.
- [ ] Include renamed SVGs in the staged list (`R` or `--no-renames`), with a test.
- [ ] Declare missing namespaces on the inserted `<metadata>` element; make fill's post-write check a fingerprint comparison.
- [ ] Define "matches no SVG" for titles-file keys and the handling of entries for already-titled drawings; backfill every `*.svg` present.
- [ ] Run the `author.toml` refusal independently of staged SVGs, with a test.

## Checkpoint
**Status**: complete
**When**: 2026-12-08 11:27 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: plan
**Decision**: proceed

Owner's answers at the plan checkpoint (second Plan Review verdict ready, at plan d426dbc):

- Q1: "Proceed with fixes". The implementer fixes the second review's minor findings as part of implementation: renamed SVGs must be checked (review finding 3: include R in the diff filter or use --no-renames, with a test); namespaces for an inserted metadata block are declared on the inserted <metadata> element, and the post-write guard is a before/after fingerprint comparison (finding 4); titles-file rules for re-runs and subsets are defined, and the backfill covers every *.svg present rather than a fixed 16 (finding 5); the refusal to commit author.toml runs even when no SVG is staged, with a test (finding 6). Finding 1 (issue Decided section) was done by the host before this checkpoint.
- Q2, hook install: "Agent, during this PR". The agent runs install_hooks.sh in the owner's clone before the backfill commit, so the hook checks that commit.
- Q3, the four SVGs with embedded raster images of unrecorded source (annotated_drix_image.svg, mobile_lab.svg, nui.svg, nui-drix-nautilus.svg): "Tell me per file". The owner will say per file which are his; files that are not his get a different rights note. Until the host relays those answers, the backfill must not stamp these four files.

## Implementation
**Status**: partial
**When**: 2026-12-08 11:37 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Branch**: feature/issue-4 at `73728ab`

All code, tests and docs are done (plan steps 1-9 and 11). The only remaining step is the backfill (step 10: hook install, `fill` on the SVGs, `satellite.png` export, one separate commit), waiting on owner inputs: the titles file and the per-file rights decision on the four SVGs with embedded images. No SVG or PNG in the repository was changed, `install_hooks.sh` was not run and no git config was changed.

Commits: `73728ab` Add PNG export and SVG metadata check with a pre-commit hook.

- `scripts/drawings.py` (new, stdlib only): `fill`, `export` and `check`, as in the plan.
- `scripts/hooks/pre-commit` and `scripts/install_hooks.sh` (new, executable).
- `tests/test_drawings.py` (new): 58 tests in temporary repositories, including the hook flow with a fake Inkscape and two export tests with the real headless Inkscape 1.2.2. Result: `Ran 58 tests in 1.662s` / `OK`.
- `.gitignore`: adds `/author.toml` and `__pycache__/`. `README.md`: new "Metadata and PNG exports" section (the (c) line is unchanged). `.agents/README.md`: export pipeline, layout, build and test, and pitfalls updated.
- Plan-checkpoint fixes, each with tests:
  - Renamed SVGs are checked (`--no-renames`).
  - Missing namespaces are declared on the `<metadata>` element, and a fingerprint guard runs before every write.
  - Titles-file rules: a key must name an SVG present in the working tree. Entries for drawings not being filled are ignored, and an entry for a drawing that already has a title is ignored with a note. Without file arguments, fill covers every `*.svg` present.
  - A staged `author.toml` is refused even with no SVG staged.
- Fingerprint definition: the sha256 of the SVG without the root's first `<metadata>` element and the whitespace directly before it. Including that whitespace keeps an inserted block from changing the fingerprint.
- A dry run of the backfill in a throwaway scratch clone (placeholder titles, fixture author file) filled the 12 SVGs without embedded images. `check` then passed every existing PNG as unchanged and reported only `satellite.png` missing.

## Checkpoint
**Status**: complete
**When**: 2026-12-08 11:37 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: phase-failed
**Decision**: takeover
**Phase**: implement

The implement pass was partial by design: code, tests and docs done, backfill held for owner inputs. Since then the owner supplied them and approved the host doing the remaining steps itself. The host told the owner: "Once the scripts, tests and docs are done, I'll: remove the tracing photos and re-export those three PNGs; install the hook; backfill the other 15 drawings. The DriX photo composite stays out." The owner answered: "sounds good".

Owner inputs, all given in conversation on 2026-12-08:
- Titles: "All the titles look good" (the 16 proposed titles, written to ~/drawing_titles.toml outside the repo).
- author.toml: "Write the author.toml file with my name." The owner explicitly asked the host to create it, overriding for this once the plan's rule that agents never create it. Content: creator "Roland Arsenault", rights "Copyright Roland Arsenault".
- "remove the trace photos from P2-P4": delete the hidden "Image" layer (one embedded tracing photo each) from mobile_lab.svg, nui.svg and nui-drix-nautilus.svg. Verified on scratch copies: renders are pixel-identical before and after. Those three PNGs are re-exported at 300 DPI because their fingerprint changes.
- annotated_drix_image.svg (visible photos by CCOM members, photographers unknown) is left out of the backfill: no creator, rights or licence stamped.

## Implementation
**Status**: complete
**When**: 2026-12-08 11:38 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Mode**: inline
**Branch**: feature/issue-4 at `b14927a`

Host takeover of the remaining implement step (owner's go-ahead in the preceding Checkpoint). Code, tests and docs came from the dispatched pass (73728ab).

- Installed the hook: `scripts/install_hooks.sh` set core.hooksPath = scripts/hooks in the owner's clone (owner's Q2 answer).
- Ran the suite: `python3 -m unittest discover -s tests`: "Ran 58 tests ... OK" before the backfill and "OK" after.
- f4f057a: `drawings.py fill --titles ~/drawing_titles.toml` on 15 SVGs (all but annotated_drix_image.svg). Diff touches only <metadata> lines; every dc:date came out 2022 (the files' first commit). Exported satellite.png (new). `drawings.py check` exit 0; the hook passed the commit.
- b14927a: removed the hidden "Image" layer (one embedded tracing photo each) from mobile_lab.svg, nui.svg, nui-drix-nautilus.svg. The hook exported the three PNGs at 300 DPI and stopped the commit as designed; the PNGs were inspected and staged, and the commit then passed. New sizes: mobile_lab.png 1330x1399, nui.png 1747x878, nui-drix-nautilus.png 10724x5687 (1.2 MB).
- annotated_drix_image.svg untouched (photos by CCOM members not yet named).
- author.toml was created by the host at the owner's explicit request, at the main clone's root; it is untracked there and ignored on this branch.

## Local Review (Pre-Push)
**Status**: complete
**When**: 2026-12-08 11:42 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: changes-requested

**Branch**: feature/issue-4 at `60512ab`
**Base**: origin/main
**Depth**: Deep (reason: 2448 insertions, 10847 deletions, 28 files)
**Must-fix**: 1 | **Suggestions**: 4
**Round**: 1 | **Ship**: continue — round 1: 1 must-fix; first round always re-reviews after fixes

Specialists: static analysis (flake8 E/W/F clean apart from Black-compatible W503; `sh -n` clean; shellcheck not installed), governance, plan drift, Claude adversarial, cross-model. Cross-model: Gemini complete; Codex failed (input 1,406,770 characters over its 1,048,576 limit, because the diff carries the deleted base64 tracing photos). Tests: `python3 -m unittest discover -s tests`, 58 tests OK. `drawings.py check *.svg` fails only on annotated_drix_image.svg (left unstamped by owner decision). The data commits match the Checkpoint decisions: f4f057a touches only `<metadata>` in 15 SVGs (every date 2022) plus a fingerprinted satellite.png; b14927a removes only the hidden "Image" groups from mobile_lab.svg, nui.svg and nui-drix-nautilus.svg and re-exports their PNGs with fingerprints. Plan drift: 15 SVGs filled rather than 16, and the photo removal was added; both were decided by the owner at the takeover Checkpoint.

### Findings
- [x] (must-fix) The agent guide is stale after the data commits. The layout says 15 PNGs (now 16). The satellite pitfall says it has no PNG (it now has one). The embedded-raster pitfall still lists mobile_lab, nui and nui-drix-nautilus and says not to run fill on them, but their photos are gone and they are filled. It should name only annotated_drix_image.svg, and say that its metadata is deliberately empty, so the hook stops any commit that stages it — `.agents/README.md:30`, `:70`, `:83-88`
- [x] (suggestion) fill replaces an existing empty `dc:creator`/`dc:rights` element wholesale, which drops its attributes and children (e.g. `cc:Agent rdf:about`); the fingerprint guard does not cover metadata — `scripts/drawings.py:403-408`
- [x] (suggestion) The hint commands join file names without `shlex.quote`, and `check FILE` does not reject a non-`.svg` argument — `scripts/drawings.py:700`, `:726`, `:740`, `:764`
- [x] (suggestion) Some errors give a traceback instead of a DrawingsError message: fill on a missing or directory path, and an Inkscape timeout or OSError in export_png — `scripts/drawings.py:500`, `:637-640`
- [x] (suggestion) A global `core.hooksPath` makes the installer refuse, and its advice `git config --unset core.hooksPath` does not clear a global value — `scripts/install_hooks.sh:7-11`

## Implementation
**Status**: complete
**When**: 2026-12-08 11:47 -05:00
**By**: Claude Code Agent (claude-opus-5-5)

**Branch**: feature/issue-4 at `adc0913`
**Addressed**: Local Review (Pre-Push) at `60512ab` (2026-12-08 11:42 -05:00)
**Commits**: `2645257`, `28ab10c`, `6450b43`, `0467f5e`, `adc0913`

### Actions
- [x] (must-fix) Agent guide brought up to date: 16 PNGs, the satellite pitfall removed (it has its PNG), the embedded-raster pitfall now names only `annotated_drix_image.svg` and says its metadata is deliberately empty so the hook stops any commit that stages it — `.agents/README.md:30`, `:70`, `:81-86`
- [x] (suggestion) fill writes into an existing empty field in place (the Agent's dc:title, the text, or rdf:resource), keeping the start tag's attributes and child elements; a new internal check refuses any fill that would drop an element or attribute inside `<metadata>`; 8 new tests — `scripts/drawings.py` (`_fill_existing`, `_set_content`, `_metadata_elements`)
- [x] (suggestion) Suggested fill / export / git add commands quote each path (`shell_args`: shlex.quote, `./` before a leading `-`); `check FILE` refuses a non-`.svg` argument; 4 new tests — `scripts/drawings.py` (`shell_args`, `check`)
- [x] (suggestion) fill on a missing path or directory, failed reads and writes, and an Inkscape export timeout or OSError now stop with a DrawingsError message; main prints any other OSError without a traceback; 5 new tests — `scripts/drawings.py` (`fill`, `export_png`, `main`)
- [x] (suggestion) install_hooks.sh reads the scope of core.hooksPath: local/worktree gets the matching `--unset`, global/system explains that a clone value overrides it and gives the command, command-line/env says to run without it; a local `scripts/hooks` over a global value is accepted; README paragraph updated; 3 new tests — `scripts/install_hooks.sh`, `README.md:24-29`

### Checks
- `python3 -m unittest discover -s tests`: `Ran 78 tests in 2.882s` / `OK` (no skips; the two headless Inkscape export tests ran)
- `python3 scripts/drawings.py check satellite.svg mobile_lab.svg`: exit 0
- No drawing SVG or PNG, author.toml or titles file touched; annotated_drix_image.svg untouched.

## Local Review (Pre-Push)
**Status**: complete
**When**: 2026-12-08 11:53 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: changes-requested
**Dispatch**: resumed (agent a0acf26d7bb1c07d4, resume 1 of 3)

**Branch**: feature/issue-4 at `98dee72`
**Base**: origin/main
**Depth**: Deep (reason: whole-branch diff, 28 files, over 2,700 lines changed)
**Must-fix**: 2 | **Suggestions**: 5
**Round**: 2 | **Ship**: continue — round 2: must-fix rising (1 -> 2); both are mechanical one-line fixes

All five round-1 findings were addressed, in 2645257..adc0913. Checks: flake8 E/W/F has one E501 (tests/test_drawings.py:686, line length 112; no project linter config, so not listed). `sh -n` passes. `python3 -m unittest discover -s tests` ran 78 tests OK. `drawings.py check` passes on the 15 filled SVGs. Claude adversarial: a fresh subagent on the whole code. Cross-model: Gemini ran on the full branch diff and completed. Codex cannot take a diff without the SVG and PNG data (`cross_model_review.sh` has no path filter), so it ran in a second call on the fix diff since b14927a (code only, the data commits were verified in round 1) and completed. M2 was reproduced in a scratch directory: the pasted hint left the drawing at 0 bytes.

### Findings
- [x] (must-fix) The installer's `|| true` swallows every `git config` failure, not only exit 1 (key absent). On git older than 2.26 (no `--show-scope`, exit 129), or with a malformed config, the guard is skipped and an existing `core.hooksPath` is overwritten. Tolerate exit 1 only. Found by the adversarial reviewer; Gemini concurs — `scripts/install_hooks.sh:8`
- [x] (must-fix) The metadata-failure hint prints `fill --titles <titles.toml> FILE`. Pasted into a shell, that redirects stdout to the drawing and truncates it when `titles.toml` exists in the cwd (reproduced: 0 bytes). Use a placeholder without angle brackets. Found by Codex — `scripts/drawings.py:824`
- [x] (suggestion) fill can still produce a traceback, or silently drop content. `_metadata_elements(new)` raises an uncaught ParseError for an `rdf:resource` written with a second prefix bound to the RDF namespace, or a control character in a title or author value. Comments, PIs and CDATA inside an "empty" field are dropped and the guard does not see it. Wrap the post-edit parses in DrawingsError, and refuse when the content between the tags is not whitespace only — `scripts/drawings.py:337`, `:489`
- [x] (suggestion) The suggested commands still break on odd names. export passes a relative `-x.svg` to Inkscape (Path strips the `./`); pass an absolute path. The `git add` hint treats names as pathspecs (glob characters); use `git --literal-pathspecs add --` — `scripts/drawings.py:723`, `:862`
- [x] (suggestion) The "kept" rule accepts any unfingerprinted staged PNG while the drawing is unchanged from HEAD, even a PNG that is newly added or changed. png_chunks accepts a PNG with no IEND. Require the staged PNG to equal HEAD's for "kept", and require IEND. Found by Gemini — `scripts/drawings.py:760-780`, `:634`
- [x] (suggestion) Test gaps. Whitespace-only fill is not asserted byte-exact: the mutant `close = node.open_end` passes. Nothing covers a self-closing `<metadata/>` that needs namespace declarations, the `_apply` ordering case (the mutant that sorts by start only passes). Found by mutation testing — `tests/test_drawings.py:117`, `:293`
- [ ] (suggestion) The public README's bulk `fill` (no file names) also covers `annotated_drix_image.svg`. A titles file that holds its title, as the owner's does with all 16, would stamp it with the owner's creator, rights and CC BY-SA. Note the exception beside the command. Found by Codex — `README.md:101`

## Implementation
**Status**: complete
**When**: 2026-12-08 11:58 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a5277e33946db04db, resume 1 of 3)

**Branch**: feature/issue-4 at `4975dc1`
**Addressed**: Local Review (Pre-Push) at `98dee72` (2026-12-08 11:53 -05:00)
**Commits**: `ef07af9`, `407b224`, `5572d57`, `3a3856a`, `100c667`, `4975dc1`

### Actions
- [x] (must-fix) Installer tolerates only exit 1 (key unset) from `git config --show-scope --get core.hooksPath`; any other status (129 on git before 2.26, an unreadable config) stops with a message before any write. Test with a fake git that exits 129 shows `core.hooksPath` stays `elsewhere`; it fails against the previous script — `scripts/install_hooks.sh:8-16`
- [x] (must-fix) Suggested commands use placeholders without angle brackets: `fill --titles TITLES.toml FILE`, `export NAME.svg`; the agent guide's fill line matches. Test asserts the fill hint has no `<` or `>` — `scripts/drawings.py` (check hint, INKSCAPE_HELP), `.agents/README.md:57`
- [x] (suggestion) fill parses its result before any other check and stops with a DrawingsError ("would not be well-formed XML") instead of a ParseError traceback (e.g. `rdf:resource` under a second RDF prefix). A field holding only a comment, PI or CDATA is refused instead of emptied. Titles and author values with characters XML cannot store are refused up front. README notes the markup case. 4 tests (one with 4 subtests) — `scripts/drawings.py` (`_set_content`, `fill_bytes`, `load_titles`, `load_author`)
- [x] (suggestion) export passes Inkscape an absolute SVG path, so `-x.svg` is not read as an option; the git add hint is `git --literal-pathspecs add -- NAME`. Tests: Inkscape receives an absolute path for `./-x.svg`; the hint for `a[1].svg`, run as printed, stages exactly `a[1].png` (not `a1.png`) — `scripts/drawings.py` (`export_png`, `check`)
- [x] (suggestion) "kept" now also requires the staged PNG to equal HEAD's; png_chunks refuses a PNG with no IEND, and png_get_text reads every chunk. README paragraph updated. 4 tests (changed and new unfingerprinted PNG, check on a PNG without IEND, png_get_text on a truncated PNG) — `scripts/drawings.py` (`png_state`, `png_chunks`, `png_get_text`)
- [x] (suggestion) Test gaps closed: byte-exact whitespace-only fill (title, date) and a bare `<metadata/>` / `<metadata />` needing namespace declarations. Both named mutants applied by hand and each now fails 2 tests — `tests/test_drawings.py`
- [ ] (suggestion) Bulk `fill` covering `annotated_drix_image.svg` — not acted on: the owner is deciding this (coordinator instruction); box left open — `README.md:101`

### Checks
- `python3 -m unittest discover -s tests`: `Ran 91 tests in 3.380s` / `OK` (no skips; headless Inkscape export tests ran)
- `python3 scripts/drawings.py check` on the 15 filled drawings: exit 0
- No drawing SVG or PNG, author.toml or titles file touched; annotated_drix_image.svg untouched.

## Local Review (Pre-Push)
**Status**: complete
**When**: 2026-12-08 12:11 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved
**Dispatch**: resumed (agent a0acf26d7bb1c07d4, resume 2 of 3)

**Branch**: feature/issue-4 at `6fa2c71`
**Base**: origin/main
**Depth**: Deep (reason: whole-branch diff, 29 files, over 2,900 lines changed)
**Must-fix**: 0 | **Suggestions**: 2
**Round**: 3 | **Ship**: recommended — no must-fix findings; remaining suggestions can be applied or tracked

Both round-2 must-fix items are fixed. The installer now tolerates only exit 1; the adversarial subagent checked this under dash and bash. The pasted hints now use placeholders without angle brackets. The four code suggestions were done with tests. The round-2 bulk-fill suggestion is moot: the owner decided to stamp annotated_drix_image.svg as his for now (6fa2c71, metadata only, date 2022, PNG unchanged).

Checks: `python3 -m unittest discover -s tests` ran 91 tests OK. `drawings.py check *.svg` exits 0 on all 16. `sh -n` passes. flake8 E/W/F shows test-only E501/E741 (no project linter config; not listed).

Specialists: a fresh Claude adversarial subagent; Gemini on the full branch diff (complete); Codex on the diff since b14927a (complete). The handoff did not say "no cross-model reviewers", so this was a full read, not the narrow round-3 check. Dropped as exotic, safely refused, or covered by the owner's decision: Codex's must-fix claims (worktree/command-scope hooksPath, predictable `.fill-tmp`, a PNG with no IHDR/IDAT, a second RDF prefix, which is now refused cleanly) and its photo-credit note on annotated_drix_image.svg (the owner deferred that); Gemini's titles-key normalisation, CRC, and non-atomic PNG write.

### Findings
- [ ] (suggestion) A field whose only content is a character reference (`<dc:title>&#x20;</dc:title>`) reads as empty, but fill refuses it with "holds a comment, processing instruction or CDATA". The refusal is safe; the message is wrong. Name character references in it, or fill such fields as whitespace — `scripts/drawings.py:355`
- [ ] (suggestion) The owner's decision to stamp annotated_drix_image.svg is in the commit message and the agent guide, but not on the progress timeline. The earlier Checkpoints still say the file is left out. Append a Checkpoint quoting the decision, and close the round-2 bulk-fill box as moot — `.agent/work-plans/issue-4/progress.md`

## Checkpoint
**Status**: complete
**When**: 2026-12-08 12:15 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: publish
**Decision**: publish

Owner's answer at the publish checkpoint (pre-push round 3 approved, 0 must-fix): "Publish". The two remaining suggestions are not addressed in this PR: the misleading refusal message for a field holding only a character reference (safe, nothing written), and this note.

Recorded here for the timeline (round-3 suggestion 2): after the takeover checkpoint, which left annotated_drix_image.svg out of the backfill, the owner decided: "Let's treat annotated_drix_image.svg as mine for now and I'll ask for who took the pics so I can update the attribution later." Commit 6fa2c71 filled that file's metadata with his name and CC BY-SA 4.0; this makes the round-2 bulk-fill suggestion moot. Asked whether to open a follow-up issue for crediting the photographers, the owner answered "No".

## Integrated Review
**Status**: complete
**When**: 2026-12-08 12:16 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Reviews-read**: none

**PR**: #5 at `ce5c9bd`
**Sources**: 1 (Local Review (Pre-Push) @ `6fa2c71`, covers ce5c9bd via bookkeeping); no GitHub reviews or conversation comments
**Cross-source confirmations**: 0
**CI**: none

No GitHub reviews, conversation comments or CI checks on the head (the repo has no CI, by the owner's decision). The only live source is pre-push round 3 (approved, 0 must-fix, 2 suggestions). Round 2's open bulk-fill box (@ `98dee72`, stale) is moot: the owner stamped annotated_drix_image.svg as his (6fa2c71), as the publish Checkpoint records. At the publish checkpoint the owner chose to publish without the two round-3 suggestions. Nothing here is must-fix.

### Findings
- [x] (suggestion, Local Review (Pre-Push) @ `6fa2c71` covers ce5c9bd via bookkeeping) A field whose only content is a character reference (`<dc:title>&#x20;</dc:title>`) is refused with the message "holds a comment, processing instruction or CDATA". `_set_content` raises that message for any non-whitespace bytes between the tags. The refusal is safe and nothing is written, but the message is wrong. Still present at head. The owner chose to publish without it — `scripts/drawings.py:355`
- [x] (suggestion, Local Review (Pre-Push) @ `6fa2c71` covers ce5c9bd via bookkeeping) The owner's decision to stamp annotated_drix_image.svg was missing from the timeline. Addressed: the publish `## Checkpoint` quotes the decision and marks the round-2 bulk-fill suggestion moot — `.agent/work-plans/issue-4/progress.md`

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 12:22 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: findings
**Decision**: address

Owner's answer at the findings checkpoint (Integrated Review bee1346, one open suggestion): "Fix F1 first". F1: scripts/drawings.py:355, a field holding only a character reference such as <dc:title>&#x20;</dc:title> is refused by fill (safely, nothing written) but the message wrongly says it "holds a comment, processing instruction or CDATA".

## Implementation
**Status**: complete
**When**: 2026-12-08 12:24 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a5277e33946db04db, resume 2 of 3)

**PR**: #5 at `0e72569`
**Addressed**: Integrated Review at `ce5c9bd` (2026-12-08 12:16 -05:00)
**Commits**: `0e72569`

### Actions
- [x] (suggestion, F1) A field whose only content is a character reference was refused with the wrong "comment, processing instruction or CDATA" message. Decision: make fill read the field exactly as check does. check (`read_fields`) parses the XML, so `&#x20;`, `&#9;`, `&#10;`, `&#13;`, `&#xA0;` or a literal no-break space read as an empty field, and the hook tells the owner to run fill. Refusing these would leave the owner stuck: check says to run fill, and fill refuses. So fill now decodes the content (`_blank_text`) and fills it, as it does literal whitespace. A reference to any other character (`&amp;`, `&#65;`, `&lt;`) is content to both, so fill leaves the field unchanged. A reference beside a comment is still refused with the markup message. An "unexpected text" branch with an accurate message stays as a safety net. README updated. 3 tests, the first walking 10 cases and asserting that fill and check agree; 8 FillTest failures against the previous code — `scripts/drawings.py` (`_blank_text`, `_set_content`)

### Checks
- `python3 -m unittest discover -s tests`: `Ran 94 tests in 3.760s` / `OK` (no skips)
- No drawing SVG or PNG, author.toml or titles file touched.

## Local Review
**Status**: complete
**When**: 2026-12-08 12:31 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved

**PR**: #5 at `4035cee`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 3

Re-review after the fix in 0e72569, which makes fill fill a field that holds only whitespace written as character references (`&#x20;`, `&#xA0;`), as check reads it. The fix is correct for UTF-8 drawings: fill and check agree on about 30 inputs the adversarial reviewer tried, with no traceback and no content lost, and the new tests kill the plausible mutants. Checks: `python3 -m unittest discover -s tests` ran 94 tests OK. `drawings.py check *.svg` exits 0. `sh -n` passes on both shell scripts (shellcheck is not installed). flake8 E/W/F shows only test-file E501/E741 (no project linter config; not listed). No GitHub reviews, comments or CI checks on the PR.

Specialists: a fresh Claude adversarial subagent on 0e72569 with the full files; Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete). Dropped as already judged in round 3 or exotic and safely refused: Codex's hooksPath worktree scope, the predictable `.fill-tmp`, `r:resource` under a second RDF prefix, PNG chunk validation; Gemini's titles-key normalisation, non-standard prefixes, non-atomic PNG write, `.SVG` glob case, the fill hint after a parse error, multi-valued hooksPath.

### Findings
- [ ] (suggestion) fill and check still disagree in two cases. A drawing that declares a non-UTF-8 encoding with a literal no-break-space byte in a field, and an internal-DTD entity that expands to whitespace (`<!ENTITY sp " ">`, `&sp;`). check calls the field empty and asks for fill; fill refuses ("does not read as empty"). Nothing is written. No drawing in the repo uses either. Found by the adversarial reviewer and Codex — `scripts/drawings.py:340`, `:373`
- [ ] (suggestion) When the hook exports a stale PNG it overwrites the working-tree PNG even if that file has unstaged changes; the "differs from the index" guard covers only the SVG. Found by Codex — `scripts/drawings.py:892`, `:781`
- [ ] (suggestion) `first_commit_year` passes the drawing name to `git log` as a pathspec, so a glob character changes the date fill writes. Reproduced: for `a[1].svg` it returned the year `a1.svg` was added (2019, not 2026). `git --literal-pathspecs` fixes it, as in the git add hint. Found by Gemini — `scripts/drawings.py:120`

## Integrated Review
**Status**: complete
**When**: 2026-12-08 12:31 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a42f84cd009b4d283, resume 1 of 3)
**Reviews-read**: none

**PR**: #5 at `02bcac5`
**Sources**: 1 (Local Review @ `4035cee`, covers 02bcac5 via bookkeeping); no GitHub reviews or conversation comments
**Cross-source confirmations**: 0
**CI**: none

No GitHub reviews, conversation comments or CI checks on the pushed head 4035cee (the repo has no CI, by the owner's decision). The only live source is the PR-mode Local Review at 4035cee: approved, 0 must-fix, 3 suggestions. All three were checked against the code at head and are valid; none is must-fix. F1 from the previous Integrated Review (bee1346) was fixed in 0e72569, and that review confirmed the fix. The round-3 pre-push entry (6fa2c71) and the round-2 entry (98dee72) are stale. Their open boxes were ruled on in bee1346 and the publish Checkpoint, so they are not listed again here.

### Findings
- [x] (suggestion, Local Review @ `4035cee` covers 02bcac5 via bookkeeping) fill and check still disagree on two inputs: a non-UTF-8 drawing with a literal no-break-space byte in a field, and an internal-DTD entity that expands to whitespace (`&sp;`). `_blank_text` parses `<x>` + raw without the document's encoding or DTD, so it returns False. check then asks for fill, and fill refuses ("does not read as empty"). Nothing is written, and no drawing in the repo uses either form — `scripts/drawings.py:340`, `:373`
- [x] (suggestion, Local Review @ `4035cee` covers 02bcac5 via bookkeeping) When the hook exports stale PNGs, the `partial` guard compares only the SVG (`rel`) with the index. A working-tree PNG with unstaged changes is overwritten by `png.write_bytes` without a warning. Extend the guard to the PNG, or refuse when the PNG differs from the index — `scripts/drawings.py:892`, `:781`
- [x] (suggestion, Local Review @ `4035cee` covers 02bcac5 via bookkeeping) `first_commit_year` passes the drawing name to `git log` as a pathspec, so a glob character (`a[1].svg`) can match another file's history and change the date fill writes. Use `git --literal-pathspecs log`, as the git add hint does — `scripts/drawings.py:120`

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 12:51 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: findings
**Decision**: address

Owner's answer at the findings checkpoint (Integrated Review d38a69b, three open suggestions S1-S3): "Fix all three". In the dialog: F2 = S3 (first_commit_year pathspec; use git --literal-pathspecs), F3 = S2 (the hook's export must not overwrite a PNG with unstaged changes; stop with a message instead), F4 = S1 (fill and check must agree for a non-UTF-8 drawing with a raw no-break space and for an internal-DTD entity expanding to whitespace).

## Implementation
**Status**: complete
**When**: 2026-12-08 12:55 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a5277e33946db04db, resume 3 of 3)

**PR**: #5 at `da659f9`
**Addressed**: Integrated Review at `02bcac5` (2026-12-08 12:31 -05:00)
**Commits**: `1c0b619`, `ad8fe4a`, `da659f9`

### Actions
- [x] (S1) fill and check now agree on a non-UTF-8 drawing with a raw no-break space and on an internal-DTD entity that expands to whitespace. `_blank_node` replaces `_blank_text`: it parses the whole document (a copy with a marker attribute on the field), so the declared encoding and DTD apply exactly as in `read_fields`. Values are written in the drawing's declared encoding (`document_encoding`, ASCII-compatible encodings only; unrepresentable characters become character references), so a non-ASCII title lands correctly in an ISO-8859-1 drawing. An unknown encoding is a message, not a LookupError traceback, in both fill and check. Nothing outside `<metadata>` changes (fingerprint asserted). 6 tests; 4 fail or error on the previous code — `scripts/drawings.py` (`_blank_node`, `document_encoding`, `fill_bytes`, `read_fields`)
- [x] (S2) The hook's export no longer overwrites a working-tree PNG that differs from the index or is untracked. It stops, lists those PNGs and exports nothing. A PNG already exported from the staged drawing but not staged is listed with the `git --literal-pathspecs add --` command instead. README hook step updated. 3 hook tests; all fail on the previous code — `scripts/drawings.py` (`unstaged_pngs`, `check`)
- [x] (S3) `first_commit_year` runs `git --literal-pathspecs log`, so `a[1].svg` gets its own year rather than `a1.svg`'s. 1 test; fails on the previous code — `scripts/drawings.py:118-124`

### Notes
- `--follow` also links a new file to an existing one with similar content (copy detection), so a drawing that starts as a near-copy of another takes the other's first-commit year. This is not a pathspec issue and was not changed; the S3 test uses unrelated content.

### Checks
- `python3 -m unittest discover -s tests`: `Ran 104 tests in 3.970s` / `OK` (no skips)
- `python3 scripts/drawings.py check *.svg`: exit 0
- No drawing SVG or PNG, author.toml or titles file touched.

## Implementation
**Status**: complete
**When**: 2026-12-08 13:02 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Mode**: inline
**PR**: #5 at `c2aa1c8`

Two owner-directed changes made by the host after the fix pass b98afc3 and before the PR-mode re-review, so that review covers them. Owner's words, answering the host's questions on 2026-12-08: the photographer is "KG Fairbarn", "he agrees to the licence"; asked to confirm the rights line "Photographs by KG Fairbarn; annotations and layout copyright Roland Arsenault" and whether the date lookup should drop --follow so a near-copy drawing gets its own year: "yes to both".

- beea554: first_commit_year no longer uses --follow; new test test_year_of_near_copy_is_its_own (fails with --follow, passes without). `python3 -m unittest discover -s tests`: "Ran 105 tests ... OK".
- c2aa1c8: annotated_drix_image.svg rights line set as above and KG Fairbarn added as dc:contributor (metadata only; PNG unchanged; `drawings.py check` exit 0); .agents/README.md note updated.

## Local Review
**Status**: complete
**When**: 2026-12-08 13:09 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved
**Dispatch**: resumed (agent a3d31a4defbe827e9, resume 1 of 3)

**PR**: #5 at `625ce30`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 3

Re-review of the fix pass 1c0b619..b98afc3 (S1-S3 of the review at 4035cee) and the owner-directed host commits beea554 (date lookup without --follow) and c2aa1c8 (KG Fairbarn credited on annotated_drix_image.svg: rights line and dc:contributor, metadata only). All three suggestions are fixed. fill now reads emptiness from the whole document, so a raw no-break space in an ISO-8859-1 drawing and a DTD entity that expands to whitespace fill as check expects. Values are written in the drawing's encoding; the adversarial reviewer checked latin-1, cp1252, koi8-r and US-ASCII with `&`, `"`, `<`, accented, Greek and CJK values. The hook no longer overwrites a PNG with unstaged changes. The date lookup uses a literal pathspec.

Checks: `python3 -m unittest discover -s tests` ran 105 tests OK. `drawings.py check *.svg` exits 0. `sh -n` passes on both shell scripts. flake8 E/W/F shows only test-file E501/E741 (no project linter config; not listed). No GitHub reviews, comments or CI checks on 625ce30.

Specialists: a fresh Claude adversarial subagent on 02bcac5..625ce30 with the full files; Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete). Dropped as already judged earlier, owner-decided, or exotic and safely refused: Codex's symlink swap and edit-during-render races on the PNG, `r:resource` under a second RDF prefix (refused by design since 5572d57), a drawing that already uses the probe attribute name, the stricter legacy-PNG rule (round 2); Gemini's titles-key normalisation, non-atomic PNG write, UTF-16 and quoted `]` in a DTD (clean error, no traceback), PNG-only changes (documented gap), shallow clones; the adversarial reviewer's BOM-plus-latin-1 and `utf8` alias cases (refused by the internal check, nothing written).

### Findings
- [ ] (suggestion) The hook now blocks on a PNG that only it wrote. Commit, the hook exports `a.png` and stops; instead of staging it, edit and restage the SVG and commit again: the hook says the PNG "has changes that are not staged" and asks for `git restore` or a move. Before, it re-exported. This follows the owner's "stop with a message" literally; whether a PNG carrying some fingerprint of its drawing (an earlier export) may be overwritten is an owner call. Reproduced by the adversarial reviewer in a scratch repo — `scripts/drawings.py:962`
- [ ] (suggestion) A drawing declaring a multi-byte encoding (`shift_jis`, `utf-7`) makes check and fill stop with a ValueError traceback ("multi-byte encodings are not supported"); `read_fields` catches ParseError and LookupError only. Not a regression; nothing is written. Reproduced — `scripts/drawings.py:255`
- [ ] (suggestion) README says a drawing's date is "the year the SVG was first committed". Without --follow (beea554) a renamed drawing gets the year of the rename; the docstring says so, the README does not. Found by Codex — `README.md:82`

## Integrated Review
**Status**: complete
**When**: 2026-12-08 13:09 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a42f84cd009b4d283, resume 2 of 3)
**Reviews-read**: none

**PR**: #5 at `bb44eab`
**Sources**: 1 (Local Review @ `625ce30`, covers bb44eab via bookkeeping); no GitHub reviews or conversation comments
**Cross-source confirmations**: 0
**CI**: none

No GitHub reviews, conversation comments or CI checks on the pushed head 625ce30 (the repo has no CI, by the owner's decision). The only live source is the PR-mode Local Review at 625ce30: approved, 0 must-fix, 3 suggestions. All three were checked against the code at head and are valid; none is must-fix. The three suggestions of the review at 4035cee (Integrated Review d38a69b) were fixed in 1c0b619..da659f9 and that review confirmed the fixes. The owner-directed host commits beea554 (date lookup without --follow) and c2aa1c8 (KG Fairbarn credit) were reviewed there too. The entries at 4035cee, 6fa2c71 and 98dee72 are stale and were ruled on earlier, so they are not listed again here.

### Findings
- [x] (suggestion, owner call, Local Review @ `625ce30` covers bb44eab via bookkeeping) The hook now stops on a PNG that only it wrote. `unstaged_pngs` puts a PNG in `unstaged` when it differs from the index and does not carry the fingerprint of the *staged* drawing. So a PNG exported from an earlier version of the same drawing blocks the next commit with "changes that are not staged … git restore". Before, the hook re-exported. This follows the owner's "stop with a message" literally. The owner decides whether a PNG that carries a fingerprint of an earlier export may be overwritten — `scripts/drawings.py:962`, `:875-894`
- [x] (suggestion, Local Review @ `625ce30` covers bb44eab via bookkeeping) A drawing that declares a multi-byte encoding (`shift_jis`, `utf-7`) makes check and fill stop with a ValueError traceback ("multi-byte encodings are not supported"). `read_fields` catches only ParseError and LookupError. This is not a regression and nothing is written. Catch ValueError there and in fill's parses, and report it as a DrawingsError — `scripts/drawings.py:255`
- [x] (suggestion, Local Review @ `625ce30` covers bb44eab via bookkeeping) The README says a drawing's date is "the year the SVG was first committed". Since beea554 dropped --follow, a renamed drawing gets the year of the rename. The docstring says so; the README does not — `README.md:82`

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 13:12 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: findings
**Decision**: address

Owner's answers at the findings checkpoint (Integrated Review 6110142, three open suggestions S1-S3):
- S1 (dialog F5), "Yes, overwrite own": the hook may overwrite a working-tree PNG that carries a fingerprint from an earlier export of the same drawing (its own output), while still refusing a PNG with unstaged changes that carries no fingerprint or another drawing's.
- S2, S3 (dialog F6, F7), "One last fix round": catch ValueError for multi-byte encodings in read_fields and report a message; correct the README's date wording (a renamed drawing gets the year of the rename).

## Implementation
**Status**: complete
**When**: 2026-12-08 13:17 -05:00
**By**: Claude Code Agent (claude-opus-5-5)

**PR**: #5 at `42144b6`
**Addressed**: Integrated Review at `bb44eab` (2026-12-08 13:09 -05:00)
**Commits**: 58bc789, 6e97d3a, 42144b6

### Actions
- [x] S1: the hook replaces a working-tree PNG with unstaged changes that holds an earlier export's fingerprint, and names it in the message. The fingerprint hashes the drawing's content, not its name, so it cannot tie a PNG to its drawing; the rule used is: a regular-file PNG with a well-formed (64-hex) fingerprint that is not the current fingerprint (index or working tree) of another tracked drawing. Still refused, with a reason per PNG: no fingerprint, malformed fingerprint, another drawing's fingerprint, symlink or unreadable PNG. README hook text updated, including that a hand edit in a program that keeps PNG text chunks keeps the fingerprint and should be staged first. New tests: test_earlier_export_not_staged_is_replaced and test_earlier_export_of_committed_png_is_replaced (fail on the old code), plus guards for another drawing's, a malformed and a symlinked PNG — `scripts/drawings.py` unstaged_pngs, other_drawings_fingerprints, check; `README.md` hook step 3 (42144b6)
- [x] S2: ValueError (multi-byte encodings such as shift_jis, utf-7) caught in read_fields, _blank_node and fill_bytes' re-parse, reported as "cannot read the XML"; fill now prefixes the drawing's name. Tests test_multi_byte_encoding_reported_without_traceback and test_multi_byte_encoding_on_command_line_has_no_traceback fail on the old code — `scripts/drawings.py:255` (58bc789)
- [x] S3: README states the date is the year the drawing's path was first added; a renamed drawing gets the year of the rename, a copy the year it was added. Tests test_year_of_renamed_drawing_is_the_rename_year (pins the behaviour; passes on old code too) and test_readme_states_the_date_rule (fails on the old README) — `README.md:82` (6e97d3a)

### Checks
- `python3 -m unittest discover -s tests`: "Ran 114 tests in 5.281s" / "OK" (no skips; real headless Inkscape export tests included).

## Local Review
**Status**: complete
**When**: 2026-12-08 13:22 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved
**Dispatch**: resumed (agent a3d31a4defbe827e9, resume 2 of 3)

**PR**: #5 at `af2e74b`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 2

Re-review of 58bc789..af2e74b (S1-S3 of the review at 625ce30, with the owner's S1 rule "Yes, overwrite own"). S2 (multi-byte encodings report a message: ValueError caught in read_fields, _blank_node and fill_bytes, fill names the drawing) and S3 (README date wording matches the code) are fixed. S1 is implemented as: overwrite an unstaged or untracked regular-file PNG holding a well-formed fingerprint, unless that fingerprint is the current (index or working-tree) fingerprint of another tracked drawing. It covers the owner's common case: the hook exports a PNG, the user edits and restages the drawing and commits again, and the PNG is replaced. A PNG with no fingerprint, a malformed one, another drawing's current one, a symlink or an unreadable file is still refused, with a reason. The rule is broader than the owner's words, because a fingerprint cannot name its drawing: see the first finding. The README discloses this.

Checks: `python3 -m unittest discover -s tests` ran 114 tests OK. `drawings.py check *.svg` exits 0. flake8 E/W/F shows only test-file E501/E741 (no project linter config; not listed). No GitHub reviews, comments or CI checks on af2e74b.

Specialists: a fresh Claude adversarial subagent on bb44eab..af2e74b with the full files; Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete). Dropped as already ruled on, owner-decided or exotic: Codex's edit-during-render race and hard links, PNG CRC validation, worktree-scoped hooksPath, `r:resource` under a second prefix, the probe attribute name, the plan's --follow (dropped by the owner, beea554); Gemini's quoted `]` in a DTD, non-standard prefixes, the non-atomic PNG write, titles-key normalisation, duplicate check arguments, shallow clones. The quadratic fingerprinting in other_drawings_fingerprints (adversarial and Gemini) costs about a second at this repo's 16 drawings; not listed.

### Findings
- [ ] (suggestion, owner call) The S1 rule replaces any unstaged PNG with a well-formed fingerprint that no other tracked drawing has now. It cannot tell its own export from (a) a hand edit made in a tool that keeps PNG text chunks after the drawing changed, or (b) a copy of another drawing's older export, or of an untracked drawing's. Both would be lost, announced only after the export (and not at all if a later export in the same run fails). Both are unlikely here. A tighter option: record the bytes hash of each PNG the hook and export write under `.git`, and replace only a PNG whose bytes match that record. Found by the adversarial reviewer; Codex concurs — `scripts/drawings.py:906-949`, `:1043`
- [ ] (suggestion) A tracked drawing other than the one being committed, if malformed with invalid UTF-8 in an unclosed tag name, makes the hook stop with a UnicodeDecodeError traceback while it looks for other drawings' fingerprints. `scan` decodes tag names for its error messages and other_drawings_fingerprints catches only DrawingsError. New call path in this round; needs an unstaged fingerprinted PNG to reach it. Reproduced: `fingerprint(b'<svg><\xff>')` raises UnicodeDecodeError — `scripts/drawings.py:900`

## Integrated Review
**Status**: complete
**When**: 2026-12-08 13:23 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a42f84cd009b4d283, resume 3 of 3)
**Reviews-read**: none

**PR**: #5 at `a5ddbb0`
**Sources**: 1 (Local Review @ `af2e74b`, covers a5ddbb0 via bookkeeping); no GitHub reviews or conversation comments
**Cross-source confirmations**: 0
**CI**: none

No GitHub reviews, conversation comments or CI checks on the pushed head af2e74b (the repo has no CI, by the owner's decision). The only live source is the PR-mode Local Review at af2e74b: approved, 0 must-fix, 2 suggestions. Both were checked against the code at head and are valid; neither is must-fix. The three suggestions of the review at 625ce30 (Integrated Review 6110142) were fixed in 58bc789, 6e97d3a and 42144b6, with S1 following the owner's "Yes, overwrite own". The review confirmed the fixes. The entries at 625ce30, 4035cee, 6fa2c71 and 98dee72 are stale and were ruled on earlier, so they are not listed again here.

### Findings
- [x] (suggestion, owner call, Local Review @ `af2e74b` covers a5ddbb0 via bookkeeping) The "overwrite own" rule in `unstaged_pngs` replaces any unstaged regular-file PNG whose well-formed fingerprint is not the current fingerprint of another tracked drawing. A fingerprint hashes content, not the drawing's name. So the rule cannot tell its own earlier export from a hand edit made in a tool that keeps PNG text chunks, or from a copy of another drawing's older export or an untracked drawing's export. Those would be overwritten, and the message comes only after the export. The README discloses this. A tighter option is to record the bytes hash of each PNG that export or the hook writes (under `.git`), and replace only a PNG that matches it. The owner decides whether the current rule is close enough to "overwrite own" — `scripts/drawings.py:906-949`, `:1043` (deferred: owner kept the current overwrite rule at the findings checkpoint (2026-12-08 13:24, "Keep current rule"); no code change)
- [x] (suggestion, Local Review @ `af2e74b` covers a5ddbb0 via bookkeeping) `other_drawings_fingerprints` catches only DrawingsError. `fingerprint` → `scan` decodes tag names for its messages, so another tracked drawing with invalid UTF-8 in an unclosed tag name stops the hook with a UnicodeDecodeError traceback. Reproduced at head: `fingerprint(b'<svg><\\xff>')` raises UnicodeDecodeError. This call path is new this round and is reached only with an unstaged fingerprinted PNG. Decode with errors="replace" in `scan`'s messages, or catch UnicodeDecodeError there — `scripts/drawings.py:900`, `:205`, `:230`

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 13:24 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: findings
**Decision**: address

Owner's answers at the findings checkpoint (Integrated Review a3df0ab, two open suggestions):
- S1 (dialog F8), "Keep current rule": the broader overwrite rule (any unstaged PNG with a well-formed fingerprint not matching another tracked drawing) is accepted as built, with the README's hand-edit caveat. No tighter byte-record rule. The fix pass closes this box as decided by the owner, with no code change.
- S2 (dialog F9), "Fix it, then merge": the UnicodeDecodeError traceback in other_drawings_fingerprints / scan is fixed, with a test.

## Implementation
**Status**: complete
**When**: 2026-12-08 13:25 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a08d529b236a998cf, resume 1 of 3)

**PR**: #5 at `812b360`
**Addressed**: Integrated Review at `a5ddbb0` (2026-12-08 13:23 -05:00)
**Commits**: 0d5914d, 812b360

### Actions
- [x] S1: overwrite rule for an unstaged PNG holding an earlier export's fingerprint — `scripts/drawings.py:906-949`, `:1043` (deferred: owner kept the current rule at the findings checkpoint, 2026-12-08 13:24, "Keep current rule"; no code change; box closed in 812b360)
- [x] S2: no traceback from non-UTF-8 bytes on the other-drawings lookup. scan's messages now decode tag names with replacement (new helper `_text`), so scan raises DrawingsError and other_drawings_fingerprints skips that drawing (chosen: skip it, since a drawing that cannot be scanned cannot match a fingerprint). Checked every other strict decode on scan's paths: fill's namespace check `_bindings` also raised UnicodeDecodeError (a non-ASCII xmlns value in an ISO-8859-1 drawing) and now uses `_text`; the lookup's `git ls-files` names now use os.fsdecode (a non-UTF-8 tracked name raised); the qname decodes in `_set_content` and the refusal messages now use `_text` too. Tests that fail on the old code: test_bad_bytes_in_tag_name_raise_drawings_error, test_non_ascii_namespace_in_non_utf8_drawing_refuses, test_unreadable_other_drawing_is_skipped, test_tracked_file_name_not_utf8_is_handled — `scripts/drawings.py:900`, `:205`, `:230` (0d5914d)

### Checks
- `python3 -m unittest discover -s tests`: "Ran 118 tests in 5.944s" / "OK" (no skips).

### Noted, not changed
- `staged_paths` (`scripts/drawings.py:115`) still decodes staged names strictly, so staging a file whose name is not UTF-8 would stop the hook with a traceback. That path existed before this PR and is outside this finding.

## Local Review
**Status**: complete
**When**: 2026-12-08 13:31 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved
**Dispatch**: resumed (agent a3d31a4defbe827e9, resume 3 of 3)

**PR**: #5 at `b59acc4`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 1

Re-review of 0d5914d (S2 of the review at af2e74b) and the bookkeeping commits 812b360 and b59acc4; S1 was closed by the owner ("Keep current rule"). S2 is fixed: scan, _bindings and the _set_content messages decode drawing bytes with replacement, and the other-drawings lookup reads tracked names with os.fsdecode. Replacement decoding in _bindings changes no decision: the expected prefixes and URIs are ASCII, so a name or URI holding U+FFFD can never match one. The one defect left is the same class of strict decode, on the hook's first step, as judged on this PR (the whole script is new here). It is a one-line fix; nothing else remains.

Checks: `python3 -m unittest discover -s tests` ran 118 tests OK. `drawings.py check *.svg` exits 0. flake8 E/W/F shows only test-file E501/E741 (no project linter config; not listed). No GitHub reviews, comments or CI checks on b59acc4.

Specialists: a fresh Claude adversarial subagent on 0d5914d with the full files; Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete). Dropped as already ruled on, owner-decided or exotic: Codex's edit-during-render race, PNG CRC and IHDR checks, `r:resource` under a second prefix, the predictable `.fill-tmp`, the probe attribute name, an unreadable unrelated SVG (an OSError message, not a traceback), the plan's --follow and legacy-PNG wording (owner decisions on the timeline); Gemini's staged hand-edited PNG replaced on disk (the staged copy stays in the index), titles-key normalisation, non-standard prefixes, quoted `]` in a DTD, a file named `.svg`, the non-atomic PNG write, submodule and separate-git-dir clones.

### Findings
- [ ] (suggestion) `staged_paths` decodes staged names strictly. Staging any file whose name is not UTF-8 (`\xff.txt`, not only an SVG) makes check and the pre-commit hook stop with a UnicodeDecodeError traceback, so every commit is blocked while it is staged. Reproduced by the adversarial reviewer in a scratch repo; Gemini and Codex found it too. `os.fsdecode` there, as in other_drawings_fingerprints, fixes it; `repo_root` and `main_clone_root` decode the checkout path the same way (a non-UTF-8 checkout path only) — `scripts/drawings.py:115`, `:86`, `:91`

## Integrated Review
**Status**: complete
**When**: 2026-12-08 13:32 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Reviews-read**: none

**PR**: #5 at `b59acc4`
**Sources**: 1 (Local Review @ `b59acc4`; no GitHub reviews or comments; no CI)
**Cross-source confirmations**: 0
**CI**: none

Triage of the PR-mode Local Review at `b59acc4` (approved, 0 must-fix, 1 suggestion). No GitHub reviews, inline comments or conversation comments exist on the PR, and the repository has no CI by the owner's decision. Earlier Local Reviews (98dee72, 6fa2c71, 4035cee, 625ce30, af2e74b) are stale and were ruled on at their Checkpoints; the S1 overwrite-rule finding was closed by the owner ("Keep current rule") and is not re-listed.

The one open suggestion is valid: re-read `scripts/drawings.py:115`, where `staged_paths` still uses `p.decode()`, and reproduced it in a scratch repo (stage a file named `\xff.txt`, run `drawings.py check`: UnicodeDecodeError traceback). It is the same class of strict decode the owner chose to fix in S2, on the hook's first step, and `os.fsdecode` (already used by the other-drawings lookup at `:895`) is the one-line fix. `repo_root` (`:86`) and `main_clone_root` (`:91`) decode the checkout path strictly too; that only matters for a non-UTF-8 checkout path.

### Findings
- [x] (suggestion, Local Review @ `b59acc4`) `staged_paths` decodes staged file names strictly, so staging any file whose name is not UTF-8 makes `check` and the pre-commit hook stop with a UnicodeDecodeError traceback, blocking every commit while it is staged (reproduced). Use `os.fsdecode` as the other-drawings lookup does; the checkout-path decodes in `repo_root` and `main_clone_root` are the same class — `scripts/drawings.py:115`, `:86`, `:91`

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 13:37 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: findings
**Decision**: address

Owner's answer at the findings checkpoint (Integrated Review 71ace9f, one open suggestion): "Fix it, then merge" for staged_paths decoding staged file names strictly (scripts/drawings.py:115). Fix with os.fsdecode and a test; repo_root and main_clone_root (:86, :91) decode the checkout path the same way and are fixed alongside.

## Implementation
**Status**: complete
**When**: 2026-12-08 13:38 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a08d529b236a998cf, resume 2 of 3)

**PR**: #5 at `b0ff5d0`
**Addressed**: Integrated Review at `b59acc4` (2026-12-08 13:32 -05:00)
**Commits**: b0ff5d0

### Actions
- [x] Non-UTF-8 names: `staged_paths` now uses os.fsdecode, and `repo_root` / `main_clone_root` read git's path line through a new `_git_path` (os.fsdecode, trailing newline only). Sweep of every other decode of git output, tool output or file names: `first_commit_year` decodes ASCII with replacement (years only); the Inkscape `--version` probe reads with errors="replace"; `main` sets stdout to errors="backslashreplace", so fill's "complete, unchanged" line no longer fails on a name that is not UTF-8 (stderr already escapes). The remaining decodes already use replace or latin-1 and cannot raise. Tests that fail on the old code: test_staged_file_name_not_utf8_does_not_block (a staged `\xff.txt` beside a normal drawing commit), test_staged_drawing_name_not_utf8_is_reported, test_checkout_path_not_utf8, test_fill_prints_a_name_that_is_not_utf8 — `scripts/drawings.py:115`, `:86`, `:91` (b0ff5d0)

### Checks
- `python3 -m unittest discover -s tests`: "Ran 122 tests in 6.428s" / "OK" (no skips).

## Local Review
**Status**: complete
**When**: 2026-12-08 13:44 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved

**PR**: #5 at `db9affd`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 0

Re-review of b0ff5d0, which fixes the suggestion from the review at b59acc4 (non-UTF-8 names: staged_paths, repo_root, main_clone_root), plus a whole-PR pass. The fix is correct and complete. Staged names and checkout paths go through os.fsdecode and round-trip into git arguments, file opens and Path operations. `_git_path` strips only the line ending, so trailing spaces in a checkout path now survive. The year lookup and the Inkscape version probe decode with replacement. Stdout is set to backslashreplace behind a hasattr guard. The adversarial reviewer ran the real hook with a staged `caf\xe9.svg` under LC_ALL=C: it exported, stopped, and the commit passed once the PNGs were staged. Nothing remains to fix.

Checks: `python3 -m unittest discover -s tests` ran 122 tests, OK. `drawings.py check *.svg` exits 0. shellcheck --severity=warning is clean on the installer and the hook. flake8 E/W/F on drawings.py shows only W503 (Black style). No GitHub reviews, comments or CI on db9affd.

Specialists: a fresh Claude adversarial subagent on b0ff5d0 plus a skim of drawings.py; Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete).

Dropped, because they were already ruled on in earlier rounds: Codex's edit-during-render race, the predictable `.fill-tmp`, PNG CRC/IHDR checks, an unreadable unrelated SVG, and the plan's --follow rule; Gemini's staged hand-edited PNG replaced on disk, quoted `]` in a DTD, and the non-atomic PNG write.

Dropped as not defects or too unlikely to matter:
- The `git add` hint shows a non-UTF-8 name escaped. This is cosmetic, and that case crashed before.
- A UTF-16 SVG gets a clean refusal, not a traceback.
- `export` follows a symlinked PNG when run explicitly.
- An unexported PNG waits one more commit when a ready, unstaged PNG exists. This is the conservative stop as designed.
- The installer outside a repo exits 128 and writes nothing (reproduced).
- Absolute or `..` keys in the titles file, and a symlinked SVG at the root under the default fill.
- A worktree-scope core.hooksPath masking the local value.
- `a.svg` and `a.SVG` in one repo.
- A replacement notice is lost when a later render times out.

### Findings
- [ ] No issues found. LGTM.

## Integrated Review
**Status**: complete
**When**: 2026-12-08 13:45 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a37f3981624745fa8, resume 1 of 3)
**Reviews-read**: none

**PR**: #5 at `db9affd`
**Sources**: 1 (Local Review @ `db9affd`; no GitHub reviews or comments; no CI)
**Cross-source confirmations**: 0
**CI**: none

Triage of the PR-mode Local Review at `db9affd` (approved, 0 must-fix, 0 suggestions). The PR has no GitHub reviews, inline comments or conversation comments, and the repository has no CI by the owner's decision. The one open finding from the previous round (Integrated Review at `b59acc4`: `staged_paths` decoding staged names strictly) was fixed in b0ff5d0, as the owner decided at the findings checkpoint ("Fix it, then merge"). `staged_paths` (`scripts/drawings.py:121`) and the checkout-path reads (the new `_git_path`, `:82`) now use `os.fsdecode`. I re-ran this triage's earlier reproduction against the new code: with `\xff.txt` staged in a scratch repo, `drawings.py check` exits 0 with no traceback. Every earlier Local Review (98dee72 through b59acc4) is stale and has been ruled on at its Checkpoint. Nothing remains open.

### Findings

### False positives

## Local Review
**Status**: complete
**When**: 2026-12-08 13:50 -05:00
**By**: claude-code (claude-opus-5-5)
**Verdict**: changes-requested

**PR**: #5 at `2420ccc`
**Depth**: Deep (reason: cold read, cross-model only: codex, per handoff). Codex failed on the full PR diff (input 1,461,782 chars, limit 1,048,576). It then read the script's own prompt (PR title and URL, all 27 non-work-plan file diffs, the plan's Plan Context block, no review entries or findings) with only the deleted base64 photo data collapsed into placeholders: 10,772 deleted lines in mobile_lab.svg, nui.svg and nui-drix-nautilus.svg (159,487 chars). Codex exited 0.
**Must-fix**: 1 | **Suggestions**: 5

### Findings
- [x] (must-fix) With core.autocrlf=true (or eol=crlf), a fully staged SVG is reported as partly staged forever, and export fingerprints the CRLF disk bytes, not the index's; reproduced in a scratch repo — `scripts/drawings.py:1021`
- [x] (suggestion) install_hooks.sh sets core.hooksPath without looking for existing hooks in .git/hooks; they stop running silently (none in this clone) — `scripts/install_hooks.sh:40`
- [x] (suggestion) README says to stage a hand-edited PNG to protect it, but a staged PNG is skipped by the overwrite guard and the export overwrites the working copy (the index still holds the edit) — `scripts/drawings.py:943`
- [x] (suggestion) export writes the PNG in place, not by temp file and rename; a failed write leaves a truncated PNG — `scripts/drawings.py:836`
- [x] (suggestion) The licence check strips rdf:resource, so " https://creativecommons.org/licenses/by-sa/4.0/ " with spaces passes — `scripts/drawings.py:286`
- [x] (suggestion) Hidden tracing-photo layers removed from three drawings by an agent commit (b14927a), not in the plan; confirm the owner wants this drawing change — `mobile_lab.svg:68` (deferred: decided by the owner: he asked for it on 2026-12-08, "remove the trace photos from P2-P4" (hidden tracing-photo layers in mobile_lab.svg, nui.svg, nui-drix-nautilus.svg; renders verified pixel-identical before the change); no change)

## Implementation
**Status**: complete
**When**: 2026-12-08 13:56 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a08d529b236a998cf, resume 3 of 3)

**PR**: #5 at `19def7b`
**Addressed**: Local Review at `2420ccc` (2026-12-08 13:50 -05:00)
**Commits**: 371a4dd, be57264, 48ee756, 70e90a9, df8085f, 19def7b

### Actions
- [x] M1 (CRLF): new `matches_index` compares the working-tree file with the index as git sees it: `git hash-object` (git's own clean conversion: autocrlf, eol, filter attributes) against `git rev-parse :0:<path>`. Used by the partial-staging guard and for the working-tree PNG. The hook fingerprints the staged copy it has just checked matches the file (`export_png(..., staged=)`), and `fingerprint` reads CRLF as LF so a manual `export` under autocrlf agrees. Chosen over `git diff --quiet` because hashing is content-exact with no stat or racy-index dependence. No SVG in the repo holds a CR, so existing fingerprints are unchanged. Also `index_blob` reads `:0:<path>`, so a name like `1:x.svg` is not read as stage 1. Tests failing on the old code: test_ignores_crlf_line_ends, test_autocrlf_drawing_passes_after_export, test_eol_crlf_attribute_drawing_passes_after_export, test_manual_export_under_autocrlf_is_fresh, test_name_that_looks_like_an_index_stage (plus guard test_crlf_partial_staging_still_stops) — `scripts/drawings.py:1021`, `:836` (371a4dd)
- [x] S1: install_hooks.sh, when core.hooksPath is unset, lists executable non-`*.sample` files in `git rev-parse --git-path hooks` and stops without changing anything; already `scripts/hooks` is unchanged. README updated. Test failing on old code: test_refuses_when_git_dir_holds_an_active_hook (plus samples/non-executable and already-installed guards) — `scripts/install_hooks.sh:40` (be57264)
- [x] S2: before exporting, the hook notes PNGs whose staged copy differs from HEAD's; after the export it says they were replaced in the working tree only, that the staged copy is still in the index, and gives `git --literal-pathspecs restore -- <png>`. README no longer says staging protects a hand edit on disk. Test failing on old code: test_staged_png_edit_overwritten_on_disk_is_named — `scripts/drawings.py:943`, `README.md:57` (48ee756)
- [x] S3: export_png writes `.<name>.png.export-tmp` beside the PNG, keeps the old file's mode, and renames it into place; on failure the temp file is removed, the old PNG stays, and a DrawingsError is reported. Test failing on old code: test_failed_png_write_leaves_the_old_png — `scripts/drawings.py:836` (70e90a9)
- [x] S4: read_fields keeps rdf:resource as written (blank still reads as empty); the message quotes the value. README says "exactly". Tests: test_padded_licence_url_fails (fails on old code), test_blank_licence_url_is_empty — `scripts/drawings.py:286` (df8085f)
- [x] S5: tracing-photo layers removed from three drawings — `mobile_lab.svg:68` (deferred: decided by the owner, who asked for it on 2026-12-08, "remove the trace photos from P2-P4"; renders verified pixel-identical before the change; no change; box closed in 19def7b)

### Checks
- `python3 -m unittest discover -s tests`: "Ran 135 tests in 7.596s" / "OK" (no skips).
- `python3 scripts/drawings.py check *.svg` on the repository's drawings: exit 0.

## Local Review
**Status**: complete
**When**: 2026-12-08 14:02 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: approved
**Dispatch**: resumed (agent a996ec51ab4d7959a, resume 1 of 3)

**PR**: #5 at `25b5304`
**Depth**: Deep (reason: whole-PR diff, 29 files, over 14,000 lines changed; fix-round re-review classified on the whole diff)
**Must-fix**: 0 | **Suggestions**: 0

Re-review of the fixes for the cold-read review at 2420ccc (371a4dd, be57264, 48ee756, 70e90a9 and df8085f; 19def7b and 25b5304 are bookkeeping), plus a whole-PR pass. All five fixes are correct; nothing remains to fix.
- M1 (CRLF): `matches_index` hashes the file with git's own clean conversion and compares it to `:0:<path>`. The hook fingerprints the staged blob, and `fingerprint` reads CRLF as LF. No SVG in the repo holds a CR, and `drawings.py check *.svg` exits 0, so no existing PNG's freshness changes. XML parsers normalise CRLF anyway, so the render is unchanged. Names with `~`, `^{}`, `@{}`, `:`, a leading `-` or a space resolve correctly through `:0:` and `hash-object --` (tested). Under autocrlf and under an `ident` attribute, the export-stage-commit flow completes (reproduced by the adversarial reviewer).
- S1: the installer refuses while the git directory holds executable hooks that are not samples. In a linked worktree `--git-path hooks` resolves to the shared hooks directory. It works under dash, and a missing hooks directory installs cleanly.
- S2: staged PNG edits that the export replaced on disk are named, with a restore command.
- S3: the PNG is written to a temporary file and renamed into place. The mode is kept; on failure the temporary file is removed and the old PNG stays.
- S4: a padded licence URL fails, and the message quotes the value.

Checks: `python3 -m unittest discover -s tests` ran 135 tests, OK. `drawings.py check *.svg` exits 0. shellcheck --severity=warning is clean on the installer and the hook. flake8 E/F on drawings.py is clean. No GitHub reviews, comments or CI on 25b5304.

Specialists: a fresh Claude adversarial subagent on 371a4dd..df8085f (scratch-repo reproductions); Gemini on the full PR diff (complete); Codex on the code diff since b14927a (complete). S5 (tracing photos) is owner-decided and was not reopened.

Dropped as already ruled on: the predictable temporary-file name (same class as `.fill-tmp`), the edit-during-render race and the TOCTOU between check and export, PNG IHDR/CRC checks, worktree- or command-scope core.hooksPath, alternate namespace prefixes, `]` in a DTD, a file named `.svg`, submodules, --follow, and titles-key normalisation.

Dropped as not defects or too unlikely to matter:
- Codex: a clean filter that changes how an SVG renders, such as its width, would make `matches_index` equal while the PNG renders the disk copy. No filter is assigned to `*.svg` (no .gitattributes). An LFS pointer would fail the metadata check before any export.
- Gemini: a UTF-16 SVG with a BOM gets a clean refusal.
- Gemini: the regex attribute scan fails safe through fill's round-trip check.
- Gemini: one ready PNG makes the commit stop before exporting the others. This is the conservative stop as designed.
- Gemini: hints with root-relative paths when committing from a subdirectory; the drawings are at the root.
- Gemini: shallow-clone years, `--titles ""`, and Python older than 3.11 (documented).
- Adversarial reviewer: a tracked symlinked PNG is refused; this is a deliberate guard.
- Adversarial reviewer: Inkscape may write an http licence URL. The https rule predates this round and the message is explicit.

### Findings
- [ ] No issues found. LGTM.

## Integrated Review
**Status**: complete
**When**: 2026-12-08 14:03 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Dispatch**: resumed (agent a37f3981624745fa8, resume 2 of 3)
**Reviews-read**: none

**PR**: #5 at `25b5304`
**Sources**: 1 (Local Review @ `25b5304`; no GitHub reviews or comments; no CI)
**Cross-source confirmations**: 0
**CI**: none

This triage covers two reviews. The first is the cold-read Local Review at `2420ccc`: changes-requested, with one must-fix (M1) and five suggestions (S1–S5). The second is the PR-mode Local Review at `25b5304`, which re-reviewed the fixes: approved, with nothing open.

How each finding was closed:
- **M1** (CRLF partial staging and fingerprint): fixed in 371a4dd.
- **S1** (installer silently disabling existing hooks): fixed in be57264.
- **S2** (a staged PNG edit replaced on disk): fixed in 48ee756.
- **S3** (in-place PNG write): fixed in 70e90a9.
- **S4** (a padded licence URL passing): fixed in df8085f.
- **S5** (tracing-photo layers removed): closed with no change, because the owner asked for it on 2026-12-08.

The re-review at `25b5304` checked each fix, with scratch-repo reproductions for M1 and S1. The PR has no GitHub reviews, inline comments or conversation comments, and the repository has no CI by the owner's decision. All earlier Local Reviews (98dee72 through b59acc4) are stale and have been ruled on at their Checkpoints. Every box in the `2420ccc` review is closed. I re-ran the checks at this head: `python3 -m unittest discover -s tests` ran 135 tests OK, and `drawings.py check *.svg` exits 0. Nothing remains open.

### Findings

### False positives

## Checkpoint
**Status**: complete
**When**: 2026-12-08 14:12 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Decided-by**: owner
**After**: merge
**Decision**: merge

Owner's answer at the merge checkpoint (Integrated Review 16722ec, no open findings; cold read ae29c20 done and its findings fixed; final PR-mode review b9df17a approved): "merge, but not squash". merge_pr.sh merges with gh's --merge strategy (a merge commit), which matches.
