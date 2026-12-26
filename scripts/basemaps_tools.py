"""BASE MAPS tools: presets, POI, retiming, UI panel. Loaded inside the .blend and used by the CLI scripts."""
import bpy,math,json,os
FORMATS={'VERTICAL':(1080,1920),'LANDSCAPE':(1920,1080)}
QUALITY={'PREVIEW':dict(pct=25,spp=12,lod=1),'DRAFT':dict(pct=50,spp=24,lod=0),'FINAL':dict(pct=100,spp=96,lod=0)}
LIGHTING={'MORNING':dict(sun_elevation_deg=26.,sun_azimuth_deg=120.,sun_strength=8.0,sky_strength=.05,haze_visibility_km=160.),
 'MIDDAY':dict(sun_elevation_deg=48.,sun_azimuth_deg=175.,sun_strength=7.4,sky_strength=.055,haze_visibility_km=190.),
 'GOLDEN_HOUR':dict(sun_elevation_deg=9.,sun_azimuth_deg=248.,sun_strength=8.4,sky_strength=.075,haze_visibility_km=110.)}
def ctrl(): return bpy.data.objects['CTRL_MASTER']
def apply_format(s,name): s.render.resolution_x,s.render.resolution_y=FORMATS[name];s.render.pixel_aspect_x=s.render.pixel_aspect_y=1
def apply_quality(s,name):
    q=QUALITY[name];r=s.render;c=s.cycles;r.engine='CYCLES';c.device='CPU' if bpy.app.background else c.device;r.resolution_percentage=q['pct'];c.samples=q['spp'];c.use_adaptive_sampling=True;c.adaptive_threshold=.03 if name!='FINAL' else .012
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_prefilter='FAST';c.max_bounces=4;c.diffuse_bounces=2;c.glossy_bounces=2;c.transmission_bounces=0;c.volume_bounces=4;c.transparent_max_bounces=16;c.volume_max_steps=256;c.caustics_reflective=c.caustics_refractive=False;c.use_auto_tile=True;c.tile_size=1024;r.use_persistent_data=False;ctrl()['terrain_lod']=q['lod'];ctrl().update_tag()
def apply_look(s): v=s.view_settings;v.view_transform='AgX';v.look='AgX - Very High Contrast';v.exposure=-.15;v.gamma=1.
def apply_lighting(name):
    for k,v in LIGHTING[name].items(): ctrl()[k]=v
    ctrl().update_tag()
def transparent(s,on):
    s.render.film_transparent=on;s.render.image_settings.color_mode='RGBA' if on else 'RGB'
def apply_output(s,kind,path):
    r=s.render;r.filepath=path;i=r.image_settings;a=r.film_transparent
    if kind=='PNG': i.file_format='PNG';i.color_mode='RGBA' if a else 'RGB';i.color_depth='16'
    elif kind=='EXR': i.file_format='OPEN_EXR';i.color_mode='RGBA' if a else 'RGB';i.color_depth='16';i.exr_codec='DWAA'
    elif kind=='MP4': i.file_format='FFMPEG';i.color_mode='RGB';r.ffmpeg.format='MPEG4';r.ffmpeg.codec='H264';r.ffmpeg.constant_rate_factor='HIGH'
def _curves(a):
    """F-curves of an action. Blender <=4.x exposes Action.fcurves; 5.x stores them in layers > strips > channelbags."""
    if hasattr(a,'fcurves'): return list(a.fcurves)
    out=[]
    for layer in getattr(a,'layers',()):
        for strip in layer.strips:
            for bag in getattr(strip,'channelbags',()):
                out.extend(bag.fcurves)
    return out
def set_fps(s,fps):
    """Change FPS and keep every shot the same length in seconds."""
    old=s.render.fps
    if fps==old:return
    k=fps/old;g=lambda f:(f-1)*k+1
    for a in bpy.data.actions:
        for fc in _curves(a):
            for p in fc.keyframe_points: l,r=p.handle_left.copy(),p.handle_right.copy();p.co.x=g(p.co.x);p.handle_left=(g(l.x),l.y);p.handle_right=(g(r.x),r.y)
            fc.update()
    ends=[]
    for i,c in enumerate(cameras()): c['shot_start']=round((c['shot_start']-1)*k)+1;c['shot_end']=round(c['shot_end']*k);ends.append(c['shot_end'])
    for m in s.timeline_markers:
        if m.camera:m.frame=m.camera['shot_start']
    s.render.fps=fps;s.render.fps_base=1;s.frame_start,s.frame_end=1,max(ends)
def cameras(): return sorted([o for o in bpy.data.objects if o.type=='CAMERA' and 'shot_start' in o],key=lambda o:o.name)
def use_shot(s,i):
    c=cameras()[i-1];s.frame_start,s.frame_end=c['shot_start'],c['shot_end'];s.frame_set(s.frame_start);s.camera=c;return c
