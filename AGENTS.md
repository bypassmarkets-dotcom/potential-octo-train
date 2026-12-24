# BASE_MAPS_BLENDER

Blender project producing 3D map footage of Wang Sam Mo district (Thailand). Real project file, not a mock. Built with **Blender 4.5.18 LTS**; latest validation passed on **Blender 5.3.1** (see `docs/validation_scene.json`). `04_render.py` runs on Windows, and `basemaps_tools.py` reads animation curves in both Blender 4.x and 5.x.

## Entry point
Open `BASE_MAPS_BLENDER.blend` and **allow script execution** (drivers and the N-panel UI need it). Controls live on object `CTRL_MASTER`. UI: press N in 3D View → **BASE MAPS** tab.

## Render (CLI)
```
blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --format VERTICAL --quality FINAL --kind PNG
```
`--shot` (1–8) is required. Common options: `--format VERTICAL|LANDSCAPE`, `--quality PREVIEW|DRAFT|FINAL`, `--kind PNG|EXR|MP4`, `--fps 24|30|60`, `--start/--end/--step` (frames counted inside the shot from 1), `--light MORNING|MIDDAY|GOLDEN_HOUR`, `--alpha` (transparent background), `--no-clouds`, `--set key=value` (override CTRL_MASTER for this run only), `--strips N` (split each frame into N horizontal strips to save RAM, PNG/EXR only), `--device CPU|OPTIX|CUDA|HIP|METAL|ONEAPI` (GPU render; default CPU), `--out DIR`.

Image sequences skip existing frames, so a stopped render can be resumed.

## Scripts (`blender -b ... -P scripts/NN_xxx.py`)
| Script | Purpose |
|---|---|
| 01_prepare_geodata.py | Geographic data from public sources → data/raster, textures, config/geo.json |
| 02_prepare_vectors.py | Vector prep |
| 03_build_scene.py | Builds `BASE_MAPS_BLENDER.blend` from data/ — **wipes and overwrites manual edits** |
| 04_render.py | Render (see above) |
| 05_validate.py | Reopen saved .blend, run 18 checks → docs/validation_scene.json |
| 06_export.py | Export terrain + cameras to exports/ |
| 07_check_exports.py | Re-import every export into empty Blender, compare → docs/validation_exports.json |
| 08_make_short.py | Plain Python + ffmpeg (`python scripts/08_make_short.py`): cuts the 29 s short. Default 9:16 `renders/SHORT_wang_sam_mo_29s_9x16.mp4` from `renders/PREVIEW_all_cameras.mp4` (panning crop; `--fit blur` alternative); `--format landscape` keeps the 16:9 `renders/SHORT_wang_sam_mo_29s.mp4`; `--source final --frames-root DIR` uses VERTICAL PNG renders; `--plan` prints the frames needed. Overlays: `sources/short_overlays/` (16:9) and `sources/short_overlays/vertical/` (9:16, from `make_vertical_overlays.py`) |
| basemaps_tools.py | Shared presets/POI/retiming/UI panel, imported by all scripts |

## Cloud render (Google Colab)
`colab/render_short_colab.ipynb`: GPU runtime, installs Blender 4.5.18 or 5.3.1, renders only the 696 frames the short uses (VERTICAL, `--fps 24`, `--device OPTIX`) to Google Drive (resumable), then runs `08_make_short.py --source final`.

## Coordinates & scale
- EPSG:32648 (UTM 48N), 1 BU = 100 m, +Y = grid north
- Origin E 339560, N 1882040 (17.01688 N, 103.49273 E) — config/geo.json
- `vertical_exaggeration` default **1.6** (display-only Z scale on GEO_ROOT; source elevation untouched)
- Exported terrain uses true vertical scale 1.0; renders use 1.6

## Cameras
8 cameras (CAMERA_01…08), each 240 frames = 10 s at 24 FPS, on Bezier paths `PATH_CAM_*` / `PATH_TGT_*`. Each shot has fixed frame ranges (e.g. CAMERA_06 = 1201–1440). DOF prepared but off.

## POI
Add via the **Add POI** button after verifying the WGS84 coordinate. List lives in config/poi.json. Tree/rock positions are synthetic; building heights are assumed (3.4–8.4 m); clouds are artistic.

## Clouds / data layout
Textures are packed in the .blend; cloud VDBs are **not** — they read from `data/vdb/`. Keep that folder structure intact or clouds break.

## Validation
```
blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py
blender -b --factory-startup -P scripts/07_check_exports.py
```
18/18 scene checks must pass; export round-trip checks must pass.

## Memory / GPU caution
The reference machine has 1.9 GB RAM and no GPU. FULL (1080×1920) LOD0 + clouds **fails (OOM)**. For FINAL renders use 8 GB+ RAM or a GPU, or test one frame first:
```
--strips 4 --set terrain_lod=1 --no-clouds
```

## Export → video
Combine a PNG sequence with ffmpeg:
```
ffmpeg -framerate 30 -i CAMERA_06_LocationReveal_%04d.png -c:v libx264 -crf 16 -pix_fmt yuv420p shot06.mp4
```
Camera FBX re-imports 1 frame off; `exports/camera_paths.json` is frame-accurate.

## Data sources / attribution
Copernicus DEM GLO-30, Sentinel-2 L2A, OSM relation 18934630, ESA WorldCover 2021, Overture Maps 2026-12-16. Required video credit is in README.md; check each source's latest terms before publishing.

Hosted on GitHub (`bypassmarkets-dotcom/potential-octo-train`, branch `main`). No CI or pre-commit hooks.
