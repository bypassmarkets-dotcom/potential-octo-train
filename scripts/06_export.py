"""STEP G - exports for other tools. blender -b BASE_MAPS_BLENDER.blend -P scripts/06_export.py
Terrain files use the TRUE vertical scale (1.0). Camera files use the exaggeration set in the scene, because that is what the renders show.
The .blend is not saved. 1 unit = 100 m."""
import bpy,json,os,sys,math
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,R+'/scripts');import basemaps_tools as bt
X=R+'/exports';os.makedirs(X,exist_ok=True);S=bpy.context.scene;root=bpy.data.objects['GEO_ROOT'];ex=bt.ctrl()['vertical_exaggeration'];fps=S.render.fps
cams={'units':'1 unit = 100 m','axes':'Blender: X east, Y grid north, Z up','crs':'EPSG:32648','origin_utm':[root['origin_easting'],root['origin_northing']],'vertical_exaggeration':ex,'fps':fps,'cameras':[]}
for c in bt.cameras():
    fr=[]
    for f in range(c['shot_start'],c['shot_end']+1):
        S.frame_set(f);m=c.matrix_world;q=m.to_quaternion();fr.append({'frame':f,'position':[round(v,5) for v in m.translation],'quaternion_wxyz':[round(v,6) for v in q],'focal_mm':round(c.data.lens,3)})
    cams['cameras'].append({'name':c.name,'sensor_width_mm':c.data.sensor_width,'start':c['shot_start'],'end':c['shot_end'],'samples':fr})
json.dump(cams,open(X+'/camera_paths.json','w'))
def select(L):
    bpy.ops.object.select_all(action='DESELECT')
    for o in L:o.hide_set(False);o.hide_viewport=False;o.select_set(True)
    bpy.context.view_layer.objects.active=L[0]
# baked camera copies
C=[]
for d in cams['cameras']:
    o=bpy.data.objects.new('BAKED_'+d['name'],bpy.data.objects[d['name']].data.copy());S.collection.objects.link(o);o.rotation_mode='QUATERNION'
    for s in d['samples']: o.location=s['position'];o.rotation_quaternion=s['quaternion_wxyz'];o.keyframe_insert('location',frame=s['frame']);o.keyframe_insert('rotation_quaternion',frame=s['frame'])
    C.append(o)
select(C);bpy.ops.export_scene.fbx(filepath=X+'/cameras_animated.fbx',use_selection=True,object_types={'CAMERA'},bake_anim=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0,apply_unit_scale=False,global_scale=1)
# terrain with a plain texture material (procedural nodes do not travel)
m=bpy.data.materials.new('EXPORT_Terrain_S2');m.use_nodes=True;t=m.node_tree;b=[n for n in t.nodes if n.type=='BSDF_PRINCIPLED'][0];i=t.nodes.new('ShaderNodeTexImage');i.image=bpy.data.images.load(R+'/textures/TEX_core_S2_20261208_10m.jpg');t.links.new(i.outputs[0],b.inputs['Base Color']);b.inputs['Roughness'].default_value=.95
T=[]
for l in(1,2):
    me=bpy.data.objects[f'TERRAIN_WangSamMo_LOD{l}'].data.copy();me.materials.clear();me.materials.append(m);o=bpy.data.objects.new(f'WangSamMo_Terrain_{40*2**l}m',me);S.collection.objects.link(o);T.append(o)
select(T[:1]);bpy.ops.export_scene.gltf(filepath=X+'/terrain_80m.glb',export_format='GLB',use_selection=True,export_animations=False,export_image_format='AUTO')
select(T[1:]);bpy.ops.export_scene.fbx(filepath=X+'/terrain_160m.fbx',use_selection=True,object_types={'MESH'},bake_anim=False,apply_unit_scale=False,global_scale=1,path_mode='COPY',embed_textures=True)
bpy.ops.wm.obj_export(filepath=X+'/terrain_160m.obj',export_selected_objects=True,path_mode='STRIP')
print('EXPORT_DONE')
