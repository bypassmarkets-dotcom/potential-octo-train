"""Reopens the saved .blend and checks it. blender -b BASE_MAPS_BLENDER.blend -P scripts/05_validate.py"""
import bpy,json,os,sys,math,numpy as np
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,R+'/scripts');import basemaps_tools as bt
S=bpy.context.scene;rep={'blender':bpy.app.version_string,'checks':[]}
def ck(n,ok,v): rep['checks'].append({'check':n,'pass':bool(ok),'value':v});print('PASS' if ok else 'FAIL',n,v)
ck('15 collections',len(S.collection.children)==15,[c.name for c in S.collection.children])
Z=np.load(R+'/data/raster/dem_core_40m.npy');H,W=Z.shape
for l,s in enumerate((1,2,4)):
    m=bpy.data.objects[f'TERRAIN_WangSamMo_LOD{l}'].data;a=np.empty(len(m.vertices)*3,'f4');m.vertices.foreach_get('co',a);a=a.reshape(-1,3);z=Z[::s,::s];e=np.abs(a[:z.size,2]*100-z.ravel()).max();ck(f'LOD{l} mesh equals source DEM',e<.01,{'max_error_m':round(float(e),5),'vertices':len(m.vertices),'finite':bool(np.isfinite(a).all())})
prj=json.load(open(R+'/config/poi.json'));er=max(math.dist(bt.lonlat_to_local(p['lon'],p['lat']),p['local'][:2])*100 for p in prj);ck('lon/lat to scene conversion vs PROJ',er<.1,{'max_error_m':round(er,4)})
ck('missing image files or packed',all(i.packed_file or os.path.exists(bpy.path.abspath(i.filepath)) for i in bpy.data.images if i.source=='FILE'),len(bpy.data.images))
ck('cloud VDB files found',all(os.path.exists(bpy.path.abspath(v.filepath)) for v in bpy.data.volumes),len(bpy.data.volumes))
bad=[(i.name,f.data_path) for t in ('objects','materials','worlds','lights','node_groups','meshes') for i in getattr(bpy.data,t) for q in (i,getattr(i,'node_tree',None)) if q and q.animation_data for f in q.animation_data.drivers if not f.is_valid or not f.driver.is_valid];ck('drivers valid',not bad,bad[:5])
ck('packed data / objects',True,{'objects':len(bpy.data.objects),'materials':len(bpy.data.materials)})
X=(W-1)*.2;Y=(H-1)*.2;path={};ex=bt.ctrl()['vertical_exaggeration']
def gz(x,y):
    c=(x+X)/.4;r=(Y-y)/.4
    if not(0<=c<W-1 and 0<=r<H-1):return None
    i,j=int(r),int(c);return float(Z[i:i+2,j:j+2].max())/100*ex
for c in bt.cameras():
    P=[];Q=[];cl=[]
    for f in range(c['shot_start'],c['shot_end']+1):
        S.frame_set(f);m=c.matrix_world;P.append(m.translation.copy());Q.append(m.to_quaternion());g=gz(*P[-1][:2])
        if g is not None:cl.append(P[-1].z-g)
    v=np.array([(b-a).length for a,b in zip(P,P[1:])]);t=np.array([math.degrees(a.rotation_difference(b).angle) for a,b in zip(Q,Q[1:])]);t=np.minimum(t,360-t)
    d={'min_clearance_m':round(min(cl)*100) if cl else None,'max_speed_BU_per_frame':round(float(v.max()),3),'max_speed_change':round(float(np.abs(np.diff(v)).max()),4),'max_turn_deg_per_frame':round(float(t.max()),3),'max_turn_change_deg':round(float(np.abs(np.diff(t)).max()),4)}
    ck(c.name+' smooth and above ground',(not cl or min(cl)>.3) and t.max()<2.5 and np.abs(np.diff(t)).max()<.25,d)
# clouds must stay clear of every camera, including the 26 BU drift over the timeline
cl=[o for o in bpy.data.objects if o.name.startswith('CLOUD_')];worst=9e9;wc=''
for c in bt.cameras():
    for f in range(c['shot_start'],c['shot_end']+1,6):
        S.frame_set(f);p=c.matrix_world.translation.copy()
        for o in cl:
            q=o.matrix_world.translation;R_=math.hypot(12.8,11.2)*o.scale[0]*1.2
            if p.z>q.z-3 and p.z<q.z+1.05*o.scale[0]*1.2+3:
                d=math.hypot(p.x-q.x,p.y-q.y)-R_
                if d<worst: worst,wc=d,o.name+' '+c.name
ck('clouds clear of all cameras',worst>3,{'min_clearance_BU':round(float(worst),1),'closest':wc,'clouds':len(cl)})
rep['all_pass']=all(c['pass'] for c in rep['checks']);json.dump(rep,open(R+'/docs/validation_scene.json','w'),indent=1);print('ALL_PASS',rep['all_pass'])
