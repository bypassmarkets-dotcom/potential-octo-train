# Reference Look (Surface, Light, Shadow, Detail) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Make BASE_MAPS_BLENDER renders match the reference video's rich satellite-3D look: deeper surface color and detail, warmer directional sunlight, deeper shadows, denser props/clouds.

**Architecture:** Edit the look-dev values in `scripts/basemaps_tools.py` (lighting presets, view grade) and the procedural shaders/scatter in `scripts/03_build_scene.py` (terrain, water, props, clouds, sun). Rebuild `BASE_MAPS_BLENDER.blend` from the build script, validate 18/18, render fixed test stills and calibrate constants to measured color targets.

**Tech Stack:** Blender 5.3.1 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`), Cycles, Python.

**Spec:** `docs/superpowers/specs/2026-12-25-reference-look-design.md`

## Global Constraints
- Blender 5.3.1 at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`; scripts must stay importable in Blender 4.5 syntax style (no 5.x-only Python features).
- Machine: 4 GB RAM, no GPU — keep instance poly count down; test renders 1080×1920 use `--quality FINAL --spp 32 --no-clouds --set terrain_lod=1`.
- `03_build_scene.py` wipes and rebuilds `BASE_MAPS_BLENDER.blend`; all look changes must live in scripts, not hand edits.
- Do not change terrain/camera/POI geometry, export logic, or data provenance statements.
- AGENTS.md says no git workflow in this repo — do not commit; leave changes in the working tree.
- Color acceptance (CAMERA_06 frame 185 still): mean luma 0.30–0.40, luma p5 0.08–0.18, luma p95 ≥ 0.62, mean saturation 0.26–0.34.
- `05_validate.py` must end with `ALL_PASS True` (18/18).

## Review Focus
1. New `detail_strength` driver variable and all existing drivers stay valid after rebuild → `05_validate.py` "drivers valid" check in Tasks 1–3.
2. Node socket/property names on Blender 5.3 (`ShaderNodeBump`, `ShaderNodeBsdfPrincipled`, `ShaderNodeTexNoise`) must exist or build raises → build step in Tasks 2–3.
3. Cloud clearance after larger cloud scale (`clouds clear of all cameras`, >3 BU) → validate in Task 3.
4. Memory blow-up from tree scatter radius/poly count → trees use icosphere subdivisions=2; Task 4 1080×1920 test render completes without OOM.
5. Color target missed because AgX exposure vs sun/sky balance conflicts → stats gate in Task 4; tune only the listed constants and re-render.
6. Transparent-background renders keep alpha after material changes → quick PREVIEW `--alpha` PNG has mode RGBA in Task 4.

---

### Task 1: Lighting presets and view grade

**Files:**
- Modify: `scripts/basemaps_tools.py` lines 5–7 (`LIGHTING`), line 13 (`apply_look`)
- Modify: `scripts/03_build_scene.py` lines 23–28 (`P` defaults for sun/sky/haze)

**Interfaces:**
- Consumes: nothing from earlier tasks
- Produces: `LIGHTING` presets with keys `sun_elevation_deg, sun_azimuth_deg, sun_strength, sky_strength, haze_visibility_km`; `apply_look(s)` sets AgX / AgX - High Contrast / exposure `0.10` (calibration constant, may change in Task 4) / gamma 1.0; `CTRL_MASTER` defaults: `sun_elevation_deg=26.0, sun_azimuth_deg=120.0, sun_strength=7.0, sky_strength=.055, haze_visibility_km=160.0`.

- [x] **Step 1: Update `LIGHTING` in `scripts/basemaps_tools.py`**

```python
LIGHTING={'MORNING':dict(sun_elevation_deg=26.,sun_azimuth_deg=120.,sun_strength=7.0,sky_strength=.055,haze_visibility_km=160.),
 'MIDDAY':dict(sun_elevation_deg=48.,sun_azimuth_deg=175.,sun_strength=6.4,sky_strength=.06,haze_visibility_km=190.),
 'GOLDEN_HOUR':dict(sun_elevation_deg=9.,sun_azimuth_deg=248.,sun_strength=7.4,sky_strength=.085,haze_visibility_km=110.)}
```

- [x] **Step 2: Update `apply_look` in `scripts/basemaps_tools.py`**

