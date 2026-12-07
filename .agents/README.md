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
- **Export pipeline**: building and maintaining a way to produce each PNG
  from its SVG automatically, so the two never drift apart. Not built yet.
- **Housekeeping**: checking that every SVG has its PNG, that names match, and
  that the README shows the drawings it should.

The scope of agent help, and how the README acknowledges it, are still being
worked out with Roland. Ask before doing anything outside the list above.

## Repository Layout

```
marine_robotics_drawings/
├── <name>.svg        # Inkscape source drawing (16)
├── <name>.png        # PNG export of the SVG with the same name (15)
├── README.md         # Description, one embedded drawing, licence line
└── license.txt       # CC BY-SA 4.0 full text
```

All drawings are at the top level; there are no subdirectories.

## Build & Test

There is no build and no test (`build=none`, `test=none` in the workspace
settings). PNGs are exported by hand from Inkscape today.

## Common Pitfalls

- **`satellite.svg` has no PNG.** Every other SVG has one.
- **Export settings in the SVGs point elsewhere.** Most SVGs record an
  `inkscape:export-filename` that is an absolute path under
  `/home/roland/Documents/Drawings/`, not this repository; `ben_top.svg` and
  `satellite.svg` record none. Do not rely on Inkscape's stored export target.
- **`no_gps_underwater_wide.svg` records `no_gps_underwater.png`** as its
  export target. An export using the stored target would overwrite the narrow
  drawing's PNG instead of writing `no_gps_underwater_wide.png`.
- **Embedded raster images.** `annotated_drix_image.svg` (3),
  `mobile_lab.svg`, `nui.svg` and `nui-drix-nautilus.svg` (1 each) embed PNG
  images as base64 data. Their source and licence are not recorded in the
  repository; do not assume they are covered by the drawings' licence
  without asking.
- **Inkscape versions.** The SVGs were last saved by Inkscape 0.92.5; newer
  Inkscape (1.x) uses different command-line export options than 0.92.
