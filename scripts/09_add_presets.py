"""STEP G - add the 7 production camera presets as shots 9-15 (PRESET_01..07).
Run after 03_build_scene.py: that script rebuilds the .blend from scratch and removes these cameras.
  blender -b BASE_MAPS_BLENDER.blend -P scripts/09_add_presets.py
Re-running replaces the PRESET_ objects. Each preset is 240 frames, placed after the 8 existing shots.
Labels, lens and descriptions come from presets/production_presets.json. Saves the .blend in place."""
import bpy,sys,os,json,math
from mathutils import Vector
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,R+'/scripts');import basemaps_tools as bt

CFG=json.load(open(R+'/presets/production_presets.json',encoding='utf-8'))
S=bpy.context.scene;COL=bpy.data.collections['11_CAMERA_RIGS']
VE=bt.ctrl()['vertical_exaggeration']          # display-only Z scale on GEO_ROOT (see README)
N=240                                           # frames per preset shot
KEYS=[round(i*(N-1)/120) for i in range(121)]   # 121 keyframes (every 2 frames) per camera
LOOK=12                                         # road look-ahead, in road samples
TOWN=bt.lonlat_to_local(103.4373297,16.9495029) # Wang Sam Mo town node, config/poi.json

def gz(x,y): return bt.ground(x,y)*VE          # world Z of the ground, including exaggeration
def lerp(a,b,s): return a+(b-a)*s
def smooth(t): return t*t*(3-2*t)
def V(x,y,z): return Vector((x,y,z))
TZ=gz(*TOWN)

def p_orbit(k,t):
    a=2*math.pi*t;cx,cy=TOWN
    return V(cx+45*math.cos(a),cy+45*math.sin(a),TZ+30.),V(cx,cy,TZ+.3)
def p_top(k,t): return V(TOWN[0],TOWN[1],80.),V(TOWN[0],TOWN[1],TZ)
def smooth1d(v,w):
    """Moving average over +-w entries (used on terrain heights so the camera does not bob over bumps)."""
    return [sum(v[max(0,i-w):min(len(v),i+w+1)])/len(v[max(0,i-w):min(len(v),i+w+1)]) for i in range(len(v))]
def envelope1d(v,w):
    """Max over +-w entries: the camera stays above the highest ground near it."""
    return [max(v[max(0,i-w):min(len(v),i+w+1)]) for i in range(len(v))]
FLY=None
def p_flyover(k,t):
    global FLY
    if FLY is None:
        pts=[(lerp(-190,190,i/(N-1)),lerp(-120,30,i/(N-1))) for i in range(N+20)]  # extra 20 frames = look-ahead
        FLY=(pts,smooth1d(envelope1d([gz(x,y) for x,y in pts],10),15))
    pts,zs=FLY;x,y=pts[k];x2,y2=pts[k+20]
    return V(x,y,zs[k]+2.5),V(x2,y2,zs[k+20]+.5)
def p_city(k,t):
    s=smooth(t);x,y=lerp(TOWN[0]-18,TOWN[0]-5,s),lerp(TOWN[1]-18,TOWN[1]-5,s)
    return V(x,y,gz(x,y)+lerp(6.,1.5,s)),V(TOWN[0],TOWN[1],TZ+.3)
def p_region(k,t):
    s=smooth(t);return V(lerp(-380,-170,s),lerp(-420,-190,s),lerp(220.,120.,s)),V(TOWN[0],TOWN[1],TZ)
def p_zoom(k,t):
    s=smooth(t);x,y=lerp(TOWN[0]-32,TOWN[0]-2.5,s),lerp(TOWN[1]-32,TOWN[1]-2.5,s)
    return V(x,y,TZ+lerp(45.,.6,s)),V(TOWN[0],TOWN[1],TZ+.3)

def road_points():
    """Longest stretch of OSM primary roads (data/vector/roads_OSM.geojson, highway=primary) inside the
    surveyed terrain core, converted to scene XY and resampled to N evenly spaced points."""
    gj=json.load(open(R+'/data/vector/roads_OSM.geojson',encoding='utf-8'));runs=[]
    for f in gj['features']:
        if f['properties'].get('highway')!='primary' or f['geometry']['type']!='LineString': continue
        cur=[]
        for lon,lat in f['geometry']['coordinates']:
            x,y=bt.lonlat_to_local(lon,lat)
            if abs(x)<=222 and abs(y)<=270: cur.append((x,y))
            else:
                if len(cur)>1: runs.append(cur)
                cur=[]
        if len(cur)>1: runs.append(cur)
    poly=max(runs,key=len)
    dense=[]
    for a,b in zip(poly,poly[1:]):
        n=max(1,int(math.dist(a,b)/.2))
        dense+=[(lerp(a[0],b[0],k/n),lerp(a[1],b[1],k/n)) for k in range(n)]
    dense.append(poly[-1])
    poly=gauss_arc(dense,80)                       # 80 samples of 0.2 BU = 16 BU sigma
    d=[0.]
    for a,b in zip(poly,poly[1:]): d.append(d[-1]+math.dist(a,b))
    out=[];M=N+LOOK
    for i in range(M):
        s=d[-1]*i/(M-1);j=min(max(k for k in range(len(d)) if d[k]<=s),len(poly)-2)
        u=(s-d[j])/((d[j+1]-d[j]) or 1e-9);out.append((lerp(poly[j][0],poly[j+1][0],u),lerp(poly[j][1],poly[j+1][1],u)))
    return out
