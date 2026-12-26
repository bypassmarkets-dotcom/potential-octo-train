# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Read `AGENTS.md` first. It holds the render CLI, script table, coordinates, camera list and validation commands. This file adds what requires reading several files together.

## Commands

Run from the repo root. Blender 4.5.18 LTS is the reference version. `README.md` also mentions Blender 5.3.1 for the look-dev pass, so check the version before debugging a difference.

```
# Build the scene from data/ (WIPES the .blend, including manual edits)
blender -b --factory-startup -P scripts/03_build_scene.py

# Add the 7 production presets as shots 9-15 (run after 03; re-running replaces PRESET_* objects)
blender -b BASE_MAPS_BLENDER.blend -P scripts/09_add_presets.py

# Render one shot (shot 1-8 from the main build, 9-15 after 09)
blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --format VERTICAL --quality PREVIEW --kind PNG

# Render a single frame to test memory first (required on the 1.9 GB / no-GPU reference machine)
blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --start 185 --end 185 --strips 4 --set terrain_lod=1 --no-clouds

# Validation (both must pass: 18/18 scene checks, export round-trip)
blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py
blender -b --factory-startup -P scripts/07_check_exports.py

# Short video from existing renders (needs ffmpeg on PATH)
python scripts/08_make_short.py
```

There is no test runner, linter or package manifest. Validation is the scripts above. Data prep (01, 02) runs with plain CPython and needs rasterio, pyproj, shapely, scipy and Pillow. Those are not pinned in the repo.

## Architecture: how the pieces connect

- **Source data flow.** `01_prepare_geodata.py` → `02_prepare_vectors.py` → `03_build_scene.py` → `BASE_MAPS_BLENDER.blend`. Everything downstream reads the `.blend` or the files in `data/`, `config/` and `presets/`. The `.blend` is the single source for rendering and export.
- **Shared logic lives in `scripts/basemaps_tools.py`.** Every script imports it through `sys.path.insert(0, R+'/scripts')`, where `R` is the repo root. It holds the presets, POI handling, camera retiming and the BASE MAPS UI panel. Change behavior there, not copied into each script.
- **Controls are data, not code.** `CTRL_MASTER` custom properties drive the scene through drivers, which need "Allow Script Execution" in the opened `.blend`. `04_render.py --set key=value` overrides these for one run without saving. Read `bt.ctrl()` for the key names.
- **Scene coordinates.** `basemaps_tools.lonlat_to_local` maps WGS84 to Blender units (EPSG:32648, 1 BU = 100 m, origin in `config/geo.json`). `bt.ground(x, y)` samples terrain height. `GEO_ROOT` applies `vertical_exaggeration` (1.6) to display only. Anything placed on terrain must multiply its Z by the same factor. `09_add_presets.py` does this with `VE`.
- **Cameras.** Each shot is a camera on Bezier `PATH_CAM_*` with a target on `PATH_TGT_*`, 240 keyframed frames. Shots 1-8 are fixed by frame range. Presets 9-15 come from `presets/production_presets.json` (labels, lens, descriptions) and are built by `09`, not `03`.
- **Exports.** `06_export.py` writes terrain at true Z scale 1.0 and camera paths at 1.6, so they do not match without rescaling. `exports/camera_paths.json` is the frame-accurate reference. The FBX camera re-imports one frame late.
- **Clouds.** VDB files are read from `data/vdb/` by path, not packed. Moving the folder breaks the clouds even though the rest of the `.blend` still opens.

## Gotchas

- `03_build_scene.py` overwrites manual `.blend` edits. Put look or layout changes in the script first, then rebuild. The look-dev notes in `README.md` say this was done for the current look. Do not "fix" the `.blend` by hand and assume it will survive.
- `BASE_MAPS_BLENDER.blend` is about 100 MB. `.blend1` backups are gitignored; do not commit them.
- Presets (09) depend on the scene that 03 just built. Running 09 on an old `.blend` after a rebuild duplicates or misplaces cameras. Run 03, then 09, then 05.
- FINAL 1080x1920 with clouds OOMs on 1.9 GB RAM. Test a single frame before a long run. Image sequences skip existing frames, so a failed run can resume.
- Building heights (3.4-8.4 m), tree and rock placement, and clouds are synthetic. Do not present them as survey data.
- The repo has a `.git` directory on `main` with commits, though `AGENTS.md` says "No git." Do not commit or push unless asked.
