# Plan: Automate PNG export and check SVG author, copyright and licence metadata

## Issue

https://github.com/rolker/marine_robotics_drawings/issues/4

## Context

PNGs are exported by hand from Inkscape. None of the 16 SVGs has creator, rights, date or licence in its metadata, and every `dc:title` is empty. Two in-progress drawings in other worktrees have no `<metadata>` element at all. Owner decisions (2026-12-08): pre-commit only (no CI); SVG fingerprint stored in the PNG; 300 DPI everywhere; the script inserts the metadata block into existing SVGs and the author types titles in Inkscape. Parked: missing author file stops the hook with instructions; existing PNGs kept as exported; no contributor field; README (c) line later.

Scripts touch SVG metadata only, never shapes, layout or styling.

## Approach

All code is Python 3 standard library (`xml.etree`, `tomllib`, `hashlib`, `zlib`, `struct`, `subprocess`); no pip, no `.venv`, no pre-commit framework. One module `scripts/drawings.py` with three subcommands, plus a versioned git hook.

1. **Author file lookup** — `author.toml` at the main clone's root: `Path(git rev-parse --git-common-dir).resolve().parent`, so every worktree finds the same file. Fields: `creator`, `rights`. Never read `git config user.name`. Add `/author.toml` to `.gitignore`. No example file committed.
2. **`drawings.py fill [files...]`** — for each SVG, fill only empty fields, never overwrite:
   - `dc:creator` (`cc:Agent`/`dc:title` form Inkscape uses), `dc:rights`, from the author file; `dc:date` = year of the file's first commit (`git log --diff-filter=A --follow --format=%ad --date=format:%Y`, last line; current year for a file not yet committed); `cc:license rdf:resource="https://creativecommons.org/licenses/by-sa/4.0/"` as a constant in the script (repo policy); `dc:title` is never filled.
   - Edits are made as **text insertion** into the existing `<metadata>`/`<cc:Work>` block, not by re-serialising the XML, so the drawing's bytes outside metadata do not change. If `<metadata>` or `<cc:Work>` is absent, the whole block is inserted before the first element after `<svg ...>`'s opening tag, declaring missing `dc`/`cc`/`rdf` namespaces on that insertion. After writing, the file is re-parsed and the content outside `<metadata>` is compared with the original; a mismatch aborts without writing.
   - If the author file is missing and a creator/rights field needs filling: stamp nothing, exit non-zero, print instructions (the path expected, the two fields, a one-line example).
3. **`drawings.py export [files...]`** — for `<name>.svg` run `inkscape --export-type=png --export-filename=<name>.png --export-dpi=300 --export-area-page <name>.svg` (headless CLI, never a GUI; the stored `inkscape:export-filename` is ignored because it is always passed explicitly, so `no_gps_underwater_wide.svg` writes `no_gps_underwater_wide.png`). Then insert a `tEXt` chunk (keyword `drawings-svg-sha256`) before the first `IDAT`, rewriting CRCs with `zlib.crc32`. Checks `inkscape --version` is 1.x first.
4. **Fingerprint definition** — sha256 of the SVG bytes with the `<metadata>...</metadata>` element removed. Reason: a metadata-only edit (the backfill, a title typed later) does not change the picture, so it must not force a PNG re-export; any drawing change does.
5. **`drawings.py check [files...]`** — run by the hook on staged `*.svg` only (files from `git diff --cached --name-only --diff-filter=ACM`, read from the index with `git show :file`, so the index is what is verified). For each staged SVG, fail with a message naming the fix when:
   - any of title, creator, rights, date, licence is missing or empty;
   - `<name>.png` is not also in the commit's tree (staged or already in HEAD) and is missing;
   - the PNG is fingerprinted and the fingerprint differs from the staged SVG's;
   - the PNG has **no fingerprint** (an old PNG): it passes only if the staged SVG's fingerprint equals the fingerprint of the SVG in HEAD (drawing unchanged since the PNG was last committed, so the PNG is kept as exported). A new SVG (no HEAD version), or a changed drawing, with an unfingerprinted PNG fails and asks for `export`.
   - Staged PNGs without a staged SVG are not checked. SVGs not in the commit are never checked, so unrelated old files do not block commits.
   - Also fails if `author.toml` is staged (single path test).
   - The check never needs Inkscape, only the staged files and git.
