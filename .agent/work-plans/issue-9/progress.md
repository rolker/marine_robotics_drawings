---
issue: 9
---

# Issue #9 — Pre-commit hook fills metadata, asks for titles and stages PNGs itself

## Local Review
**Status**: complete
**When**: 2026-12-10 10:02 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: changes-requested

**PR**: #10 at `56f6eed`
**Depth**: Deep (reason: 704 changed lines)
**Must-fix**: 4 | **Suggestions**: 4

### Findings
- [x] (must-fix) SVG edited while the title prompt waits is committed unstaged; re-check matches_index after the last question, before writing — `scripts/drawings.py:fill_staged` — fixed in 76a3281
- [x] (must-fix) Fill writes and stages SVGs before the export preflight (partial, unstaged PNG, Inkscape missing); a later stop leaves filled+staged SVGs, contradicting README/PR "stopped commit leaves every drawing as it was" — `scripts/drawings.py:check` — fixed in 76a3281
- [x] (must-fix) A `ready` PNG is staged over a staged hand-edited PNG on retry (staged_edits only covers to_export) — `scripts/drawings.py:check` — fixed in 76a3281
- [x] (must-fix, pre-existing) Under `git commit -a`, an unstaged PNG edit is exported over on disk, then the commit stops and git drops index.lock: the edit is lost; refuse before exporting over staged PNG edits — `scripts/drawings.py:check` — fixed in 76a3281
- [ ] (suggestion, owner call) Conflicted-merge commit: hook fills/exports drawings from the merged branch (skip fixing when MERGE_HEAD/CHERRY_PICK_HEAD exists?) — `scripts/drawings.py:check`
- [ ] (suggestion) ask_title: escape control chars in the displayed file name; non-UTF-8 answer silently becomes U+FFFD; Ctrl-D after text doesn't end input — `scripts/drawings.py:ask_title`
- [ ] (suggestion, pre-existing) Temporary write path is predictable (.name.fill-tmp); create it exclusively — `scripts/drawings.py:write_file`
- [ ] (suggestion, pre-existing) name.svg and name.SVG staged together export to the same PNG — `scripts/drawings.py:check`

## Local Review
**Status**: complete
**When**: 2026-12-10 10:15 -05:00
**By**: Claude Code Agent (claude-opus-5-5)
**Verdict**: changes-requested

**PR**: #10 at `18d0b52`
**Depth**: Deep (reason: whole-PR diff 1035 changed lines; fix-round re-review)
**Must-fix**: 3 | **Suggestions**: 5

### Findings
- [ ] (must-fix) Exporting a stale drawing saved after the checks (e.g. during another drawing's title prompt) renders the unstaged disk version but stamps the staged fingerprint: a PNG not matching the committed SVG is committed and later checks can't see it. export_png should refuse when disk != staged — `scripts/drawings.py:export_png`
- [ ] (must-fix) Rollback after a failed export restores the pre-fill bytes unconditionally, overwriting a save made during the export (the very case export_png aborts on). Restore only files still holding what the hook wrote — `scripts/drawings.py:unfill`
- [ ] (must-fix) Final `git add` of the PNGs is outside the rollback; an ignored PNG path (not pre-checked) stops the commit with filled SVGs staged, contradicting the README. Reproduced — `scripts/drawings.py:check`
- [ ] (suggestion) After an aborted commit (empty message), the hook-staged PNG counts as a "staged edit" and the next commit stops; treat a staged PNG carrying a valid own fingerprint as replaceable — `scripts/drawings.py:staged_png_edits`
- [ ] (suggestion) Ctrl-C during an export leaves filled SVGs staged (no rollback on interrupt) — `scripts/drawings.py:check`
- [ ] (suggestion, pre-existing) Tracked PNG with an unstaged hand edit that keeps the fingerprint chunk is replaced silently (`replaced`) — `scripts/drawings.py:unstaged_pngs`
- [ ] (suggestion) ask_title: no timeout; reads may take several lines at once on a non-canonical tty; leftover .fill-tmp/.export-tmp not gitignored — `scripts/drawings.py:ask_title`
- [ ] (suggestion, pre-existing) predictable temp path; name.svg/name.SVG collide on one PNG — `scripts/drawings.py:write_file`
