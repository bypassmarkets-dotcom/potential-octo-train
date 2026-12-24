"""STEP G - assemble the 29 s short video (9:16 vertical by default) + Thai overlays.

    python scripts/08_make_short.py                          # 9:16 draft from the PREVIEW footage
    python scripts/08_make_short.py --fit blur               # 9:16 draft, whole 16:9 frame on a blurred fill
    python scripts/08_make_short.py --format landscape       # the original 16:9 draft
    python scripts/08_make_short.py --source final --frames-root DIR   # 9:16 from FINAL vertical renders
    python scripts/08_make_short.py --plan                   # print the frames to render (JSON), for Colab

Plain Python + ffmpeg on PATH (no Blender). Output: 24 fps, H.264, yuv420p, silent.

--source preview (default) cuts renders/PREVIEW_all_cameras.mp4 (960x540, the 8 shots back to back,
10 s each). Vertical: a 9:16 window (304x540) is cut from each segment and pans with the subject
(see SEGS), then upscaled to 1080x1920 - an upscaled draft, not a re-render.
    -> renders/SHORT_wang_sam_mo_29s_9x16.mp4        (landscape: renders/SHORT_wang_sam_mo_29s.mp4)

--source final uses VERTICAL PNG sequences from scripts/04_render.py, rendered at --fps 24 so the
frame numbers match the preview. --frames-root holds one folder per camera, as 04_render.py writes
them: <root>/CAMERA_0N_*/VERTICAL_<QUALITY>/CAMERA_0N_*_####.png, or <root>/CAMERA_0N/... when the
render used --out. Any resolution works (e.g. --pct 50); frames are scaled to 1080x1920.
    -> renders/SHORT_wang_sam_mo_29s_9x16_<QUALITY>.mp4
--plan lists exactly which frames each shot needs (see colab/render_short_colab.ipynb).

Overlays: sources/short_overlays/ov_*.png (16:9) and sources/short_overlays/vertical/ov_*.png (9:16,
built by sources/short_overlays/make_vertical_overlays.py inside the 9:16 safe zone)."""
import argparse, glob, json, os, re, shutil, subprocess, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS, SHOT_S = 24, 10.0  # preview: 24 fps, each camera is a 10 s block
# (start s, end s in PREVIEW_all_cameras.mp4, 9:16 window centre at segment start -> end, 0..1 of width)
SEGS = [(2.5, 7.5, 0.40, 0.55),    # CAMERA_01 district boundary drifts right
        (13.5, 18.5, 0.50, 0.60),  # CAMERA_02 ridges and forest
        (33.0, 38.0, 0.42, 0.62),  # CAMERA_04 river, then the reservoir on the right
        (54.5, 59.5, 0.46, 0.48),  # CAMERA_06 town centre
        (61.0, 66.0, 0.45, 0.55),  # CAMERA_07 orbit over the hills
        (74.0, 78.0, 0.50, 0.50)]  # CAMERA_08 ground to aerial
OVERLAYS = [  # (file, start s, end s, fade s)
    ('ov_title.png', 0.0, 5.0, 0.5),
    ('ov_cap2.png', 5.0, 10.0, 0.4),
    ('ov_cap3.png', 10.0, 15.0, 0.4),
    ('ov_cap4.png', 15.0, 20.0, 0.4),
    ('ov_cap5.png', 20.0, 25.0, 0.4),
    ('ov_outro.png', 25.0, 29.0, 0.45),
]


def camera_names():
    with open(os.path.join(R, 'exports', 'camera_paths.json'), encoding='utf-8') as f:
        return [c['name'] for c in json.load(f)['cameras']]


