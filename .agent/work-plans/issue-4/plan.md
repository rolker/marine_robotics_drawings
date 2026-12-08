# Plan: Automate PNG export and check SVG author, copyright and licence metadata

## Issue

https://github.com/rolker/marine_robotics_drawings/issues/4

## Context

PNGs are exported by hand from Inkscape. None of the 16 SVGs has creator, rights, date or licence in its metadata, and every `dc:title` is empty (`nautilus.svg` has the self-closing `<dc:title />`). Two in-progress drawings in other worktrees have no `<metadata>` element at all. Owner decisions (2026-12-08): pre-commit only (no CI); SVG fingerprint stored in the PNG; 300 DPI everywhere; the script inserts the metadata block into existing SVGs; titles are supplied to the fill command by the owner (not typed in Inkscape, because an Inkscape save changes bytes outside `<metadata>` and would stale the fingerprint); the hook re-exports stale PNGs headlessly then stops the commit; plain git hook with an install script; the agent runs the backfill in this PR. Parked: no contributor field; README (c) line later; existing PNGs kept as exported.

Scripts touch SVG metadata only, never shapes, layout or styling.

## Approach

All code is Python 3 standard library (`xml.etree`, `tomllib`, `hashlib`, `zlib`, `struct`, `subprocess`); no pip, no `.venv`, no pre-commit framework. One module `scripts/drawings.py` with three subcommands, plus a versioned git hook.

1. **Author file** - `author.toml` at the main clone's root: `Path(git rev-parse --git-common-dir).resolve().parent` (run with the same cwd as Python), so every worktree finds the same file. Format:
   ```toml
   creator = "Roland Arsenault"
   rights  = "Copyright Roland Arsenault"
   ```
   `rights` is shared by every drawing, so it carries **no year**; the year is the per-file `dc:date`. Never read `git config user.name`. Add `/author.toml` to `.gitignore`. No example file committed (the README shows the example). The implementation never creates or edits `author.toml`.
2. **Titles file** - `fill --titles <path>` reads a TOML file mapping each SVG file name to its title:
   ```toml
   [titles]
   "ben.svg" = "BEN autonomous vehicle, side view"
   "ben_top.svg" = "BEN autonomous vehicle, top view"
   ```
   (all 16 `*.svg` names, one line each). Rules: fill never invents a title; a title is written only into an empty `dc:title`; an existing non-empty title is never overwritten; keys that match no SVG, or an empty title string, are errors. If any SVG being filled has an empty title and no entry in the titles file (or `--titles` is not given), fill stamps nothing and exits non-zero listing the missing names. The file is read-only input, lives outside the repo (or untracked), and is never committed.
3. **`drawings.py fill [--titles path] [files...]`** - fills only empty fields, never overwrites. "Empty" means absent, `<x/>`, `<x></x>`, or whitespace-only, for every field (F3):
   - `dc:creator` (`cc:Agent`/`dc:title` form Inkscape uses) and `dc:rights` from the author file; `dc:date` = year of the file's first commit (`git log --diff-filter=A --follow --format=%ad --date=format:%Y`, last line; current year for a file not yet committed); `cc:license rdf:resource="https://creativecommons.org/licenses/by-sa/4.0/"` from a constant in the script (repo policy); `dc:title` from the titles file.
   - Edits are **text insertion/replacement inside** the existing `<metadata>`/`<cc:Work>` block, not a re-serialisation, so bytes outside metadata do not change. If `<metadata>` or `<cc:Work>` is absent, the whole block is inserted before the first element after `<svg ...>`'s opening tag, declaring missing `dc`/`cc`/`rdf` namespaces. After writing, the file is re-parsed and the content outside `<metadata>` compared with the original; a mismatch aborts without writing.
   - If the author file is missing and a creator/rights field needs filling: stamp nothing, exit non-zero, print instructions (path expected, the two fields, an example).
