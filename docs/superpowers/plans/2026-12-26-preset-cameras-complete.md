# Preset Cameras Fix and Pipeline Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the 7 production preset cameras (shots 9–15) pass the smoothness check, bring `05_validate.py` back to `ALL_PASS True`, smoke-test a render of each preset, and sync the docs to the new check count.

**Architecture:** `scripts/09_add_presets.py` adds PRESET_01..07 to the saved `BASE_MAPS_BLENDER.blend`, using one path function per preset. Two presets fail the smoothness check in `docs/validation_scene.json` (written 2026-12-26 07:30): PRESET_03 TERRAIN_FLYOVER and PRESET_05 ROAD_FOLLOW. Fix the two path functions, re-run 09, re-validate, render a frame of each preset, then update the docs.

**Tech Stack:** Blender 5.3.1 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`), Blender Python (`bpy`, `mathutils`), CPython for reading JSON.

**Spec:** No separate spec. Source of truth: `scripts/09_add_presets.py` (docstring), `presets/production_presets.json`, and the thresholds in `scripts/05_validate.py` line 27 (`min_clearance > 0.3 BU`, `max turn < 2.5°/frame`, `max turn change < 0.25°`).

## Global Constraints
- Blender 5.3.1 path above is the one used for the last validation run (`docs/validation_scene.json` has `"blender": "5.3.1"`). AGENTS.md says the tested version is 4.5.18. Do not switch versions mid-plan.
- `03_build_scene.py` is NOT run in this plan. Running it wipes the presets. Only `09_add_presets.py` runs against the existing `.blend`.
- Do not change terrain, camera shots 1–8, POI, export logic (`06_export.py`), or data provenance.
- No git commits. Leave changes in the working tree (AGENTS.md; same rule as the reference-look plan).
- Smoothness thresholds are fixed by `05_validate.py`. Do not loosen them to make a check pass.
- Reference machine: 1.9 GB RAM, no GPU. Renders use `--strips 4 --set terrain_lod=1 --no-clouds`.

## Review Focus
1. Re-running 03 after this plan silently deletes all presets → Task 3 validates the preset count after 09 runs; Task 5 documents the run order.
2. `.blend` overwritten with no way back if 09 errors mid-run → Task 1 Step 1 backs up the file first.
3. `04_render.py --shot 9..15` picks the wrong camera → `bt.use_shot` takes `cameras()[i-1]`, sorted by name. `CAMERA_*` sorts before `PRESET_*`, so 9..15 map to presets. Task 4 checks the frame count and file names.
4. Preset render exceeds RAM on the 1.9 GB machine → Task 4 uses the low-memory flags. Stop after the first OOM and report it.
5. Docs still say "18/18" after the check count grows to 25 → Task 5 updates AGENTS.md and README.md.

---

### Task 1: Fix PRESET_03 TERRAIN_FLYOVER smoothness

**Files:**
- Modify: `scripts/09_add_presets.py` (function `p_flyover`, ~line 35–41)
- Backup (outside repo): copy of `BASE_MAPS_BLENDER.blend` to the scratchpad before any run

**Interfaces:**
- Consumes: `envelope1d(v, w)` and `smooth1d(v, w)` (both defined in `09_add_presets.py`; `smooth1d` is defined but unused today)
- Produces: `p_flyover(k, t) -> (Vector, Vector)`, signature unchanged. Only the Z envelope changes.

Cause: `zs` is a max over a window, so it is piecewise-constant and steps. The steps make speed and turn jump. The XY path is a straight line, so it adds no turn.

- [ ] **Step 1: Back up the .blend**

Copy `BASE_MAPS_BLENDER.blend` to `<scratchpad>/BASE_MAPS_BLENDER_before_presets_fix.blend`.
Expected: copy exists with the same size (about 104 MB).

- [ ] **Step 2: Confirm the baseline failure**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: `FAIL PRESET_03_TERRAIN_FLYOVER smooth and above ground` with `max_turn_change_deg` about 1.47 and `max_speed_change` about 0.21. `ALL_PASS False`.

- [ ] **Step 3: Smooth the envelope**

In `p_flyover`, change the `zs` line from `envelope1d([gz(x,y) for x,y in pts],10)` to `smooth1d(envelope1d([gz(x,y) for x,y in pts],10),15)`.
Keep the `envelope1d` window at 10 so the camera stays above the highest ground. The extra `smooth1d` pass removes the steps.

- [ ] **Step 4: Re-run 09 and validate**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/09_add_presets.py`
Expected: prints 7 `PRESET ...` lines and `SAVED`.
Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: `PASS PRESET_03_TERRAIN_FLYOVER ...` with `max_turn_change_deg` < 0.25, `max_speed_change` < 0.1, and `min_clearance_m` > 30.

