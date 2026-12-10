# Marine Robotics Drawings

Simple vector diagrams created using inkscape of marine robotics concepts and vehicles.

![BEN top view](ben_top.svg)

Marine Robotics Drawings © 2022 by Roland Arsenault is licensed under Attribution-ShareAlike 4.0 International

## Metadata and PNG exports

Each drawing is an Inkscape SVG with a PNG export beside it (`<name>.svg`,
`<name>.png`). `scripts/drawings.py` keeps the two in step and checks that every
drawing carries its title, creator, rights, date and licence. It uses only the
Python 3.11+ standard library; exporting needs Inkscape 1.x on `PATH` (it runs
headless, no window opens). The scripts change SVG metadata only, never the
drawing itself.

### Install the pre-commit hook (once per clone)

```sh
scripts/install_hooks.sh
```

This sets `core.hooksPath` to `scripts/hooks` in the clone's shared git config,
so the main clone and its worktrees all use the hook (a worktree needs a branch
that contains `scripts/hooks`). It refuses to change a `core.hooksPath` that is
already set to something else, and says how to proceed for the config that
holds it (this clone's, or a global one that a clone setting would
override). It also refuses while the git directory's own `hooks` folder holds
an active hook (an executable file that is not a `*.sample`), since setting
`core.hooksPath` would silently stop it, and lists them. There is no CI check: without the hook installed, nothing checks a
commit.

### What the hook does

On each commit it looks only at the staged SVGs, as staged, fixes what it
can, stages the result and lets the commit go on:

1. A staged `author.toml` stops the commit, even with no SVG staged.
2. A staged SVG with a licence other than exactly
   `https://creativecommons.org/licenses/by-sa/4.0/` (no surrounding spaces),
   or that cannot be read, stops the commit with instructions. Nothing is
   written or exported.
3. A staged SVG with an empty creator, rights, date or licence is filled the
   way `fill` (below) fills it: creator and rights from `author.toml`, the
   date from the drawing's first commit, the licence fixed. An empty title is
   asked for on the terminal (`Title for name.svg (empty to stop the
   commit):`). The filled SVG is staged and the commit goes on. The hook
   writes nothing, and stops the commit, when:
   - there is no terminal to ask on (a GUI git client, say), or the answer is
     empty: run `fill` with a titles file, or set the title in Inkscape
     (File > Document Properties > Metadata), and commit again;
   - `author.toml` is missing when creator or rights need filling;
   - the SVG on disk differs from the staged one: stage or stash the rest
     first, since the hook edits the file on disk;
   - the SVG changes on disk while the hook waits for a title (saved in
     Inkscape, say): stage it and commit again.

   Every check that can stop the commit, these and the PNG checks in 4
   (Inkscape installed and ignore rules included), runs before the hook asks
   or writes anything. The writes are all or nothing: if writing one drawing
   fails, or an export or the final staging of the PNGs fails after the
   fill, the filled drawings are put back on disk and in the index as they
   were. A stopped commit leaves the drawings as they were, with two
   exceptions: a drawing saved again in Inkscape after the hook filled it
   (during the export) is your newer version, so it is left as saved, with
   its filled copy still staged, and the hook names it; and a PNG exported
   before a later export failed may be left on disk, unstaged, and the next
   commit stages it as already exported.
4. If a staged SVG's PNG is missing or out of date, the hook exports it with
   headless Inkscape (page area, 300 DPI), stages it and lets the commit go
   on, listing the PNGs it staged. Look at them after the commit; if one is
   wrong, fix the drawing and commit again (or `git commit --amend`). If the
   SVG on disk differs from the staged one, it stops without exporting:
   stage or stash the rest first, since the export reads the file on disk.
   This is checked again at the export itself, so a drawing saved while the
   hook waits for another drawing's title is not exported either. A PNG
   whose path an ignore rule matches stops the commit too, since `git add`
   would refuse it; the hook names the rule.
   It compares them as git does, so line ends that `core.autocrlf` or an
   `eol` attribute converts are not a difference. A PNG on disk with changes
   that are not staged (or an untracked one) is handled by its fingerprint
   (below):
   - it carries the staged drawing's fingerprint: it is already exported, and
     is staged without exporting again;
   - it carries another fingerprint, from an earlier export: the hook
     replaces it with a new export and says so. The fingerprint is a hash of
     the drawing's content, not its name, so the hook cannot prove the PNG
     came from this drawing; it treats any PNG that holds a fingerprint as
     its own output, unless the fingerprint matches another drawing in the
     repository as it is now. A PNG edited by hand in a program that keeps
     PNG text chunks still carries its fingerprint and would be replaced;
   - it has no fingerprint, matches another drawing, or is not a readable
     PNG file (a symlink, say): the hook stops without exporting rather than
     overwrite it.

   A PNG whose changes are staged stops the commit when its drawing needs a
   new export, and nothing is exported or staged over it. This includes a
   PNG changed on disk under `git commit -a`, which stages it into a
   temporary index that git drops when the commit stops: exporting over it
   would lose the change. To let the hook export, discard the change
   (`git restore --staged --worktree -- <name>.png`), or commit the PNG
   change on its own first. The exception is a PNG the hook staged itself
   for a commit that was then abandoned (an empty commit message, say): one
   that carries a fingerprint, neither of the drawing as last committed nor
   of another drawing, is replaced by the new export. A PNG edited by hand
   from the committed one keeps that commit's fingerprint and still stops
   the commit.

