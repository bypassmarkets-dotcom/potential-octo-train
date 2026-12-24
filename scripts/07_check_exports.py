"""Re-imports every export into an empty Blender and compares it with the source. blender -b --factory-startup -P scripts/07_check_exports.py"""
import bpy,json,os,numpy as np
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));X=R+'/exports';Z=np.load(R+'/data/raster/dem_core_40m.npy');rep=[]
def ck(n,ok,v): rep.append({'check':n,'pass':bool(ok),'value':v});print('PASS' if ok else 'FAIL',n,v)
def clear(): bpy.ops.wm.read_factory_settings(use_empty=True)
for f,op,s in(('terrain_80m.glb',bpy.ops.import_scene.gltf,2),('terrain_160m.fbx',bpy.ops.import_scene.fbx,4),('terrain_160m.obj',bpy.ops.wm.obj_import,4)):
    clear();op(filepath=X+'/'+f);o=[q for q in bpy.context.scene.objects if q.type=='MESH'][0];n=len(o.data.vertices);a=np.empty(n*3,'f4');o.data.vertices.foreach_get('co',a);M=np.array(o.matrix_world);w=a.reshape(-1,3)@M[:3,:3].T+M[:3,3]
    sz=w.max(0)-w.min(0);ck(f,abs(sz[0]-456)<.05 and abs(sz[1]-552)<.05 and abs(w[:,2].max()*100-Z[::s,::s].max())<1 and len(o.data.uv_layers)>0,{'vertices':n,'size_units':[round(float(v),3) for v in sz],'top_m':round(float(w[:,2].max()*100),1),'source_top_m':round(float(Z[::s,::s].max()),1),'images':len([i for i in bpy.data.images if i.size[0]])})
clear();J=json.load(open(X+'/camera_paths.json'));bpy.context.scene.render.fps=J['fps'];bpy.ops.import_scene.fbx(filepath=X+'/cameras_animated.fbx');err=0;cs=[o for o in bpy.context.scene.objects if o.type=='CAMERA']
off=None
for c in J['cameras']:
    o=bpy.data.objects.get('BAKED_'+c['name'])
    if not o: err=9e9;continue
    best=9e9
    for d in(0,1,-1):
        e=0
        for k in(0,60,120,len(c['samples'])-1):
            q=c['samples'][k];bpy.context.scene.frame_set(q['frame']+d);e=max(e,float(np.linalg.norm(np.array(o.matrix_world.translation)-q['position'])))
        if e<best:best,off=e,d
    err=max(err,best)
ck('cameras_animated.fbx',len(cs)==8 and err<.05,{'cameras':len(cs),'max_position_error_m':round(err*100,3),'frame_offset':off})
json.dump(rep,open(R+'/docs/validation_exports.json','w'),indent=1);print('ALL_PASS',all(r['pass'] for r in rep))