- [ ] **Step 5: Tune if needed**

If the turn change is still ≥ 0.25, raise the `smooth1d` window (try 25, then 40). Do not change the 10 in `envelope1d`. Repeat Step 4 after each change.

---

### Task 2: Fix PRESET_05 ROAD_FOLLOW smoothness

**Files:**
- Modify: `scripts/09_add_presets.py` (`smooth_xy` default `w`, and `p_road`)

**Interfaces:**
- Consumes: `road_points() -> list[(x, y)]` (unchanged), `smooth1d` (Task 1), `envelope1d`
- Produces: `smooth_xy(pts, w=...)` with a larger default; `ROADZ` smoothed.

Cause: the road polyline has corners. `smooth_xy` with `w=4` leaves them, and the camera turns about 10° per frame. The target is `LOOK=12` samples ahead, so the corners show up in the turn.

- [ ] **Step 1: Confirm the baseline failure**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: `FAIL PRESET_05_ROAD_FOLLOW ...` with `max_turn_deg_per_frame` about 10.0 and `max_turn_change_deg` about 1.97.

- [ ] **Step 2: Widen the road smoothing**

Change the default in `def smooth_xy(pts,w=4)` to `w=12`.
In `p_road`, change `ROADZ=envelope1d([gz(x,y) for x,y in ROAD],10)` to `ROADZ=smooth1d(envelope1d([gz(x,y) for x,y in ROAD],10),15)`.

- [ ] **Step 3: Re-run 09 and validate**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/09_add_presets.py`
Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: `PASS PRESET_05_ROAD_FOLLOW ...` with `max_turn_deg_per_frame` < 2.5 and `max_turn_change_deg` < 0.25.

- [ ] **Step 4: Tune if needed**

If still failing, raise `w` to 20, then 30. Keep `LOOK=12`. Smoothing the road too far pulls the camera off the road centre. If the camera drifts more than about 20 m from the road, stop and report instead of going further.

---

### Task 3: Validation to green

**Files:**
- Modify (generated): `docs/validation_scene.json`

**Interfaces:**
- Consumes: the saved `.blend` from Tasks 1–2
- Produces: `docs/validation_scene.json` with `all_pass: true`

- [ ] **Step 1: Run the scene validation**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py`
Expected: 25 `PASS` lines (15 collections, 3 LOD checks, coordinate check, images, VDB, drivers, packed data, 8 camera checks, 7 preset checks, clouds). Final line `ALL_PASS True`.

- [ ] **Step 2: Confirm the JSON**

Check: `docs/validation_scene.json` has `"all_pass": true`, `"blender": "5.3.1"`, and 25 entries in `checks`.
Expected: all true.

---

### Task 4: Preset render smoke test

**Files:**
- Create (generated, not for commit): `renders/presets_smoke/` with 7 PNG files

**Interfaces:**
- Consumes: green `.blend` from Task 3
- Produces: one PNG per preset shot, using the output naming `04_render.py` already uses

- [ ] **Step 1: Render one frame of each preset shot**