def plan():
    """Frames (counted inside each shot from 1, as 04_render.py --start/--end) for every segment."""
    names, out = camera_names(), []
    for a, b, *_ in SEGS:
        shot = int(a // SHOT_S) + 1
        base = (shot - 1) * SHOT_S
        out.append(dict(shot=shot, camera=names[shot - 1], start=round((a - base) * FPS) + 1, end=round((b - base) * FPS)))
    return out


def find_frames(root, p, quality):
    """Folder + filename prefix of a camera's VERTICAL PNG sequence; exits if any needed frame is missing."""
    cands = []
    for d in sorted(glob.glob(os.path.join(root, f'CAMERA_{p["shot"]:02d}*'))):
        sub = os.path.join(d, f'VERTICAL_{quality}')
        cands += [sub, d] if os.path.isdir(sub) else [d]
    for d in cands:
        need = [os.path.join(d, f'{p["camera"]}_{i:04d}.png') for i in range(p['start'], p['end'] + 1)]
        have = [q for q in need if os.path.exists(q) and os.path.getsize(q)]
        if len(have) == len(need):
            return os.path.join(d, p['camera'] + '_%04d.png')
        if have:
            sys.exit(f'{d}: {len(need) - len(have)} of {len(need)} frames missing for shot {p["shot"]} '
                     f'(frames {p["start"]}-{p["end"]}); finish the render first')
    sys.exit(f'No frames for shot {p["shot"]} ({p["camera"]} {p["start"]}-{p["end"]}) under {root}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--format', choices=['vertical', 'landscape'], default='vertical')
    ap.add_argument('--source', choices=['preview', 'final'], default='preview')
    ap.add_argument('--fit', choices=['crop', 'blur'], default='crop', help='vertical from preview only')
    ap.add_argument('--frames-root', default=os.path.join(R, 'renders'), help='--source final: camera folders')
    ap.add_argument('--quality', default='FINAL', help='--source final: VERTICAL_<QUALITY> folder name')
    ap.add_argument('--crf', type=int, default=17)
    ap.add_argument('--out')
    ap.add_argument('--plan', action='store_true', help='print the render plan as JSON and exit')
    a = ap.parse_args()
    if a.plan:
        print(json.dumps(plan(), indent=1))
        return
    if a.source == 'final' and a.format != 'vertical':
        sys.exit('--source final is for the vertical short (04_render.py --format VERTICAL)')
    if not shutil.which('ffmpeg'):
        sys.exit('ffmpeg not found on PATH')

    vertical = a.format == 'vertical'
    W, H = (1080, 1920) if vertical else (1920, 1080)
    ovdir = os.path.join('sources', 'short_overlays', 'vertical' if vertical else '')
    total = sum(b - s for s, b, *_ in SEGS)
    out = a.out or os.path.join('renders', 'SHORT_wang_sam_mo_29s' + (
        '' if not vertical else '_9x16' if a.source == 'preview' else f'_9x16_{a.quality}') + '.mp4')

    cmd, fc = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error'], []
    if a.source == 'preview':
        cmd += ['-i', os.path.join('renders', 'PREVIEW_all_cameras.mp4')]
        for i, (s, b, c0, c1) in enumerate(SEGS):
            cut = f'[0:v]trim=start={s}:end={b},setpts=PTS-STARTPTS'
            if not vertical:
                fc.append(f'{cut},scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1[s{i}]')
            elif a.fit == 'crop':  # 9:16 window, centre moves linearly c0 -> c1 over the segment
                x = f'clip(({c0}+({c1}-{c0})*t/{b - s})*iw-ow/2\\,0\\,iw-ow)'
                fc.append(f"{cut},crop=w='2*trunc(ih*9/32)':h=ih:x='{x}':y=0,"
                          f'scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1[s{i}]')
            else:  # whole frame across the width over a blurred, darkened fill
                fc.append(f'{cut},fps={FPS},split[a{i}][b{i}];'
                          f'[a{i}]scale=-2:{H},crop={W}:{H},gblur=sigma=30,eq=brightness=-0.08[bg{i}];'
                          f'[b{i}]scale={W}:-2:flags=lanczos[fg{i}];'
                          f'[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,setsar=1[s{i}]')
        first = 1
    else:
        p = plan()
        for i, q in enumerate(p):
            cmd += ['-framerate', str(FPS), '-start_number', str(q['start']), '-i', find_frames(a.frames_root, q, a.quality)]
            fc.append(f'[{i}:v]trim=end_frame={q["end"] - q["start"] + 1},setpts=PTS-STARTPTS,'
                      f'scale={W}:{H}:flags=lanczos,format=yuv420p,setsar=1[s{i}]')
        first = len(p)
    for fn, *_ in OVERLAYS:
        cmd += ['-loop', '1', '-framerate', str(FPS), '-t', f'{total}', '-i', os.path.join(ovdir, fn)]
    fc.append(''.join(f'[s{i}]' for i in range(len(SEGS))) + f'concat=n={len(SEGS)}:v=1:a=0[base]')
    prev = 'base'
    for i, (fn, start, end, fade) in enumerate(OVERLAYS):
        fc.append(f'[{first + i}:v]format=rgba,fade=t=in:st={start}:d={fade}:alpha=1,'
                  f'fade=t=out:st={end - fade}:d={fade}:alpha=1[o{i}]')
        fc.append(f"[{prev}][o{i}]overlay=enable='between(t,{start},{end})':eof_action=pass[v{i}]")
        prev = f'v{i}'
    fc.append(f'[{prev}]fade=t=in:st=0:d=0.5,fade=t=out:st={total - 0.6}:d=0.6,format=yuv420p[out]')
    cmd += ['-filter_complex', ';'.join(fc), '-map', '[out]', '-r', str(FPS), '-t', f'{total}', '-c:v', 'libx264',
            '-preset', 'slow', '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', out]
    os.makedirs(os.path.dirname(os.path.join(R, out)) or R, exist_ok=True)
    print('Building', out, f'({W}x{H}, {total:.0f} s, source {a.source})...', flush=True)
    subprocess.run(cmd, cwd=R, check=True)
    print('Done:', os.path.join(R, out))


if __name__ == '__main__':
    main()