```python
def apply_look(s): v=s.view_settings;v.view_transform='AgX';v.look='AgX - High Contrast';v.exposure=.10;v.gamma=1.
```

- [x] **Step 3: Update the same defaults in `03_build_scene.py` `P` dict**

Change only these five entries in the `P={...}` literal from the old values (24., 128., 5.6, .085, 120.) to (26., 120., 7.0, .055, 160.).

- [x] **Step 4: Rebuild and validate**

Run:
```
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P scripts/03_build_scene.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py
```
Expected: `SAVED ... objects`; `ALL_PASS True` with 18 PASS lines.

---

### Task 2: Terrain, wide-terrain and water shaders

**Files:**
- Modify: `scripts/03_build_scene.py` lines 23–28 (`P`: `saturation`, new `detail_strength`, `tree_radius`, `building_radius`), lines 98–117 (`MAT_Terrain_Core`), lines 118–120 (`MAT_Terrain_Wide`), lines 237–242 (`MAT_Water`)

**Interfaces:**
- Consumes: `N` node helper (`n.m`, `n.mr`, `n.vm`, `n.val`, `n.t.links.new`), textures `I_core, I_for, I_sdf`, `flat`, `near`
- Produces: `CTRL_MASTER` property `detail_strength` (float 0–2 default 1.0) driving shader math via `n.val('detail_strength')`; `saturation` default 1.30; `tree_radius` default 24.0; `building_radius` default 90.0; upgraded `MAT_Terrain_Core`, `MAT_Terrain_Wide`, `MAT_Water`.

- [x] **Step 1: Update `P` entries**

In the `P` dict set `'saturation':(1.30,0,2,'')`, `'tree_radius':(24.,2,40,'BU, forest scatter radius')`, `'building_radius':(90.,5,300,'BU')`, and add `'detail_strength':(1.0,0.,2.,'Strength of procedural surface detail and micro-bump')` next to `'saturation'`.

- [x] **Step 2: Rework `MAT_Terrain_Core` detail, rock, bump, roughness**

After the `forest`/`vor`/`n1`/`tex` lines, add `D=n.val('detail_strength')`, and replace `tex` with:
```python
grain=n.n('ShaderNodeTexNoise',{'Vector':flat,'Scale':55.,'Detail':4.,'Roughness':.7}).outputs[0]
patch=n.n('ShaderNodeTexNoise',{'Vector':flat,'Scale':1.6,'Detail':2.,'Roughness':.55}).outputs[0]
canopy=n.m('MULTIPLY',n.m('SUBTRACT',grain,.5),n.m('ADD',n.m('MULTIPLY',forest,.9),.25))
field=n.m('MULTIPLY',n.m('SUBTRACT',patch,.5),n.m('SUBTRACT',1.,n.m('MULTIPLY',forest,.5)))
tex=n.m('ADD',n.m('ADD',n.m('MULTIPLY',n.m('SUBTRACT',n1,.5),1.5),n.m('MULTIPLY',forest,n.m('SUBTRACT',.35,vor))),n.m('MULTIPLY',n.m('ADD',canopy,n.m('MULTIPLY',field,.6)),D))
```
Keep the existing color-multiply line using `tex`. Change rock ramp colors to `(.08,.065,.052,1)` and `(.40,.33,.25,1)`. Replace the single `bump` and Principled call with a two-stage bump chain:
```python
bump=n.n('ShaderNodeBump',{'Strength':.8,'Distance':n.m('MULTIPLY',near,.11),'Height':tex})
mb=n.n('ShaderNodeBump',{'Strength':n.m('MULTIPLY',D,.45),'Distance':n.m('MULTIPLY',near,.025),'Height':n.m('ADD',n.m('MULTIPLY',grain,forest),n.m('MULTIPLY',patch,.35))})
n.t.links.new(bump.outputs['Normal'],mb.inputs['Normal'])
rough=n.m('ADD',.92,n.m('MULTIPLY',n.m('SUBTRACT',n1,.5),.12))
bs=n.n('ShaderNodeBsdfPrincipled',{'Base Color':col,'Roughness':rough,'Specular IOR Level':.25,'Normal':mb.outputs[0]})
```

- [x] **Step 3: Add bump/roughness to `MAT_Terrain_Wide`**