For `N` in 9..15, run:
`blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot N --format LANDSCAPE --quality PREVIEW --start 1 --end 1 --strips 4 --set terrain_lod=1 --no-clouds --out renders/presets_smoke`
Expected: one PNG per shot, exit code 0. Shot 10 (`TOP_DOWN`, orthographic) is the one most likely to differ.

- [ ] **Step 2: Check the outputs**

Check: 7 PNG files exist and none is empty. Each is 960×540 for PREVIEW landscape.
Expected: 7 files. If one run fails with OOM, stop, record which shot, and do not retry at higher quality.

---

### Task 5: Documentation sync

**Files:**
- Modify: `AGENTS.md` (scripts table: add 08 and 09; `--shot` range `1–8` → `1–15`; "18/18" → "25/25 scene checks"; note that 09 must run after 03)
- Modify: `README.md` (Thai; add one short subsection on preset cameras 9–15 under "กล้อง"; keep the existing validation record, which is historical)

**Interfaces:**
- Consumes: final check count from Task 3, preset labels from `presets/production_presets.json`
- Produces: docs that match the scripts

- [ ] **Step 1: Update AGENTS.md**

Make the four changes listed above. Do not change the render-command examples except the shot range.

- [ ] **Step 2: Add the README preset subsection**

In Thai, list the 7 preset labels with a one-line description each, copied from `presets/production_presets.json`. State that 09 must run after 03.

- [ ] **Step 3: Check for stale counts**

Search for `18/18` in `AGENTS.md` and `README.md`.
Expected: no match in AGENTS.md. README matches only inside the historical validation record (the line "ผ่าน 18 จาก 18 ข้อ"), which stays.

---

### Task 6: Export check (no export change)

**Files:**
- Modify (generated): `docs/validation_exports.json`, possibly `exports/camera_paths.json`

**Interfaces:**
- Consumes: green `.blend`
- Produces: export round-trip result

- [ ] **Step 1: Check whether exports include presets**

Read `scripts/06_export.py`. If it iterates `cameras()` (now 15), exports will grow. If it names the 8 shots explicitly, nothing changes.
Expected: decision recorded in the task summary. Do not edit `06_export.py`.

- [ ] **Step 2: Re-export and check**

Run: `blender -b BASE_MAPS_BLENDER.blend -P scripts/06_export.py`
Run: `blender -b --factory-startup -P scripts/07_check_exports.py`
Expected: round-trip checks pass; `docs/validation_exports.json` updated.

---

## Self-Review

**Spec coverage:** Each thing still open at 2026-12-26 07:30 has a task. Failing PRESET_03 → Task 1. Failing PRESET_05 → Task 2. Validation not green → Task 3. Presets never rendered → Task 4. Docs say 18 checks → Task 5. Exports unverified after presets → Task 6. The reference-look plan is finished (all boxes ticked, README section present), so it is not repeated here.

**Step scan:** Every step names one command or one file edit with an expected result. Tuning steps give the next value to try and a stop condition.

**Type consistency:** `smooth1d(v, w)` and `envelope1d(v, w)` match their definitions in `09_add_presets.py`. `smooth_xy(pts, w=...)` keeps its signature. `p_flyover` and `p_road` keep their `(k, t)` signatures.

**Review Focus:** Each of the five has a task step that tests it (Tasks 3, 1 Step 1, 4, 4 Step 2, 5).

**Proportion:** About 130 lines for a 6-task fix-and-verify plan. No function bodies beyond one-line changes.

---

Plan complete and saved to `docs/superpowers/plans/2026-12-26-preset-cameras-complete.md`. Please review the plan. It is short and sequential. Each task depends on the `.blend` state left by the one before, so I recommend **Native**. The fixes are two small edits to `09_add_presets.py`, and a subagent per task would add cost without catching much.

Which approach should we use?

- **Subagent-driven**: a fresh subagent per task plus a reviewer each time.
- **Native**: I run every task here, then one reviewer checks the whole branch.

Does the plan capture what you want, and which approach should we use?
