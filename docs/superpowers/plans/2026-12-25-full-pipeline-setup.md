# Full Pipeline Setup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Install Blender (4.5.18 LTS or 5.3.1) plus Python dependencies, pull public geographic data, rebuild BASE_MAPS_BLENDER.blend from source, and validate all 18 scene checks pass.

**Architecture:** Sequential pipeline: Blender install → Python deps → geodata download (01_prepare_geodata.py) → vector prep (02_prepare_vectors.py) → scene build (03_build_scene.py) → validation (05_validate.py). Each step produces artifacts consumed by the next.

**Tech Stack:** Blender 4.5.18 LTS or 5.3.1, Python 3, rasterio, pyproj, shapely, scipy, Pillow, numpy, OpenImageIO

**Spec:** AGENTS.md design (approved by user via "implement the plan")

## Global Constraints
- Blender version: 4.5.18 LTS (version the project was built with) or 5.3.1 (latest validation passed, see `docs/validation_scene.json`); `04_render.py` and `basemaps_tools.py` handle both 4.x and 5.x
- Python packages: rasterio, pyproj, shapely, scipy, Pillow, numpy, OpenImageIO
- 03_build_scene.py wipes and overwrites BASE_MAPS_BLENDER.blend
- data/vdb/ cloud VDBs must remain intact (not packed in .blend)
- Network access required for public data downloads
- Reference machine: 1.9 GB RAM, no GPU — FULL LOD0 + clouds OOMs

## Review Focus
1. Missing Blender install → blender --version returns 4.5.18 or 5.3.1
2. Missing Python import → script fails at import statement
3. Network failure → 01_prepare_geodata.py cannot download Copernicus DEM/Sentinel-2
4. 03_build_scene.py run twice → second run wipes first build's .blend (expected behavior)
5. Validation failure → one of 18 checks returns FAIL

---

### Task 1: Install Blender 4.5.18 LTS or 5.3.1

**Files:**
- No files created or modified.

**Interfaces:**
- Consumes: nothing
- Produces: `blender` command available on PATH, version 4.5.18 or 5.3.1

- [ ] **Step 1: Install Blender 4.5.18 LTS or 5.3.1**

Download and install either Blender 4.5.18 LTS from https://www.blender.org/download/lts/ or Blender 5.3.1 from https://www.blender.org/download/. Ensure `blender` is on PATH.

- [ ] **Step 2: Verify Blender version**

Run: `blender --version`
Expected: output contains "4.5.18" or "5.3.1"

- [ ] **Step 3: Commit**

No code changes; nothing to commit.

---

### Task 2: Install Python dependencies

**Files:**
- No files created or modified.

**Interfaces:**
- Consumes: Python 3 and pip available
- Produces: Python packages rasterio, pyproj, shapely, scipy, Pillow, numpy, OpenImageIO importable

- [ ] **Step 1: Install Python packages**

Run: `pip install rasterio pyproj shapely scipy Pillow numpy openimageio`

- [ ] **Step 2: Verify imports**

Run: `python -c "import rasterio, pyproj, shapely, scipy, PIL, numpy; import OpenImageIO as oiio; print('OK')"`
Expected: prints "OK"

- [ ] **Step 3: Commit**

No code changes; nothing to commit.

---

### Task 3: Run 01_prepare_geodata.py

**Files:**
- Create: `data/raster/dem_core_40m.npy`, `data/raster/dem_wide_400m.npy`, `data/raster/ndvi_10m_u8.npy`, `data/raster/worldcover_2021_10m.png`, `data/raster/dem_core_40m_EPSG32648.tif`
- Create: `textures/*.jpg|png` (Satellite albedo textures)
- Modify: `config/geo.json` (rewritten with CRS, bounds, cell sizes, Sentinel tile lists)

**Interfaces:**
- Consumes: `data/raw/osm_wang_sam_mo_20261224.json` (already present), network access to Copernicus/Sentinel endpoints
- Produces: raster DEM, NDVI, WorldCover, textures, and updated config/geo.json

- [ ] **Step 1: Run 01_prepare_geodata.py**

Run: `blender -b --factory-startup -P scripts/01_prepare_geodata.py`
Expected: script completes without error; downloads DEM tiles and Sentinel imagery

