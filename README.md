# BASE_MAPS_BLENDER: แผนที่ 3D อำเภอวังสามหมอ

โปรเจกต์ Blender ที่แก้ไขได้ ใช้ผลิตฟุตเทจแผนที่ให้ Tour Der Wang ได้หลายตอน สร้างด้วย Blender 4.5.18 LTS และผ่านการตรวจล่าสุดบน Blender 5.3.1 (ดู `docs/validation_scene.json`)

นี่คือไฟล์งานจริง ไม่ใช่ม็อกอัป เปิด `BASE_MAPS_BLENDER.blend` ใช้ได้ทันที เท็กซ์เจอร์ฝังอยู่ในไฟล์ แต่เมฆอ่านจาก `data/vdb/` จึงต้องเก็บโครงสร้างโฟลเดอร์ไว้

## เริ่มใช้งาน

1. เปิดไฟล์ .blend แล้วอนุญาตให้รันสคริปต์ (Allow Execution) เพื่อให้ driver และแผงควบคุมทำงาน
2. กด N ใน 3D View แล้วเปิดแท็บ **BASE MAPS** เพื่อเลือกรูปแบบภาพ คุณภาพ แสง FPS และช็อต
3. ปรับค่ารวมที่ object `CTRL_MASTER`

เรนเดอร์ผ่านคำสั่ง:

```
blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 6 --format VERTICAL --quality FINAL --fps 30 --kind PNG
```

| ตัวเลือก | ค่า |
|---|---|
| `--format` | VERTICAL 1080x1920, LANDSCAPE 1920x1080 |
| `--quality` | PREVIEW 25%, DRAFT 50%, FINAL 100% (96 samples) |
| `--fps` | 24, 30, 60 โดยความยาวช็อตเป็นวินาทีเท่าเดิม |
| `--kind` | PNG 16-bit, EXR half float, MP4 H.264 |
| `--start --end --step` | ช่วงเฟรมภายในช็อต นับจาก 1 |
| `--light` | MORNING, MIDDAY, GOLDEN_HOUR |
| `--alpha` | พื้นหลังโปร่งใส ใช้กับ PNG และ EXR |
| `--strips N` | แบ่งเฟรมเป็น N แถบเพื่อลดการใช้ RAM |
| `--no-clouds` | ปิดเมฆ |
| `--set ชื่อ=ค่า` | แก้ค่าใน CTRL_MASTER เฉพาะครั้งนั้น |

Image sequence ข้ามเฟรมที่มีอยู่แล้ว จึงหยุดและทำต่อได้

## พิกัดและมาตราส่วน

- EPSG:32648 (UTM 48N), 1 หน่วย Blender = 100 เมตร, +Y คือทิศเหนือกริด
- จุดกำเนิด E 339560, N 1882040 (17.01688 N, 103.49273 E)
- ภูมิประเทศหลัก 45.6 x 55.2 กม. ความละเอียด 40 ม. ล้อมด้วยพื้นที่ 220 x 220 กม. ที่ 400 ม.
- ความสูงใน mesh เป็นค่าต้นฉบับ `vertical_exaggeration` ขยายเฉพาะการแสดงผล ค่าเริ่มต้น **1.6 เท่า**

## ที่มาของข้อมูล

| ชั้นข้อมูล | แหล่ง |
|---|---|
| ความสูง | Copernicus DEM GLO-30 (เป็น surface model จึงรวมยอดไม้และอาคาร) |
| ภาพดาวเทียม | Sentinel-2 L2A วันที่ 8 ธ.ค. 2026 ในพื้นที่หลัก |
| ขอบเขตอำเภอ | OpenStreetMap relation 18934630 (คำนวณได้ 747.7 ตร.กม.) |
| ถนน ลำน้ำ POI | OpenStreetMap ดึงวันที่ 24 ธ.ค. 2026 |
| ผิวน้ำ | ตรวจจาก NDWI ของ Sentinel-2 |
| ป่า | ESA WorldCover 2021 |
| อาคาร | Overture Maps 2026-12-16 |

เครดิตที่ต้องใส่ในวิดีโอ: `© OpenStreetMap contributors, Overture Maps Foundation · Contains modified Copernicus Sentinel data 2026 · Copernicus DEM © DLR/Airbus, provided under COPERNICUS by the EU and ESA · ESA WorldCover 2021` โปรดตรวจเงื่อนไขล่าสุดของแต่ละแหล่งก่อนเผยแพร่

### สิ่งที่ไม่ใช่ข้อมูลจริง

