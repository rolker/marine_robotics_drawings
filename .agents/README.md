# Agent Guide: marine_robotics_drawings

> Simple vector diagrams created using inkscape of marine robotics concepts and vehicles.

## Who draws, and what agents do

The drawings are Roland Arsenault's. They are drawn by hand in Inkscape and
published under Roland's name and the CC BY-SA 4.0 licence (`license.txt`).
Agents assist; they do not draw the pictures in this repository.

Agents may help with:

- **Reference material**: finding photos, specifications and dimensions of a
  vehicle or concept to be drawn, and recording each item's source and
  licence alongside it.
- **Export pipeline**: maintaining `scripts/drawings.py` and the pre-commit
  hook, which export each PNG from its SVG, check the SVG metadata and fill
  the fields they can (see the README's "Metadata and PNG exports" section).
- **Housekeeping**: checking that every SVG has its PNG, that names match, and
  that the README shows the drawings it should.

The scope of agent help, and how the README acknowledges it, are still being
worked out with Roland. Ask before doing anything outside the list above.

## Repository Layout

```
marine_robotics_drawings/
├── <name>.svg            # Inkscape source drawing (16)
├── <name>.png            # PNG export of the SVG with the same name (16)
├── scripts/
│   ├── drawings.py       # fill / export / check (stdlib Python)
│   ├── install_hooks.sh  # sets core.hooksPath to scripts/hooks, once per clone
│   └── hooks/pre-commit  # runs `drawings.py check --fix`
├── tests/test_drawings.py
├── README.md             # Description, drawing, licence line, script docs
└── license.txt           # CC BY-SA 4.0 full text
```

All drawings are at the top level. `author.toml` (creator and rights for
`fill`) lives at the main clone's root, is gitignored, and is the owner's:
agents never create, edit or commit it.

## Build & Test

There is no build. Tests (stdlib `unittest`, temporary git repositories,
nothing installed):

```sh
python3 -m unittest discover -s tests -v
```

The two export tests run headless Inkscape 1.x on temporary files and are
skipped when it is not installed. The workspace settings still say
`test=none`; that setting lives in the workspace repository, not here.

- `python3 scripts/drawings.py fill --titles TITLES.toml [svg...]` writes empty
  metadata fields only, inside `<metadata>`, and verifies that nothing
  outside it changed. Titles come from the owner's titles file; never invent
  one.
- `python3 scripts/drawings.py export <svg...>` exports at 300 DPI with the
  page area and stores the SVG fingerprint in the PNG.
- `python3 scripts/drawings.py check [svg...]` is the hook's check as a dry
  run, reading from the index.
- The hook runs `check --fix`: it fills empty creator, rights, date and
  licence from `author.toml`, asks for a missing title on the terminal
  (`/dev/tty`; the tests point `DRAWINGS_TTY` at a pseudo-terminal or at
  nothing, so no test waits on a real one), re-exports stale PNGs, stages
  the filled SVGs and PNGs and lets the commit go on. Every check that can
  stop the commit runs before it asks or writes; a failed write, export or
  PNG stage puts the filled drawings back, except one saved again since the
  fill. Under `git commit <paths>` (a temporary index) it only reports and
  exports, as before.

Do not open Inkscape's window; its command line is headless.

## Common Pitfalls

- **An Inkscape save changes the fingerprint.** It rewrites namespace order,
  view settings and the version outside `<metadata>`, so the PNG must be
  re-exported after it. Fill metadata with `fill`, not by saving in Inkscape,
  when the drawing itself has not changed.
- **Export settings in the SVGs point elsewhere.** Most SVGs record an
  `inkscape:export-filename` that is an absolute path under
  `/home/roland/Documents/Drawings/`, not this repository; `ben_top.svg` and
  `satellite.svg` record none. Do not rely on Inkscape's stored export target.
- **`no_gps_underwater_wide.svg` records `no_gps_underwater.png`** as its
  export target. An export using the stored target would overwrite the narrow
  drawing's PNG instead of writing `no_gps_underwater_wide.png`.
- **Embedded photos.** `annotated_drix_image.svg` embeds three photos as
  base64 data; it is the only drawing that does. The photos are by KG
  Fairbarn, who agreed to their release under CC BY-SA 4.0; he is credited
  as contributor and in the rights line, and the annotations and layout are
  the owner's. `fill` never overwrites a field, so any change to this credit
  is an edit by hand; ask the owner first.
- **Inkscape versions.** The SVGs were last saved by Inkscape 0.92.5; newer
  Inkscape (1.x) uses different command-line export options than 0.92. The
  scripts require 1.x and refuse anything else.
