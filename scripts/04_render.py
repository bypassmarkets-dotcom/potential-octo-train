"""STEP F - CLI render.
blender -b BASE_MAPS_BLENDER.blend -P scripts/04_render.py -- --shot 3 --format VERTICAL --quality FINAL --kind PNG [--fps 30 --start 1 --end 240 --step 1 --light MORNING --spp 32 --pct 50 --alpha --no-clouds --device OPTIX --out DIR]
--start/--end count inside the shot, from 1. --device (default CPU) renders on the GPU: OPTIX or CUDA (NVIDIA, e.g. Colab), HIP, METAL, ONEAPI. An image sequence skips frames that already exist, so a stopped job can resume."""
import bpy,sys,os,argparse,time
try: import resource
except ImportError: resource=None  # Windows has no resource module; peak memory is reported as -1
def peak_mb(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024 if resource else -1
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,R+'/scripts');import basemaps_tools as bt
a=argparse.ArgumentParser();g=a.add_argument;g('--shot',type=int,default=1);g('--format',default='LANDSCAPE',choices=bt.FORMATS);g('--quality',default='PREVIEW',choices=bt.QUALITY);g('--kind',default='PNG',choices=['PNG','EXR','MP4']);g('--fps',type=int,default=30);g('--start',type=int);g('--end',type=int);g('--step',type=int,default=1);g('--light',choices=bt.LIGHTING);g('--spp',type=int);g('--pct',type=int);g('--alpha',action='store_true');g('--no-clouds',action='store_true');g('--set',action='append',default=[]);g('--persistent',action='store_true',help='keep static data between frames: faster, more RAM');g('--out');g('--strips',type=int,default=1,help='split each frame into N horizontal strips to save RAM (PNG/EXR only)');g('--device',default='CPU',choices=['CPU','OPTIX','CUDA','HIP','METAL','ONEAPI'])
a=a.parse_args(sys.argv[sys.argv.index('--')+1:]);s=bpy.context.scene;bt.set_fps(s,a.fps);bt.apply_format(s,a.format);bt.apply_quality(s,a.quality)
def render_still(p):
    """One frame. With --strips N every strip is rendered and denoised alone with a 24 px overlap, then joined."""
    r=s.render
    if a.strips<2: bpy.ops.render.render(write_still=True);return
    import OpenImageIO as oiio,numpy as np
    H=r.resolution_y*r.resolution_percentage//100;rows=[];ext=os.path.splitext(p)[1];r.use_border=r.use_crop_to_border=True;r.border_min_x,r.border_max_x=0,1
    for i in range(a.strips):
        lo,hi=H*i//a.strips,H*(i+1)//a.strips;l2,h2=max(0,lo-24),min(H,hi+24);r.border_min_y,r.border_max_y=l2/H,h2/H;q=p[:-len(ext)]+f'.strip{i}'+ext;r.filepath=q
        bpy.ops.render.render(write_still=True);b=oiio.ImageBuf(q);px=b.get_pixels(oiio.FLOAT);spec=b.spec();n=px.shape[0];assert abs(n-(h2-l2))<=1,(n,h2-l2)
        rows.insert(0,px[n-(hi-l2):n-(lo-l2)]);del b;os.remove(q)
    r.use_border=r.use_crop_to_border=False;im=np.concatenate(rows);o=oiio.ImageSpec(im.shape[1],im.shape[0],im.shape[2],oiio.HALF if ext=='.exr' else oiio.UINT16)
    if ext!='.exr': o.attribute('oiio:ColorSpace','sRGB')
    w=oiio.ImageBuf(o);w.set_pixels(oiio.ROI(),im)
    if not w.write(p): raise RuntimeError(w.geterror())
def use_gpu(kind):
    """Cycles on the GPU; apply_quality() picks CPU for background runs, so this runs after it."""
    p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type=kind
    (p.refresh_devices if hasattr(p,'refresh_devices') else p.get_devices)()
    ds=[d for d in p.devices if d.type==kind]
    if not ds: sys.exit(f'No {kind} device found; check the GPU/driver or use --device CPU')
    for d in p.devices: d.use=d.type==kind
    s.cycles.device='GPU';print('GPU:',', '.join(d.name for d in ds),flush=True)
if a.device!='CPU':use_gpu(a.device)
if a.light:bt.apply_lighting(a.light)
if a.spp:s.cycles.samples=a.spp
if a.pct:s.render.resolution_percentage=a.pct
for q in a.set:k,v=q.split('=');bt.ctrl()[k]=type(bt.ctrl()[k])(float(v))
bt.transparent(s,a.alpha);s.render.use_persistent_data=a.persistent;bpy.data.collections['09_ATMOSPHERE_CLOUDS'].hide_render=a.no_clouds
c=bt.use_shot(s,a.shot);f0=c['shot_start'];lo=f0+(a.start or 1)-1;hi=f0+a.end-1 if a.end else c['shot_end'];out=a.out or f'{R}/renders/{c.name}/{a.format}_{a.quality}';os.makedirs(out,exist_ok=True)
if a.kind=='MP4': bt.apply_output(s,'MP4',f'{out}/{c.name}.mp4');s.frame_start,s.frame_end,s.frame_step=lo,hi,a.step;bpy.ops.render.render(animation=True)
else:
    e={'PNG':'png','EXR':'exr'}[a.kind]
    for f in range(lo,hi+1,a.step):
        p=f'{out}/{c.name}_{f-f0+1:04d}.{e}'
        if os.path.exists(p) and os.path.getsize(p):continue
        t=time.time();s.frame_set(f);s.camera=c;bt.apply_output(s,a.kind,p);render_still(p);print(f'FRAME {f-f0+1} {time.time()-t:.1f}s peakMB {peak_mb()}',flush=True)
