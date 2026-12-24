"""Build the 1080x1920 (9:16) Thai overlays for the vertical short.

    python sources/short_overlays/make_vertical_overlays.py [--guides]

Writes sources/short_overlays/vertical/ov_*.png (transparent RGBA), used by
scripts/08_make_short.py --format vertical. The PNGs are committed, so you only need
to run this after changing the text or layout below.

Needs Pillow built with libraqm (Thai vowels and tone marks are misplaced without it):
    python -c "from PIL import features; print(features.check('raqm'))"   # must print True
On Ubuntu/Colab: apt-get install -y libraqm0 (then reinstall Pillow if it still prints False).

Font: textures/fonts/IBMPlexSansThai-SemiBold.ttf (SIL OFL, in the repo), so the result
is the same on every machine. Text and colours follow sources/short_overlays/spec.json
(the 16:9 overlays); only the layout changes for 9:16.

Safe zone (TikTok / Reels / Shorts UI): top 220 px, bottom 420 px, left 64 px,
right 160 px are kept free of key text. --guides also writes vertical/_guides.png
showing those margins."""
import os, sys
from PIL import Image, ImageDraw, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FONT = os.path.join(ROOT, 'textures', 'fonts', 'IBMPlexSansThai-SemiBold.ttf')
OUT = os.path.join(HERE, 'vertical')
W, H = 1080, 1920
SAFE = dict(top=220, bottom=420, left=64, right=160)
GOLD, WHITE, CREAM, SOFT = (242, 193, 78, 255), (255, 255, 255, 255), (232, 226, 214, 255), (255, 255, 255, 217)
KICKER = 'TOUR DER WANG  ·  BASE MAPS'

# Each overlay: vertical gradient stops [(y 0..1, alpha 0..255)], gold bars and text lines.
# Text: (text, x, y_top, size, colour, align) - align 'left' uses x, 'center' centres in the safe width.
OVERLAYS = {
    'ov_title.png': dict(
        grad=[(0.0, 120), (0.22, 150), (0.50, 110), (0.62, 0)],
        bars=[(SAFE['left'] + 8, 556, 72, 6)],
        texts=[(KICKER, SAFE['left'] + 8, 504, 30, GOLD, 'left'),
               ('อำเภอวังสามหมอ', SAFE['left'], 590, 112, WHITE, 'left'),
               ('แผนที่ 3D', SAFE['left'] + 8, 776, 46, CREAM, 'left'),
               ('จากข้อมูลภูมิสารสนเทศ', SAFE['left'] + 8, 840, 46, CREAM, 'left')]),
    'ov_outro.png': dict(
        grad=[(0.0, 150), (0.30, 170), (0.75, 185), (1.0, 200)],
        bars=[(W // 2 - 24, 612, 48, 5)],
        texts=[(KICKER, 0, 562, 28, GOLD, 'center'),
               ('อำเภอวังสามหมอ', 0, 640, 104, WHITE, 'center'),
               ('จากข้อมูลภูมิสารสนเทศ', 0, 812, 38, CREAM, 'center'),
               ('สู่แผนที่ 3D', 0, 866, 38, CREAM, 'center'),
               ('© OpenStreetMap contributors', 0, 1086, 24, SOFT, 'center'),
               ('Overture Maps Foundation', 0, 1122, 24, SOFT, 'center'),
               ('Contains modified Copernicus Sentinel data 2026', 0, 1158, 24, SOFT, 'center'),
               ('Copernicus DEM © DLR/Airbus, provided under', 0, 1194, 24, SOFT, 'center'),
               ('COPERNICUS by the EU and ESA', 0, 1230, 24, SOFT, 'center'),
               ('ESA WorldCover 2021', 0, 1266, 24, SOFT, 'center'),
               ('ข้อมูลบางส่วนเป็นค่าสมมติเพื่อการนำเสนอ', 0, 1310, 24, SOFT, 'center'),
               ('(อาคาร ต้นไม้ หิน เมฆ)', 0, 1346, 24, SOFT, 'center')]),
}
for fn, text in (('ov_cap2.png', 'แนวภูเขาและผืนป่า'), ('ov_cap3.png', 'ลำน้ำและแหล่งน้ำ'),
                 ('ov_cap4.png', 'ใจกลางอำเภอวังสามหมอ'), ('ov_cap5.png', 'ภาพมุมสูงรอบภูเขา')):
    OVERLAYS[fn] = dict(grad=[(0.55, 0), (0.70, 110), (0.80, 160), (1.0, 190)],
                        bars=[(SAFE['left'], 1336, 8, 64)],
                        texts=[(text, SAFE['left'] + 30, 1330, 58, WHITE, 'left')])


def font(size, cache={}):
    if size not in cache:
        cache[size] = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM)
    return cache[size]


def gradient(stops):
    col = Image.new('L', (1, H))
    for y in range(H):
        t = y / (H - 1)
        a = stops[0][1] if t <= stops[0][0] else stops[-1][1]
        for (t0, a0), (t1, a1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                a = a0 + (a1 - a0) * (t - t0) / max(t1 - t0, 1e-9)
        col.putpixel((0, y), int(round(a)))
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    im.putalpha(col.resize((W, H)))
    return im


def build(spec):
    im = gradient(spec['grad'])
    d = ImageDraw.Draw(im)
    for x, y, w, h in spec['bars']:
        d.rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=2, fill=GOLD)
    box = (SAFE['left'], SAFE['top'], W - SAFE['right'], H - SAFE['bottom'])
    for text, x, y, size, colour, align in spec['texts']:
        xy, anchor = ((W / 2, y), 'ma') if align == 'center' else ((x, y), 'la')
        d.text(xy, text, font=font(size), fill=colour, anchor=anchor)
        l, t, r, b = d.textbbox(xy, text, font=font(size), anchor=anchor)
        # centred credits may use the right margin symmetrically; the left margin always applies
        right = W - SAFE['left'] if align == 'center' else box[2]
        if l < box[0] or t < box[1] or r > right or b > box[3]:
            print(f'  warning: "{text}" leaves the safe zone: ({l}, {t})-({r}, {b})')
    return im


def main():
    if not features.check('raqm'):
        sys.exit('Pillow has no libraqm: Thai text would render wrongly. See the docstring.')
    os.makedirs(OUT, exist_ok=True)
    for fn, spec in OVERLAYS.items():
        build(spec).save(os.path.join(OUT, fn), optimize=True)
        print('wrote', os.path.join('sources', 'short_overlays', 'vertical', fn))
    if '--guides' in sys.argv:
        g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(g)
        d.rectangle((0, 0, W, SAFE['top']), fill=(255, 0, 0, 70))
        d.rectangle((0, H - SAFE['bottom'], W, H), fill=(255, 0, 0, 70))
        d.rectangle((0, 0, SAFE['left'], H), fill=(255, 0, 0, 70))
        d.rectangle((W - SAFE['right'], 0, W, H), fill=(255, 0, 0, 70))
        g.save(os.path.join(OUT, '_guides.png'))
        print('wrote', os.path.join('sources', 'short_overlays', 'vertical', '_guides.png'))


if __name__ == '__main__':
    main()