def gauss_arc(pts,sig):
    """Gaussian smoothing along the path, sig in samples. Weights are renormalised near the ends."""
    n=len(pts);H=int(3*sig);ker=[math.exp(-.5*(k/sig)**2) for k in range(-H,H+1)];out=[]
    for i in range(n):
        ws=sx=sy=0.
        for k in range(-H,H+1):
            j=i+k
            if 0<=j<n:
                w=ker[k+H];ws+=w;sx+=w*pts[j][0];sy+=w*pts[j][1]
        out.append((sx/ws,sy/ws))
    return out
def smooth_xy(pts,w=20):
    """Moving average over +-w samples: removes sharp OSM corners. Ends with a short window stay as sampled,
    so the speed at the start of the shot is not bunched."""
    out=list(pts);n=len(pts)
    for i in range(n):
        seg=pts[max(0,i-w):min(n,i+w+1)];out[i]=(sum(p[0] for p in seg)/len(seg),sum(p[1] for p in seg)/len(seg))
    return out
ROAD=None;ROADZ=None
def p_road(k,t):
    global ROAD,ROADZ
    if ROAD is None: ROAD=road_points();ROADZ=smooth1d(envelope1d([gz(x,y) for x,y in ROAD],10),15)
    x,y=ROAD[k];x2,y2=ROAD[k+LOOK]
    return V(x,y,ROADZ[k]+1.5),V(x2,y2,ROADZ[k+LOOK]+.5)

LINEAR={'ORBIT_VIEW','TERRAIN_FLYOVER','ROAD_FOLLOW'}
FN={'ORBIT_VIEW':p_orbit,'TOP_DOWN':p_top,'TERRAIN_FLYOVER':p_flyover,'CITY_APPROACH':p_city,
    'ROAD_FOLLOW':p_road,'REGION_REVEAL':p_region,'LOCATION_ZOOM':p_zoom}

def clean():
    """Remove earlier PRESET_ objects, markers and actions so a re-run replaces them."""
    for m in list(S.timeline_markers):
        if m.camera is not None and m.camera.name.startswith('PRESET_'): S.timeline_markers.remove(m)
    for o in list(bpy.data.objects):
        if o.name.startswith(('PRESET_','TGT_PRESET_')): bpy.data.objects.remove(o,do_unlink=True)
    for c in list(bpy.data.cameras):
        if c.name.startswith('PRESET_') and c.users==0: bpy.data.cameras.remove(c)
    for a in list(bpy.data.actions):
        if a.name.startswith(('PRESET_','TGT_PRESET_')) and a.users==0: bpy.data.actions.remove(a)

def build(idx,p,base):
    label=p['label'];start=base+N*(idx-1);name=f'PRESET_{idx:02d}_{label}';ortho=label=='TOP_DOWN'
    cd=bpy.data.cameras.new(name);cd.clip_end=3000.
    if ortho: cd.type='ORTHO';cd.ortho_scale=90.
    else: cd.lens=p['lens']
    cam=bpy.data.objects.new(name,cd);tgt=bpy.data.objects.new('TGT_'+name,None)
    tgt.empty_display_type='PLAIN_AXES';tgt.empty_display_size=2.
    COL.objects.link(cam);COL.objects.link(tgt)
    con=cam.constraints.new('TRACK_TO');con.target=tgt;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    pref=bpy.context.preferences.edit;old=pref.keyframe_new_interpolation_type
    pref.keyframe_new_interpolation_type='LINEAR' if label in LINEAR else 'BEZIER'  # constant speed for path presets
    for k in (range(N) if label in LINEAR else KEYS):   # path presets key every frame
        c,q=FN[label](k,k/(N-1));f=start+k
        cam.location=c;cam.keyframe_insert('location',frame=f)
        tgt.location=q;tgt.keyframe_insert('location',frame=f)
        if not ortho: cd.lens=p['lens'];cd.keyframe_insert('lens',frame=f)
    pref.keyframe_new_interpolation_type=old
    cam['shot_start']=start;cam['shot_end']=start+N-1;cam['shot_name']=label
    m=S.timeline_markers.new(name,frame=start);m.camera=cam
    return cam

clean()
existing=bt.cameras()
if len(existing)!=8: raise SystemExit(f'expected 8 existing shot cameras, found {len(existing)}')
base=max(c['shot_end'] for c in existing)+1
for i,p in enumerate(CFG['camera_presets'],1):
    cam=build(i,p,base);print('PRESET',cam.name,'shot',len(bt.cameras()),'frames',cam['shot_start'],cam['shot_end'])
S.frame_end=max(c['shot_end'] for c in bt.cameras())
bpy.ops.wm.save_mainfile()
print('SAVED',bpy.data.filepath)