- [ ] **Step 2: Verify outputs exist**

Check: `data/raster/dem_core_40m.npy` and `config/geo.json` exist and are non-empty
Expected: both files present; geo.json contains crs "EPSG:32648"

- [ ] **Step 3: Commit**

No repo code changes; data files are generated artifacts.

---

### Task 4: Run 02_prepare_vectors.py

**Files:**
- Create: `data/vector/vectors_local.npz` (and any other vector outputs)

**Interfaces:**
- Consumes: outputs from Task 3 (config/geo.json, OSM data), `data/raw/osm_wang_sam_mo_20261224.json`
- Produces: vector data in `data/vector/`

- [ ] **Step 1: Run 02_prepare_vectors.py**

Run: `blender -b --factory-startup -P scripts/02_prepare_vectors.py`
Expected: script completes without error

- [ ] **Step 2: Verify outputs exist**

Check: `data/vector/vectors_local.npz` exists and is non-empty
Expected: file present

- [ ] **Step 3: Commit**

No repo code changes; data files are generated artifacts.

---

### Task 5: Run 03_build_scene.py

**Files:**
- Modify: `BASE_MAPS_BLENDER.blend` (wiped and rebuilt from scratch)

**Interfaces:**
- Consumes: outputs from Task 3 (data/raster/*, config/geo.json), Task 4 (data/vector/*), `config/poi.json`
- Produces: rebuilt `BASE_MAPS_BLENDER.blend` with all collections, terrain LODs, cameras, POIs, clouds, drivers

- [ ] **Step 1: Run 03_build_scene.py**

Run: `blender -b --factory-startup -P scripts/03_build_scene.py`
Expected: script completes, saves BASE_MAPS_BLENDER.blend; ⚠️ this wipes any manual edits to the .blend

- [ ] **Step 2: Verify .blend was rebuilt**

Check: `BASE_MAPS_BLENDER.blend` file timestamp updated; file opens in Blender
Expected: .blend exists with new timestamp

- [ ] **Step 3: Commit**

No repo code changes; .blend is a binary artifact.

---

### Task 6: Run validation (05_validate.py)

**Files:**
- Modify: `docs/validation_scene.json` (rewritten with check results)

**Interfaces:**
- Consumes: `BASE_MAPS_BLENDER.blend` (from Task 5), `config/poi.json`, `data/raster/dem_core_40m.npy`
- Produces: `docs/validation_scene.json` with 18 check results

- [ ] **Step 1: Run 05_validate.py**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: script runs 18 checks; prints PASS/FAIL for each; final line "ALL_PASS True"

- [ ] **Step 2: Verify all 18 checks pass**

Check: `docs/validation_scene.json` contains `"all_pass": true` and all 18 checks have `"pass": true`
Expected: all_pass is true; no FAIL lines in output

- [ ] **Step 3: Commit**

No repo code changes; validation JSON is a generated artifact.

---

## Self-Review

**Spec coverage:** All setup steps from the approved design are covered: Blender install (Task 1), Python deps (Task 2), geodata prep (Task 3), vector prep (Task 4), scene build (Task 5), validation (Task 6). No gaps.

**Step scan:** Each step produces exactly one checkable result (version output, import OK, file exists, all_pass=true). No step carries more than one action. No TBD or vague lines.

**Type consistency:** No code interfaces between tasks — they communicate via file artifacts (data/raster/, data/vector/, BASE_MAPS_BLENDER.blend). File paths match what the scripts actually read/write.

**Review Focus:** All five failure modes have verification steps: Blender version check (Task 1, Step 2), import check (Task 2, Step 2), network-dependent downloads (Task 3, Step 1), .blend wipe warning noted (Task 5, Step 1), all_pass check (Task 6, Step 2).

**Proportion:** Plan is concise relative to the spec. No code bodies — only commands and expected outputs, which is correct for an operational setup pipeline.

---

Plan complete and saved to `docs/superpowers/plans/2026-12-25-full-pipeline-setup.md`. You said "implement the plan" — I'll proceed with the native execution method (I implement every task myself in this session).

Starting with Task 1: Install Blender 4.5.18 LTS or 5.3.1.