In the `MAT_Terrain_Wide` block, after computing `c`, add:
```python
wo=n.n('ShaderNodeTexCoord').outputs['Object'];wn=n.n('ShaderNodeTexNoise',{'Vector':wo,'Scale':2.5,'Detail':4.,'Roughness':.6}).outputs[0]
wb=n.n('ShaderNodeBump',{'Strength':.5,'Distance':.25,'Height':wn})
out(n.n('ShaderNodeBsdfPrincipled',{'Base Color':c,'Roughness':n.m('ADD',.92,n.m('MULTIPLY',n.m('SUBTRACT',wn,.5),.10)),'Specular IOR Level':.2,'Normal':wb.outputs[0]}).outputs[0])
```

- [x] **Step 4: Upgrade `MAT_Water`**

Replace the mix noise colors with `(.008,.024,.030,1)` / `(.022,.055,.050,1)`, set `'Roughness':.06`, add `'Specular IOR Level':.5`, and Bump `{'Strength':.25,'Distance':.03,'Height':wv}`.

- [x] **Step 5: Rebuild and validate**

Run the Task 1 Step 4 commands. Expected: build prints `SAVED ...`, validate `ALL_PASS True` (drivers valid check covers the new `detail_strength` driver).

---

### Task 3: Props, scatter, clouds and sun

**Files:**
- Modify: `scripts/03_build_scene.py`: asset materials lines 158–159, tree loop 163–171, rocks 172–175, road materials 237, scatter calls 225–226, cloud material/scales 276–283, sun 286

**Interfaces:**
- Consumes: `princ()`, `asset()`, `rng`, `TREES`, `ROCKS`, `Mleaf`, `Mbark`
- Produces: 5 tree assets in `ASSET_Trees` (new `MAT_Foliage_Light` material), upgraded materials, rocks radius 14, clouds 14 with new density/emission/scale, sun color `(1.0,.87,.70)` and angle `radians(.4)`.

- [x] **Step 1: Materials**

- `Mleaf=princ('MAT_Foliage',(.042,.082,.022),.85,.45,55)`; add `Mleaf2=princ('MAT_Foliage_Light',(.065,.105,.030),.85,.45,55)`.
- `Mrock=princ('MAT_Sandstone',(.28,.22,.16),.95,.2,14)`.
- `Mwall=princ('MAT_Wall',[(.55,.52,.46),(.42,.36,.28),(.60,.58,.54),(.33,.25,.18)],.9,0,6)`.
- `Mroof=princ('MAT_Roof',[(.34,.35,.36),(.22,.22,.22),(.27,.12,.08),(.42,.43,.44),(.12,.18,.27),(.30,.21,.15),(.48,.30,.10),(.15,.25,.20)],.42,spec=.45,nscale=10)` (8 colors; call signature `princ(name,base,rough=.9,rnd=0.,nscale=0,spec=.2)` so pass `rough`/`spec`/`nscale` as keywords or positionally matching).
- `Masph=princ('MAT_Asphalt',(.085,.085,.08),.82,0,12)`; `Mlat=princ('MAT_LateriteTrack',(.32,.17,.09),.95,0,30)`.

- [x] **Step 2: Trees**

Change existing 4-tree loop `bmesh.ops.create_icosphere(bm,subdivisions=3,radius=r)` to `subdivisions=2`. After the loop, build one more asset `TREE_Dipterocarp_05` with `Mleaf2`: trunk height `h=rng.uniform(.14,.19)`, cone `radius1=.004,radius2=.002,depth=h*.8`, 6 canopy blobs at `radius=rng.uniform(.032,.045)`, `subdivisions=2`, same noise/squash pattern, material index 1 on trunk. Append with `asset(f'TREE_Dipterocarp_05',bm,[Mleaf2,Mbark],TREES)`.

- [x] **Step 3: Scatter radii**

Change `mod(o,t,ids,Exaggeration='vertical_exaggeration',Radius=11.)` for rock outcrops to `Radius=14.`. Leave tree scatter call unchanged (radius comes from `tree_radius` default 24 in Task 2).

- [x] **Step 4: Clouds and sun**