4. **`drawings.py export [files...]`** - for `<name>.svg` run `inkscape --export-type=png --export-filename=<name>.png --export-dpi=300 --export-area-page <name>.svg` (headless CLI, never a window; the stored `inkscape:export-filename` is ignored because the target is always passed, so `no_gps_underwater_wide.svg` writes `no_gps_underwater_wide.png`). Then insert a `tEXt` chunk (keyword `drawings-svg-sha256`) before the first `IDAT`, rewriting CRCs with `zlib.crc32`. Checks `inkscape --version` is 1.x first; not installed or not 1.x is a clear error.
5. **Fingerprint** - sha256 of the SVG bytes with the `<metadata>...</metadata>` element removed. A metadata-only change made by `fill` does not stale a PNG. (An Inkscape GUI save does change bytes outside metadata, so a later Inkscape edit re-exports; that is intended.)
6. **`drawings.py check [files...]`** - the hook's logic, over staged `*.svg` only (`git diff --cached --name-only --diff-filter=ACM`). SVGs and PNGs are both read from the index (`git show :<path>`), so the index is what is verified. SVGs not in the commit are never examined. For each staged SVG:
   - **Metadata**: fails, naming the fix, if title, creator, rights, date or licence is empty, or the licence `rdf:resource` is not exactly the CC BY-SA 4.0 URL (F5). The message tells the owner to run `fill` (with `--titles` and the author file) or edit in Inkscape; the hook never runs fill.
   - **PNG state** of `<name>.png` in the index: *fresh* if it has a fingerprint equal to the staged SVG's; *stale* if it has a different one, or is absent from the index; *kept* if it has no fingerprint (old PNG) and the staged SVG's fingerprint equals the fingerprint of the SVG in HEAD (drawing unchanged since the PNG was committed); an unfingerprinted PNG with a changed or new SVG is stale.
   - Staged PNGs without a staged SVG are not compared (known gap, stated in the README).
   - Fails if `author.toml` is staged (single path test).
7. **Hook behaviour** - `scripts/hooks/pre-commit` (shell, calls `python3 scripts/drawings.py check --export`). Order: metadata failures stop the commit first, with instructions, and nothing is exported (a failing file is not exported). For stale PNGs: if the working-tree SVG differs from the staged one (partial staging), stop and say to stage or stash the rest, since export reads the file on disk. Otherwise export each stale PNG (headless Inkscape), then stop the commit with a message listing the PNGs to `git add`; re-running commit then passes. The hook never runs `git add` and never stages anything. If Inkscape is missing or not 1.x, it fails with instructions (install Inkscape 1.x, or run `drawings.py export` elsewhere). `check` without `--export` (used by tests, and by anyone wanting a dry run) only reports.
8. **`scripts/install_hooks.sh`** runs `git config core.hooksPath scripts/hooks` (shared repository config, so the main clone and all worktrees pick it up once they have this branch). Refuses with a message if a different `core.hooksPath` is already set. One-time manual step per clone, documented in the README. Not installing the hook means nothing checks (no CI, by decision).
9. **Tests** (`tests/test_drawings.py`, stdlib `unittest`, run from a clean shell with `python3 -m unittest discover -s tests`). `drawings.py` is loaded with `importlib.util.spec_from_file_location` (scripts is not a package). Temporary git repos live in `tempfile.TemporaryDirectory` and set their own identity (`git -c user.name=t -c user.email=t@example.invalid`, `GIT_CONFIG_GLOBAL=/dev/null`) so nothing depends on the environment. Cases:
   - fill: block inserted when `<metadata>` is absent; fields empty as absent, `<x/>`, `<x></x>` and whitespace-only are each filled; existing creator and existing title not overwritten; title taken from the titles file; missing title entry, unknown key, or empty title string writes nothing; non-metadata bytes unchanged; year from first commit of a file with a later edit; missing author file refuses and writes nothing.
   - author file found from a linked worktree via the common dir; `git config user.name` ignored.
   - fingerprint ignores metadata edits, changes on a shape edit.
   - PNG tEXt insert/read round trip on a synthetic PNG: CRCs valid, decodable by `zlib`, chunk before IDAT.
   - check: each metadata failure, wrong licence URL, missing PNG, stale PNG, fresh PNG, kept old PNG (drawing unchanged vs HEAD) passing, old PNG with changed or new SVG failing, PNG read from the index not the working tree, `author.toml` staged refused, only staged SVGs examined.
   - hook flow (fake `inkscape` script on PATH in the temp dir): stale PNG gets exported and the commit stops listing it, nothing staged by the hook, a second commit after `git add` passes; metadata failure exports nothing; missing Inkscape fails with instructions; partial-staging case stops.
   - export: `skipUnless` Inkscape 1.x, exporting a tiny SVG to a PNG at 300 DPI with fingerprint, and the `_wide` name case. Run once locally here.
