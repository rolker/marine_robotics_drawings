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
