"""STEP G - assemble the 29 s short video from the existing PREVIEW footage + Thai overlays.

    python scripts/08_make_short.py

Reads renders/PREVIEW_all_cameras.mp4 and sources/short_overlays/ov_*.png, writes
renders/SHORT_wang_sam_mo_29s.mp4 (1920x1080, 24 fps, H.264, silent). Requires ffmpeg on PATH.
The source preview is 960x540, so the 1080p output is an upscaled draft, not a re-render."""
import os, shutil, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEGS = [(2.5, 7.5), (13.5, 18.5), (33.0, 38.0), (54.5, 59.5), (61.0, 66.0), (74.0, 78.0)]
OVERLAYS = [  # (file, start s, end s, fade s)
    ('ov_title.png', 0.0, 5.0, 0.5),
    ('ov_cap2.png', 5.0, 10.0, 0.4),
    ('ov_cap3.png', 10.0, 15.0, 0.4),
    ('ov_cap4.png', 15.0, 20.0, 0.4),
    ('ov_cap5.png', 20.0, 25.0, 0.4),
    ('ov_outro.png', 25.0, 29.0, 0.45),
]
if not shutil.which('ffmpeg'):
    sys.exit('ffmpeg not found on PATH')
total = sum(b - a for a, b in SEGS)
out = 'renders/SHORT_wang_sam_mo_29s.mp4'
cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', 'renders/PREVIEW_all_cameras.mp4']
for fn, start, end, fade in OVERLAYS:
    cmd += ['-loop', '1', '-framerate', '24', '-t', f'{total}', '-i', os.path.join('sources', 'short_overlays', fn)]
fc = []
for i, (a, b) in enumerate(SEGS):
    fc.append(f'[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,scale=1920:1080:flags=lanczos,fps=24,setsar=1[s{i}]')
fc.append('[s0][s1][s2][s3][s4][s5]concat=n=6:v=1:a=0[base]')
prev = 'base'
for i, (fn, start, end, fade) in enumerate(OVERLAYS):
    idx = i + 1
    fc.append(f'[{idx}:v]format=rgba,fade=t=in:st={start}:d={fade}:alpha=1,fade=t=out:st={end - fade}:d={fade}:alpha=1[o{i}]')
    fc.append(f'[{prev}][o{i}]overlay=enable=\'between(t,{start},{end})\':eof_action=pass[v{i}]')
    prev = f'v{i}'
fc.append(f'[{prev}]fade=t=in:st=0:d=0.5,fade=t=out:st={total - 0.6}:d=0.6,format=yuv420p[out]')
cmd += ['-filter_complex', ';'.join(fc), '-map', '[out]', '-r', '24', '-c:v', 'libx264', '-preset', 'slow',
        '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', out]
os.makedirs(os.path.join(R, 'renders'), exist_ok=True)
print('Building', out, f'({total:.0f} s)...', flush=True)
subprocess.run(cmd, cwd=R, check=True)
print('Done:', os.path.join(R, out))