10. **Backfill (its own commit in this PR, after the code commit)** - done by the implementing agent only when the two owner inputs below exist. Steps: verify `author.toml` exists at the main clone root and the titles file exists with an entry for each of the 16 SVGs; if either is missing, **stop and report** (never create or edit `author.toml`, never invent titles). Then run `fill --titles <path>` on the 16 SVGs, run `export` for `satellite.svg` only (it has no PNG) and add `satellite.png`, install the hook locally and confirm `check` passes on the commit. Commit the 16 SVGs plus `satellite.png` as one separate commit. The 15 existing PNGs stay as exported (no fingerprint, drawing unchanged, so they pass the "kept" rule). Titles are not typed in Inkscape.
11. **Docs** - README: author file path, fields and example (no year in `rights`); the `--titles` format; hook install command; fill/export/check commands; fingerprint rule and that an Inkscape save re-exports; that the hook exports PNGs then stops so they can be staged; and that without the hook nothing checks. Update `.agents/README.md` ("Export pipeline: Not built yet", "Build & Test: no test", layout tree) to describe the scripts and the test command. The README (c) line is left alone (parked). The workspace's `test=none` project setting lives in the workspace repo and is not part of this plan.

## What the owner must provide before the backfill step

1. **`author.toml`** at the main clone root (`/home/roland/src/marine_robotics_drawings/author.toml`; gitignored, never committed):
   ```toml
   creator = "Roland Arsenault"
   rights  = "Copyright Roland Arsenault"
   ```
   Two string fields, both required, no year in `rights`.
2. **Titles file** (any path, for example `~/drawing_titles.toml`, kept out of the repo):
   ```toml
   [titles]
   "annotated_drix_image.svg" = "..."
   "ben.svg" = "..."
   # ...one line for each of the 16 SVGs
   ```
   Keys are the SVG file names as in the repo root; values are non-empty plain text.

## Files to Change

| File | Change |
|------|--------|
| `scripts/drawings.py` | New: fill (with `--titles`), export, check subcommands and helpers |
| `scripts/hooks/pre-commit` | New (`chmod +x`): runs the check, exports stale PNGs, stops the commit |
| `scripts/install_hooks.sh` | New (`chmod +x`): sets `core.hooksPath` |
| `tests/test_drawings.py` | New: tests listed in step 9 |
| `.gitignore` | Add `/author.toml` |
| `README.md` | Author file, titles format, hook install, commands |
| `.agents/README.md` | Update pipeline, build/test and layout sections |
| 16 `*.svg`, `satellite.png` | Backfill commit: `<metadata>` fields only, plus the missing PNG (separate commit) |

## Prior Art

Looked at Inkscape 1.2.2's own CLI (`--export-dpi`, `--export-area-page`, `--export-filename`) and used as is; Inkscape can also write PNG metadata/DPI itself but not an arbitrary fingerprint, hence the small `tEXt` insertion. The `pre-commit` framework was considered and rejected: not installed, would need a venv, and one local hook does not need it. Existing SVG `<metadata>` blocks (Inkscape/CC RDF form) are the model for inserted blocks. Nothing else existing in the repo.

## Serves

Project has no goals or design document: none. In plain terms, it keeps each drawing's PNG and its authorship and licence metadata trustworthy.

## Design Picture

No change to the design picture. The project has no design document.

## Principles Self-Check

| Principle | Consideration |
|---|---|
| Enforce what matters, as simply as possible | One stdlib script, one hook; the hook exports stale PNGs but never stages or rewrites a commit |
| Only what's needed | No CI, no prompt, no contributor field, no example file, no framework |
| A change includes its consequences | README, agent guide, `.gitignore` updated in the same change |
| Leave a trail | Decisions already recorded on the issue; plan cites them |

## ADR Compliance

| ADR | Triggered | How addressed |
|---|---|---|
| ADR-0004 / ADR-0005 (enforcement layering) | Yes, partly | Owner chose the local hook layer only; the missing CI backstop is a recorded decision, noted in the README |
| Others | No | Not applicable to a drawings repo |

## Consequences

| If we change... | Also update... | Included in plan? |
|---|---|---|
| SVG metadata | PNG fingerprint ignores metadata | Yes (step 5) |
| New scripts | README and agent guide | Yes (step 11) |
| `.gitignore` | Author file entry | Yes |
| Existing PNGs | Kept as exported via the "kept" rule | Yes (step 6) |
| `satellite.svg` backfill | `satellite.png` exported in the same commit | Yes (step 10) |
| Workspace `test=none` setting | Outside this repo | No, raised by the host separately |
| README (c) line | Later, with first outside contribution | No, parked |

## Open Questions

None blocking. Implementation depends on the two owner inputs above (author file, titles file) only for the backfill step; the code, tests, hook and docs can be done without them.

## Estimated Scope

One branch, two commits at least: (1) scripts, tests, hook, docs; (2) backfill of the 16 SVGs plus `satellite.png`, once the owner has provided the author file and titles.