`git commit <paths>` (naming the files to commit) runs the hook on a
temporary index: what a hook stages there would be committed but left out
of the real index, so the next commit would undo it. With paths the hook
therefore fills nothing and stages nothing: it reports missing metadata,
exports stale PNGs, stops and lists what to stage. Stage the files and run
`git commit` without paths. `git commit -a` is not affected.

A PNG staged without its SVG is not compared with the drawing (a known gap).

### Fingerprint

`export` stores a fingerprint of the SVG in the PNG (a `tEXt` chunk named
`drawings-svg-sha256`): the sha256 of the SVG file with its `<metadata>`
element removed, with CRLF line ends read as LF (so a checkout that keeps
CRLF on disk and LF in the index gets the same fingerprint). The hook takes it
from the staged copy of the SVG. A metadata-only change, such as one made by
`fill`, keeps the PNG fresh. Saving the drawing in Inkscape rewrites other parts of the file
(namespace order, view settings, version), so after an Inkscape save the hook
exports the PNG again; that is intended.

PNGs exported before this existed have no fingerprint. Such a PNG is accepted
only as it was last committed, and only while its drawing is unchanged from
the last commit (metadata aside); it is re-exported when the drawing changes.
A new or changed PNG must carry the fingerprint.

### Author file

`fill` takes the creator and rights from `author.toml` at the root of the
main clone (for this repository's worktrees too; it is found through
`git rev-parse --git-common-dir`). The file is gitignored and must never be
committed; whoever forks the repository writes their own, so nobody's
drawings are stamped with someone else's name. Nothing falls back to
`git config user.name`.

```toml
creator = "Your Name"
rights  = "Copyright Your Name"
```

Both fields are required. Leave the year out of `rights`: each drawing's year
is its own `date` field: the year the drawing's path was first added in a
commit (this year if it has not been committed yet). A renamed drawing gets
the year of the rename, and a drawing added as a copy of another gets the
year it was added.

### Titles file

`fill` never invents a title. Titles come from a TOML file you keep outside
the repository and pass with `--titles`:

```toml
[titles]
"ben.svg" = "BEN autonomous vehicle, side view"
"ben_top.svg" = "BEN autonomous vehicle, top view"
```

Keys are SVG paths from the repository root. A key that names no SVG present,
or an empty title, is an error. Entries for drawings not being filled are
ignored, and an entry for a drawing that already has a title is ignored with a
note, so one titles file can be reused for later runs and subsets.

### Commands

```sh
# Fill the empty metadata fields (all *.svg at the root, or the files named).
python3 scripts/drawings.py fill --titles ~/drawing_titles.toml [name.svg ...]

# Export <name>.svg to <name>.png at 300 DPI with the fingerprint.
python3 scripts/drawings.py export name.svg [...]

# Dry run of the hook: report, export nothing (staged SVGs, or the files named,
# read from the index).
python3 scripts/drawings.py check [name.svg ...]

# What the hook runs: fill, ask for titles, export and stage.
python3 scripts/drawings.py check --fix
```

`fill` fills only empty fields (absent, `<x/>`, `<x></x>` or whitespace,
including whitespace written as a character reference such as `&#x20;`), the
same fields the hook reports as empty, and never overwrites one; a field
holding only a comment or other markup is left for you to fill by hand. The
licence is fixed by the repository (CC BY-SA 4.0).
If any drawing lacks a title, or the author file is missing when creator or
rights need filling, it writes nothing and says what is missing. Export
ignores the export path Inkscape stores inside the SVG; `<name>.svg` always
exports to `<name>.png`.

Tests: `python3 -m unittest discover -s tests -v`