In `MAT_Cloud` volume node set `Density` multiply-add constant `-.86,.9` → `-.84,1.05`, and `Emission Strength` multiply `.06` → `.045`. In cloud placement change `s=rng.uniform(1.1,2.3)` → `s=rng.uniform(1.2,2.4)`. In sun setup set `L.color=(1,.87,.70)` and `L.angle=math.radians(.4)`.

- [x] **Step 5: Rebuild and validate**

Run the Task 1 Step 4 commands. Expected: `SAVED ... objects`, `ALL_PASS True` including `clouds clear of all cameras` (>3 BU) and `drivers valid`.

---

### Task 4: Test renders, color calibration and regression smoke

**Files:**
- Possibly tune constants in `scripts/basemaps_tools.py` (`apply_look` exposure) and `scripts/03_build_scene.py` (`P` sun/sky/saturation/cloud density); rerun build after any tune
- Create outputs: `renders/lookdev/*.png` (test stills)

**Interfaces:**
- Consumes: built `BASE_MAPS_BLENDER.blend` from Task 3
- Produces: calibrated constants, verified stills, validation JSON

- [x] **Step 1: Render CAMERA_06 test still (1080×1920, LOD1, 32 spp, no clouds)**

Run:
```
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --format VERTICAL --quality FINAL --spp 32 --start 185 --end 185 --no-clouds --set terrain_lod=1 --out renders/lookdev
```
Expected: `renders/lookdev/CAMERA_06_LocationReveal_0185.png` created without memory error.

- [x] **Step 2: Measure color stats against target**

Run:
```
python -c "from PIL import Image;import numpy as np;a=np.asarray(Image.open('renders/lookdev/CAMERA_06_LocationReveal_0185.png').convert('RGB')).astype(float)/255;l=a.mean(2);mx=a.max(2);mn=a.min(2);sat=np.where(mx>0,(mx-mn)/np.maximum(mx,1e-6),0);print('mean_rgb',np.round(a.mean((0,1)),3),'luma_p5_50_95',np.round(np.percentile(l,[5,50,95]),3),'mean_luma',round(float(l.mean()),3),'sat',round(float(sat.mean()),3))"
```
Target: mean luma 0.30–0.40, p5 0.08–0.18, p95 ≥ 0.62, sat 0.26–0.34. If outside, change only exposure (0–0.35), `saturation` (1.2–1.45), sun/sky balance, rebuild, delete the still and repeat Steps 1–2.

- [x] **Step 3: Render CAMERA_03 mountain still**

Run same command with `--shot 3 --start 150 --end 150 --out renders/lookdev` → inspect the PNG (read tool) for forest color, rock/slope detail, cast shadows. Add `--strips 2` if OOM.

- [x] **Step 4: Cloud/atmosphere smoke render**

Run:
```
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --format VERTICAL --quality PREVIEW --pct 50 --spp 16 --start 185 --end 185 --set terrain_lod=1 --out renders/lookdev_clouds
```
Expected: 540×960 PNG with visible volumetric clouds casting soft shadows, no white-out. Tune cloud density/emission constants if grey/blown, rebuild.

- [x] **Step 5: Alpha smoke test**

Run `--shot 6 --format VERTICAL --quality PREVIEW --spp 8 --start 1 --end 1 --no-clouds --alpha --out renders/lookdev_alpha`, then check with Python that the PNG mode is `RGBA`. Delete the temp folder afterwards.

- [x] **Step 6: Final validate**

Run `05_validate.py`; expected `ALL_PASS True` (18/18). Record stats and render paths in Task 5 docs.

---

### Task 5: Document the look controls

**Files:**
- Modify: `README.md` (add a "ลุคภาพ (look-dev)" subsection under "ทำตอนใหม่" or after "กล้อง")

**Interfaces:**
- Consumes: calibrated values and measured stats from Task 4
- Produces: user-facing note listing new `CTRL_MASTER` knob `detail_strength`, changed defaults (`saturation` 1.30, `tree_radius` 24, `building_radius` 90), new lighting presets, procedural-only provenance note, test still paths and color targets.

- [x] **Step 1: Add README subsection** in Thai covering the above, stating procedural surface/vegetation detail is artistic and not surveyed data, and that full-quality FINAL still requires 8 GB+ RAM or GPU as before.
- [x] **Step 2: Sanity check** that README instructions match actual 04_render commands and file names.