- ความสูงอาคาร 3.4 ถึง 8.4 ม. เป็นค่าสมมติ ตำแหน่งและขนาดมาจากข้อมูลจริง
- ตำแหน่งต้นไม้และหินรายต้นรายก้อนสุ่มภายในพื้นที่ป่าหรือที่ลาดชันจริง
- เมฆเป็นงานศิลป์ ไม่ใช่สภาพอากาศจริง
- ความกว้างถนนและลำน้ำเป็นค่าตามประเภท ไม่ได้วัดรายเส้น
- ขอบเขต OSM ใช้อ้างอิงเชิงภาพ ไม่ใช่แนวเขตทางกฎหมาย
- จุดของวนอุทยานและอุทยานแห่งชาติเป็นกึ่งกลางกรอบพื้นที่ ไม่ใช่ที่ทำการ

## กล้อง

ช็อตละ 240 เฟรม (10 วินาทีที่ 24 FPS) แต่ละตัวมีเส้นทาง `PATH_CAM_*` และเป้า `PATH_TGT_*` เป็น Bezier แก้จุดได้โดยตรง DOF เตรียมไว้แต่ปิดอยู่

| กล้อง | ใช้กับ | เฟรม | เลนส์ |
|---|---|---|---|
| CAMERA_01_AerialOverview | เปิดเรื่อง พร้อมเส้นขอบเขต | 1-240 | 32 |
| CAMERA_02_HighAltitudeFlyover | บินสูงเข้าหาแนวเขา | 241-480 | 28 |
| CAMERA_03_MountainDescent | ลดระดับสู่ภูเขา | 481-720 | 30 |
| CAMERA_04_RiverTracking | ตามลำน้ำ | 721-960 | 26 |
| CAMERA_05_RoadFollowing | ตามถนนสายหลัก | 961-1200 | 26 |
| CAMERA_06_LocationReveal | เปิดตัวเมือง พร้อมป้ายชื่อ | 1201-1440 | 35 |
| CAMERA_07_CinematicOrbit | วนรอบยอดเขา | 1441-1680 | 35 |
| CAMERA_08_GroundToAerial | จากพื้นขึ้นฟ้า | 1681-1920 | 28 |

## ทำตอนใหม่

1. Save As เป็นชื่อตอนใหม่ในโฟลเดอร์เดียวกัน
2. เพิ่มสถานที่ด้วยปุ่ม Add POI โดยตรวจพิกัด WGS84 ก่อน
3. เลื่อนจุดบนเส้นทางกล้อง หรือทำสำเนากล้อง
4. เรนเดอร์ PREVIEW เลือกจังหวะ แล้วจึงเรนเดอร์ FINAL เป็น PNG
5. รวมเป็นวิดีโอ แล้วนำเข้า Genspark Design:

```
ffmpeg -framerate 30 -i CAMERA_06_LocationReveal_%04d.png -c:v libx264 -crf 16 -pix_fmt yuv420p shot06.mp4
```

## สคริปต์

| ไฟล์ | หน้าที่ |
|---|---|
| 01_prepare_geodata.py, 02_prepare_vectors.py | เตรียมข้อมูล ใช้ Python ปกติกับ rasterio, pyproj, shapely, scipy, Pillow |
| 03_build_scene.py | สร้าง .blend ใหม่ทั้งไฟล์ **เขียนทับงานที่แก้ด้วยมือ** |
| 04_render.py | เรนเดอร์ (รองรับ Windows และ Blender 5.3 แล้ว) ใช้ GPU ได้ด้วย `--device OPTIX` หรือ `CUDA` |
| 05_validate.py | เปิดไฟล์ที่บันทึกแล้วและตรวจฉาก |
| 06_export.py, 07_check_exports.py | ส่งออก และนำกลับเข้าเพื่อตรวจ |
| 08_make_short.py | ตัดต่อวิดีโอสั้น 9:16 (ค่าเริ่มต้น) หรือ 16:9 จาก footage ที่มีอยู่ หรือจากเฟรม FINAL + ข้อความไทยใน `sources/short_overlays/` (ต้องมี ffmpeg) |

## วิดีโอสั้น

`renders/SHORT_wang_sam_mo_29s_9x16.mp4` — 29 วินาที แนวตั้ง 1080x1920 24 FPS H.264 ไม่มีเสียง เป็นฉบับร่างจาก `renders/PREVIEW_all_cameras.mp4` (960x540) โดยตัดกรอบ 9:16 ที่เลื่อนตามจุดเด่นของแต่ละช็อต แล้วขยายขึ้น ข้อความไทยวางใน safe zone ของ TikTok/Reels/Shorts และใช้ฟอนต์ IBM Plex Sans Thai ใน repo