def lonlat_to_local(lon,lat):
    """WGS84 -> scene XY (UTM 48N, no external libraries)."""
    r=bpy.data.objects['GEO_ROOT'];a=6378137.;f=1/298.257223563;e2=f*(2-f);k0=.9996;p=math.radians(lat);l=math.radians(lon-105);n=a/math.sqrt(1-e2*math.sin(p)**2);t=math.tan(p)**2;ep=e2/(1-e2);c=ep*math.cos(p)**2;A=l*math.cos(p)
    M=a*((1-e2/4-3*e2**2/64-5*e2**3/256)*p-(3*e2/8+3*e2**2/32+45*e2**3/1024)*math.sin(2*p)+(15*e2**2/256+45*e2**3/1024)*math.sin(4*p)-35*e2**3/3072*math.sin(6*p))
    E=k0*n*(A+(1-t+c)*A**3/6+(5-18*t+t*t+72*c-58*ep)*A**5/120)+500000;N=k0*(M+n*math.tan(p)*(A*A/2+(5-t+9*c+4*c*c)*A**4/24+(61-58*t+t*t+600*c-330*ep)*A**6/720))
    return (E-r['origin_easting'])/100,(N-r['origin_northing'])/100
def ground(x,y):
    m=bpy.data.objects['TERRAIN_WangSamMo_LOD0'].data;W=1141;H=1381;c=round((x+(W-1)*.2)/.4);r=round(((H-1)*.2-y)/.4)
    if not(0<=c<W and 0<=r<H): raise ValueError('POI outside the core terrain')
    return m.vertices[r*W+c].co.z
def add_poi(name,lon,lat):
    """Marker with a live text label at a WGS84 coordinate. Verify the coordinate yourself first."""
    x,y=lonlat_to_local(lon,lat);z=ground(x,y);col=bpy.data.collections['08_POI_LANDMARKS'];e=bpy.data.objects.new('POI_user_'+name,None);col.objects.link(e);e.parent=bpy.data.objects['GEO_ROOT'];e.location=(x,y,z);e.empty_display_type='SINGLE_ARROW';e.empty_display_size=3;e['lon'],e['lat']=lon,lat
    t=bpy.data.curves.new('LABEL_user_'+name,'FONT');t.body=name;t.align_x='CENTER';f=[q for q in bpy.data.fonts if 'Thai' in q.name];t.font=f[0] if f else t.font;t.materials.append(bpy.data.materials['MAT_LABEL_Pin']);o=bpy.data.objects.new(t.name,t);col.objects.link(o);o.location=(x,y,z*ctrl()['vertical_exaggeration']+.35);m=o.modifiers.new('GN_ScreenBillboard','NODES');m.node_group=bpy.data.node_groups['GN_ScreenBillboard'];return e
# ---- UI
class BM_OT_preset(bpy.types.Operator):
    bl_idname='basemaps.preset';bl_label='Apply preset';bl_options={'REGISTER','UNDO'}
    kind:bpy.props.StringProperty();value:bpy.props.StringProperty()
    def execute(self,c):
        s=c.scene;k,v=self.kind,self.value
        if k=='FORMAT':apply_format(s,v)
        elif k=='QUALITY':apply_quality(s,v)
        elif k=='LIGHT':apply_lighting(v)
        elif k=='FPS':set_fps(s,int(v))
        elif k=='SHOT':
            if v=='0':s.frame_start,s.frame_end=1,max(q['shot_end'] for q in cameras())
            else:use_shot(s,int(v))
        elif k=='ALPHA':transparent(s,not s.render.film_transparent)
        return {'FINISHED'}
class BM_OT_poi(bpy.types.Operator):
    bl_idname='basemaps.add_poi';bl_label='Add POI';bl_options={'REGISTER','UNDO'}
    name:bpy.props.StringProperty(name='Name');lon:bpy.props.FloatProperty(name='Longitude',default=103.4373,precision=6);lat:bpy.props.FloatProperty(name='Latitude',default=16.9495,precision=6)
    def invoke(self,c,e): return c.window_manager.invoke_props_dialog(self)
    def execute(self,c): add_poi(self.name,self.lon,self.lat);return {'FINISHED'}
class BM_PT_main(bpy.types.Panel):
    bl_label='BASE MAPS';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='BASE MAPS'
    def draw(self,c):
        l=self.layout
        for t,k,vs in(('Format','FORMAT',FORMATS),('Quality','QUALITY',QUALITY),('Light','LIGHT',LIGHTING),('FPS','FPS',('24','30','60')),('Shot (0 = all)','SHOT',[str(i) for i in range(9)])):
            l.label(text=t);r=l.row(align=True)
            for v in vs:o=r.operator('basemaps.preset',text=v.replace('_',' ').title());o.kind,o.value=k,v
        o=l.operator('basemaps.preset',text='Toggle transparent background');o.kind='ALPHA';l.operator('basemaps.add_poi');b=l.box();q=bpy.data.objects.get('CTRL_MASTER')
        if q:
            for k in q.keys():
                if isinstance(q[k],(int,float)):b.prop(q,f'["{k}"]',text=k.replace('_',' '))
CLS=(BM_OT_preset,BM_OT_poi,BM_PT_main)
def register():
    for c in CLS:
        try:bpy.utils.register_class(c)
        except ValueError:pass
def unregister():
    for c in reversed(CLS):bpy.utils.unregister_class(c)
if __name__ in('__main__','basemaps_tools.py'):register()