6. **`scripts/hooks/pre-commit`** (shell, calls `python3 scripts/drawings.py check`) and **`scripts/install_hooks.sh`**, which runs `git config core.hooksPath scripts/hooks` (stored in the shared repository config, so main clone and all worktrees pick it up; each checkout has `scripts/hooks` once it has this branch merged). Refuses with a message if a different `core.hooksPath` is already set. Install is a one-time manual step per clone; documented in the README. Not installing the hook means nothing checks (no CI, by decision).
7. **Backfill** — run `fill` on the 16 SVGs after the author file exists; commit separately from code. The fingerprint rule above lets the 15 existing PNGs stay as exported. Titles are typed by the author in Inkscape afterwards; until then the hook blocks commits of those SVGs, which is the intended pressure. (Open question Q1.)
8. **Tests** (`tests/test_drawings.py`, stdlib `unittest`, run with `python3 -m unittest discover -s tests`; temp git repos created in `tempfile`, removed on exit):
   - fill: block inserted when `<metadata>` is absent; existing creator not overwritten; empty ones filled; title untouched; non-metadata bytes unchanged; year from first commit of a file with a later edit; missing author file refuses and writes nothing.
   - author file found from a linked worktree via common dir; `git config user.name` is ignored.
   - fingerprint ignores metadata edits, changes on a shape edit.
   - PNG tEXt insert/read round trip on a synthetic PNG, still valid (CRC, decodable by `zlib`), chunk before IDAT.
   - check: each failure case in step 5, including old unfingerprinted PNG passing when the drawing is unchanged vs HEAD and failing when changed or new; `author.toml` staged refused; only staged SVGs examined.
   - export: skipped (`skipUnless` Inkscape 1.x) test exporting a tiny SVG to a PNG at 300 DPI with fingerprint, and the `_wide` name case. Run once locally here.
9. **Docs** — README: author file path and fields, hook install command, the fill/export/check commands, and the fingerprint rule. Update `.agents/README.md` ("Export pipeline: Not built yet", "Build & Test: no test", layout tree). The README (c) line is left alone (parked).

## Files to Change

| File | Change |
|------|--------|
| `scripts/drawings.py` | New: fill, export, check subcommands and helpers |
| `scripts/hooks/pre-commit` | New (`chmod +x`): runs the check |
| `scripts/install_hooks.sh` | New (`chmod +x`): sets `core.hooksPath` |
| `tests/test_drawings.py` | New: tests listed in step 8 |
| `.gitignore` | Add `/author.toml` |
| `README.md` | Author file, hook install, commands |
| `.agents/README.md` | Update pipeline, build/test and layout sections |
| 16 `*.svg` | Backfill commit: `<metadata>` fields only (separate commit) |

## Prior Art

Looked at Inkscape 1.2.2's own CLI (`--export-dpi`, `--export-area-page`, `--export-filename`) and used as is; Inkscape can also write PNG metadata/DPI itself but not an arbitrary fingerprint, hence the small `tEXt` insertion. The `pre-commit` framework was considered and rejected: not installed, would need a venv, and one local hook does not need it. Existing SVG `<metadata>` blocks (Inkscape/CC RDF form) are the model for inserted blocks. Nothing else existing in the repo.

## Serves

Project has no goals or design document: none. In plain terms, it keeps each drawing's PNG and its authorship and licence metadata trustworthy.

## Design Picture

No change to the design picture. The project has no design document.

## Principles Self-Check

| Principle | Consideration |
|---|---|
| Enforce what matters, as simply as possible | One stdlib script, one hook; the hook only checks, never rewrites a commit |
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
| SVG metadata | PNG fingerprint rule must ignore metadata | Yes (step 4) |
| New scripts | README and agent guide | Yes (step 9) |
| `.gitignore` | Author file entry | Yes |
| Existing PNGs | Kept as exported (parked) | Yes, via step 5 rule |
| README (c) line | Later, with first outside contribution | No, parked |

## Open Questions

- **Q1** The 16 backfilled SVGs fail the hook until their titles are typed. Should the backfill commit be made only after titles are in (one commit per drawing), or may it go in first with the hook not yet installed? Recommendation: titles first, then backfill and hook install.
- **Q2** Fingerprint excludes `<metadata>` so the old PNGs need no re-export. Confirm that is wanted rather than a plain whole-file hash that forces all 15 PNGs to be re-exported at 300 DPI on the backfill. Recommendation: exclude metadata.
- **Q3** Plain git hook with `core.hooksPath` instead of the `pre-commit` framework. Confirm. Recommendation: plain hook.
- **Q4** `satellite.svg` has no PNG: it will fail the check once it is next changed until exported. Fine?

## Estimated Scope

Two PRs or one branch with two commits: (1) scripts, tests, hook, docs; (2) backfill of the SVG metadata once the author file exists and titles are typed.