```
python scripts/08_make_short.py                     # 9:16 ฉบับร่างจาก PREVIEW
python scripts/08_make_short.py --fit blur          # 9:16 แสดงภาพ 16:9 เต็มกรอบบนพื้นหลังเบลอ
python scripts/08_make_short.py --format landscape  # 16:9 เดิม -> renders/SHORT_wang_sam_mo_29s.mp4
python scripts/08_make_short.py --source final --frames-root DIR   # 9:16 จากเฟรม VERTICAL FINAL
```

ข้อความ 9:16 อยู่ใน `sources/short_overlays/vertical/` สร้างใหม่ได้ด้วย `python sources/short_overlays/make_vertical_overlays.py` (ต้องใช้ Pillow ที่มี libraqm)

ภาพ FINAL: เปิด `colab/render_short_colab.ipynb` ใน Google Colab (runtime GPU) notebook จะติดตั้ง Blender 4.5.18 LTS หรือ 5.3.1 เรนเดอร์เฉพาะ 696 เฟรมที่วิดีโอสั้นใช้ลง Google Drive (ทำต่อได้เมื่อ session หลุด) แล้วประกอบเป็น `SHORT_wang_sam_mo_29s_9x16_FINAL.mp4`

## ไฟล์ส่งออก

ภูมิประเทศใน `exports/` ใช้สเกลแนวตั้งจริง 1.0 ส่วนกล้องใช้ 1.6 ตามภาพเรนเดอร์ ถ้านำไปใช้ร่วมกันต้องขยายความสูงภูมิประเทศ 1.6 เท่า กล้อง FBX เลื่อนช้าไป 1 เฟรมเมื่อนำกลับเข้า Blender ส่วน `camera_paths.json` ตรงเฟรม

## ผลทดสอบ

บันทึกไว้ใน `docs/validation_scene.json` และ `docs/validation_exports.json`

- เปิดไฟล์ที่บันทึกแล้วและตรวจ: ผ่าน 18 จาก 18 ข้อ ได้แก่ 15 collection, mesh ทั้งสาม LOD ต่างจาก DEM ต้นฉบับไม่เกิน 0.00003 ม., แปลงพิกัดเทียบ PROJ คลาดเคลื่อน 0 ม., เท็กซ์เจอร์ครบ 29 รายการ, VDB ครบ 3 ไฟล์, driver ทำงานทุกตัว, กล้องทั้ง 8 อยู่เหนือพื้นและเคลื่อนไหวเรียบ, เมฆห่างจากกล้องทุกตัวอย่างน้อย 31.4 หน่วย
- นำ export กลับเข้า Blender เปล่า: GLB, FBX และ OBJ ของภูมิประเทศมีขนาด 456 x 552 หน่วย ยอดสูงสุด 668.9 ม. ตรงกับ DEM และมี UV ครบ กล้อง FBX ครบ 8 ตัว คลาดเคลื่อนไม่เกิน 0.003 ม.
- เรนเดอร์ภาพเคลื่อนไหว PREVIEW ครบ 240 เฟรมจากกล้องทั้ง 8 (LANDSCAPE 480x270, 8 samples, LOD1) ตรวจทุกเฟรมแล้วไม่พบเฟรมขาว รวมเป็น `renders/PREVIEW_all_cameras.mp4` (H.264, 960x540, 80 วินาที) และดูได้จาก `renders/contact_sheet.jpg`
- รูปแบบและตัวเลือก: MP4 H.264 ออก 270x480 ที่ 30 FPS 6 เฟรม, EXR แบบพื้นหลังโปร่งใสออกครบ, แสง MIDDAY / GOLDEN_HOUR / MORNING และ FPS 24 / 30 / 60 เรนเดอร์ผ่านทุกชุด
- เฟรม FULL ขนาด 1080x1920 (กล้อง 6) เรนเดอร์ได้ที่ LOD1 32 samples (207 วินาที ใช้ RAM สูงสุด 1.6 GB) ตัวอย่างอยู่ที่ `renders/TEST_FINAL_1080x1920_CAMERA_06_f0185.png`

### ข้อจำกัดที่พบในเครื่องทดสอบ

เครื่องทดสอบมี RAM 1.9 GB ไม่มี GPU จึงเรนเดอร์ FULL ที่ LOD0 พร้อมเมฆไม่สำเร็จ (ถูกระบบหยุดเพราะหน่วยความจำไม่พอ) ภาพทดสอบ FULL ข้างบนจึงเป็น LOD1 และปิดเมฆ การเรนเดอร์ FINAL ครบชุดควรทำบนเครื่องที่มี RAM 8 GB ขึ้นไปหรือมี GPU หรือใช้ `--strips 4 --set terrain_lod=1 --no-clouds` แล้วทดสอบหนึ่งเฟรมก่อน
