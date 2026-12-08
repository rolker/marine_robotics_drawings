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
