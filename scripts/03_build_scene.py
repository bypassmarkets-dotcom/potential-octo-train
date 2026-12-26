"""STEP B-E - builds BASE_MAPS_BLENDER.blend from data/. Run: blender -b --factory-startup -P scripts/03_build_scene.py
1 BU = 100 m. Raw elevation is stored in the meshes; exaggeration is only the Z scale of GEO_ROOT."""
import bpy,bmesh,json,os,sys,math,numpy as np
from mathutils import Vector,noise
from mathutils.geometry import tessellate_polygon
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,R+'/scripts')
G=json.load(open(R+'/config/geo.json'));POI=json.load(open(R+'/config/poi.json'));V=np.load(R+'/data/vector/vectors_local.npz')
x0,y0,x1,y1=G['core_bounds'];cx,cy=G['origin_utm'];SX,SY=(x1-x0)/100,(y1-y0)/100;CELL=.4
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
bpy.ops.wm.save_as_mainfile(filepath=R+'/BASE_MAPS_BLENDER.blend')
S=bpy.context.scene;S.name='BASE_MAPS_BLENDER'
NAMES=['00_SCENE_MASTER','01_GEO_REFERENCE','02_TERRAIN_MESH','03_MOUNTAIN_SYSTEM','04_FOREST_SYSTEM','05_WATER_SYSTEM','06_ROAD_NETWORK','07_URBAN_SETTLEMENT','08_POI_LANDMARKS','09_ATMOSPHERE_CLOUDS','10_LIGHTING_SYSTEM','11_CAMERA_RIGS','12_ANIMATION_CONTROLS','13_VIDEO_OUTPUT','14_ASSET_LIBRARY']
COL={}
for n in NAMES: c=bpy.data.collections.new(n);S.collection.children.link(c);COL[n[:2]]=c
def add(name,data,col,parent=None):
    o=bpy.data.objects.new(name,data);COL[col].objects.link(o)
    if parent:o.parent=parent
    return o
def empty(name,col,kind='PLAIN_AXES',size=5,parent=None):
    o=add(name,None,col,parent);o.empty_display_type=kind;o.empty_display_size=size;return o
CTRL=empty('CTRL_MASTER','00','CIRCLE',40)
P={'vertical_exaggeration':(1.6,1,5,'Display-only Z scale. Source elevation is untouched'),'terrain_lod':(0,0,2,'0=40 m, 1=80 m, 2=160 m'),
 'sun_elevation_deg':(26.,2,90,''),'sun_azimuth_deg':(120.,0,360,'Clockwise from grid north'),'sun_strength':(8.0,0,20,''),'sky_strength':(.05,0,1,''),
 'haze_visibility_km':(160.,5,400,'Distance where haze reaches 63%'),'haze_amount':(1.,0,1,''),'saturation':(1.35,0,2,''),
 'detail_strength':(1.0,0.,2.,'Strength of procedural surface detail and micro-bump'),
 'boundary_opacity':(0.,0,1,'District line drawn in the terrain material'),'outside_dim':(0.,0,1,'Darken terrain outside the district'),'boundary_width_m':(70.,10,400,''),
 'label_opacity':(0.,0,1,''),'road_width_boost':(1.,1,10,'1 = real width'),'road_highlight':(0.,0,1,'Glow on primary and secondary roads'),
 'tree_radius':(24.,2,40,'BU, forest scatter radius'),'tree_density':(1.,0,1,''),'building_radius':(90.,5,300,'BU')}
for k,(v,a,b,d) in P.items(): CTRL[k]=v;CTRL.id_properties_ui(k).update(min=a,max=b,soft_min=a,soft_max=b,description=d)
ROOT=empty('GEO_ROOT','01','ARROWS',30)
for k,v in {'crs':'EPSG:32648','origin_easting':cx,'origin_northing':cy,'origin_lon':G['origin_lonlat'][0],'origin_lat':G['origin_lonlat'][1],'metres_per_unit':100.}.items(): ROOT[k]=v
def drv(id_,path,expr,idx=-1,**vs):
    f=id_.driver_add(path,idx) if idx>=0 else id_.driver_add(path);d=f.driver;d.type='SCRIPTED'
    for n,p in vs.items(): v=d.variables.new();v.name=n;v.targets[0].id=CTRL;v.targets[0].data_path=f'["{p}"]'
    d.expression=expr
def fcurves(o):
    """F-curves of an object's action; Blender 5.x moved them into layers > strips > channelbags."""
    a=o.animation_data.action
    if hasattr(a,'fcurves'): return list(a.fcurves)
    out=[]
    for layer in getattr(a,'layers',()):
        for strip in layer.strips:
            for bag in getattr(strip,'channelbags',()): out.extend(bag.fcurves)
    return out
drv(ROOT,'scale','e',2,e='vertical_exaggeration')
# ---------- node helpers
class N:
    def __init__(s,t): s.t=t
    def n(s,ty,ins=None,**kw):
        a=s.t.nodes.new(ty)
        for k,v in kw.items(): setattr(a,k,v)
        for k,v in (ins or {}).items(): s.put(a.inputs[k],v)
        return a
    def put(s,i,v):
        if isinstance(v,bpy.types.NodeSocket): s.t.links.new(v,i)
        elif isinstance(v,bpy.types.Node): s.t.links.new(v.outputs[0],i)
        elif v is not None: i.default_value=v
    def m(s,op,a,b=None,c=None,clamp=False):
        q=s.n('ShaderNodeMath',operation=op,use_clamp=clamp)
        for i,v in enumerate((a,b,c)): s.put(q.inputs[i],v)
        return q.outputs[0]
    def vm(s,op,a,b=None,sc=None):
        q=s.n('ShaderNodeVectorMath',operation=op);s.put(q.inputs[0],a);s.put(q.inputs[1],b)
        if sc is not None: s.put(q.inputs['Scale'],sc)
        return q.outputs['Value'] if op in('LENGTH','DISTANCE','DOT_PRODUCT') else q.outputs[0]
    def mr(s,v,a,b,c=0.,d=1.,smooth=True): return s.n('ShaderNodeMapRange',{'Value':v,'From Min':a,'From Max':b,'To Min':c,'To Max':d},interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR').outputs[0]
    def mix(s,f,a,b,bt='MIX'):
        q=s.n('ShaderNodeMix',data_type='RGBA',blend_type=bt);s.put(q.inputs[0],f);s.put(q.inputs[6],a);s.put(q.inputs[7],b);return q.outputs[2]
    def sep(s,v): return s.n('ShaderNodeSeparateXYZ',{0:v}).outputs
    def com(s,x=0.,y=0.,z=0.): return s.n('ShaderNodeCombineXYZ',{0:x,1:y,2:z}).outputs[0]
    def val(s,prop,expr='v'):
        q=s.n('ShaderNodeValue',label='CTRL '+prop);drv(q.outputs[0],'default_value',expr,v=prop);return q.outputs[0]
def img(p,nc=False):
    i=bpy.data.images.load(R+'/'+p,check_existing=True);i.filepath='//'+p
    if nc:i.colorspace_settings.name='Non-Color'
    return i
# DEM as float EXR (raw metres) for Geometry Nodes
Z=np.load(R+'/data/raster/dem_core_40m.npy');H,W=Z.shape
if not os.path.exists(R+'/textures/DEM_core_40m_metres.exr'):
    d=bpy.data.images.new('tmp',W,H,float_buffer=True,alpha=False);q=np.ones((H,W,4),'f4');q[...,:3]=Z[::-1,:,None];d.pixels.foreach_set(q.ravel());d.filepath_raw=R+'/textures/DEM_core_40m_metres.exr';d.file_format='OPEN_EXR';d.save();bpy.data.images.remove(d)
I_dem=img('textures/DEM_core_40m_metres.exr',True)
I_core=img('textures/TEX_core_S2_20261208_10m.jpg');I_wide=img('textures/TEX_wide_S2_110m.jpg');I_sdf=img('textures/SDF_boundary_road_water_20m.png',True);I_for=img('textures/MASK_forest_WorldCover_20m.png',True);I_tree=img('textures/MASK_trees_20m.png',True)
def zat(x,y):
    c=np.clip((np.asarray(x)+SX/2)/CELL,0,W-1.001);r=np.clip((SY/2-np.asarray(y))/CELL,0,H-1.001);i,j=r.astype(int),c.astype(int);a,b=r-i,c-j
    return ((Z[i,j]*(1-b)+Z[i,j+1]*b)*(1-a)+(Z[i+1,j]*(1-b)+Z[i+1,j+1]*b)*a)/100
# ---------- atmosphere group
def sky(n,vec):
    x=n.sep(vec);v=n.vm('NORMALIZE',n.com(x[0],x[1],n.m('MAXIMUM',x[2],.09)))
    k=n.n('ShaderNodeTexSky')
    vi=k.inputs.get('Vector')
    if vi is not None and vi.enabled: n.put(vi,vec)  # 5.x sky derives direction itself
    ids={e.identifier for e in k.bl_rna.properties['sky_type'].enum_items}
    k.sky_type='MULTIPLE_SCATTERING' if 'MULTIPLE_SCATTERING' in ids else 'NISHITA'  # 5.x renamed Nishita
    k.sun_disc=False;k.altitude=300;k.air_density=1.0;k.ozone_density=1.6
    setattr(k,'aerosol_density' if hasattr(k,'aerosol_density') else 'dust_density',.7)  # 5.x renamed dust_density
    drv(k,'sun_elevation','radians(v)',v='sun_elevation_deg');drv(k,'sun_rotation','radians(v)',v='sun_azimuth_deg');return k.outputs[0]
AP=bpy.data.node_groups.new('NG_AerialPerspective','ShaderNodeTree');AP.interface.new_socket('Shader',in_out='INPUT',socket_type='NodeSocketShader');AP.interface.new_socket('Shader',in_out='OUTPUT',socket_type='NodeSocketShader')
n=N(AP);gi=n.n('NodeGroupInput');go=n.n('NodeGroupOutput');dist=n.n('ShaderNodeCameraData').outputs['View Distance']
f=n.m('SUBTRACT',1.,n.m('EXPONENT',n.m('DIVIDE',n.m('MULTIPLY',dist,-.1),n.val('haze_visibility_km'))))
f=n.m('MULTIPLY',n.m('MULTIPLY',f,n.val('haze_amount')),n.n('ShaderNodeLightPath').outputs['Is Camera Ray'])
em=n.n('ShaderNodeEmission',{'Color':sky(n,n.vm('SCALE',n.n('ShaderNodeNewGeometry').outputs['Incoming'],sc=-1.)),'Strength':n.val('sky_strength')})
n.put(go.inputs[0],n.n('ShaderNodeMixShader',{0:f,1:gi.outputs[0],2:em}))
Wd=bpy.data.worlds.new('WORLD_Atmosphere');S.world=Wd;Wd.use_nodes=True;Wd.node_tree.nodes.clear();n=N(Wd.node_tree)
n.n('ShaderNodeOutputWorld',{0:n.n('ShaderNodeBackground',{0:sky(n,n.n('ShaderNodeTexCoord').outputs['Generated']),1:n.val('sky_strength')})})
def material(name,haze=True):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes.clear();n=N(m.node_tree)
    def out(sh):
        if haze: g=n.n('ShaderNodeGroup');g.node_tree=AP;n.put(g.inputs[0],sh);sh=g.outputs[0]
        n.n('ShaderNodeOutputMaterial',{0:sh})
    return m,n,out
T=lambda n,i,v,ip='Linear':n.n('ShaderNodeTexImage',{0:v},image=i,interpolation=ip,extension='EXTEND').outputs[0]
# terrain material
MT,n,out=material('MAT_Terrain_Core');oc=n.n('ShaderNodeTexCoord').outputs['Object'];o_=n.sep(oc)
uv=n.com(n.m('MULTIPLY_ADD',o_[0],1/SX,.5),n.m('MULTIPLY_ADD',o_[1],1/SY,.5));flat=n.com(o_[0],o_[1])
col=n.n('ShaderNodeHueSaturation',{'Saturation':n.val('saturation'),'Color':T(n,I_core,uv,'Cubic')}).outputs[0]
dist=n.n('ShaderNodeCameraData').outputs['View Distance'];near=n.mr(dist,190.,6.)
n1=n.n('ShaderNodeTexNoise',{'Vector':flat,'Scale':9.,'Detail':6.,'Roughness':.65}).outputs[0]
forest=T(n,I_for,uv);vor=n.n('ShaderNodeTexVoronoi',{'Vector':flat,'Scale':10.}).outputs['Distance']
D=n.val('detail_strength')
grain=n.n('ShaderNodeTexNoise',{'Vector':flat,'Scale':55.,'Detail':4.,'Roughness':.7}).outputs[0]
patch=n.n('ShaderNodeTexNoise',{'Vector':flat,'Scale':1.6,'Detail':2.,'Roughness':.55}).outputs[0]
canopy=n.m('MULTIPLY',n.m('SUBTRACT',grain,.5),n.m('ADD',n.m('MULTIPLY',forest,.9),.25))
field=n.m('MULTIPLY',n.m('SUBTRACT',patch,.5),n.m('SUBTRACT',1.,n.m('MULTIPLY',forest,.5)))
tex=n.m('ADD',n.m('ADD',n.m('MULTIPLY',n.m('SUBTRACT',n1,.5),1.5),n.m('MULTIPLY',forest,n.m('SUBTRACT',.35,vor))),n.m('MULTIPLY',n.m('ADD',canopy,n.m('MULTIPLY',field,.6)),D))
col=n.vm('SCALE',col,sc=n.m('MAXIMUM',.22,n.m('SUBTRACT',1.,n.m('MULTIPLY',n.m('MULTIPLY',forest,D),.50))))
col=n.vm('SCALE',col,sc=n.m('MAXIMUM',.25,n.m('MULTIPLY_ADD',n.m('MULTIPLY',tex,near),.75,1.)))
slope=n.sep(n.n('ShaderNodeNewGeometry').outputs['Normal'])[2]
rock=n.n('ShaderNodeValToRGB',{0:n.n('ShaderNodeTexNoise',{'Vector':n.vm('MULTIPLY',oc,(1.,1.,9.)),'Scale':2.2,'Detail':7.}).outputs[0]}).outputs[0]
r_=rock.node.color_ramp.elements;r_[0].position=.3;r_[0].color=(.08,.065,.052,1);r_[1].position=.72;r_[1].color=(.40,.33,.25,1)
col=n.mix(n.m('MULTIPLY',n.mr(slope,.80,.55),.8),col,rock)
sd=n.sep(T(n,I_sdf,uv));dm=n.m('MULTIPLY',n.m('SUBTRACT',sd[0],128/255),255*8.)
col=n.vm('SCALE',col,sc=n.m('SUBTRACT',1.,n.m('MULTIPLY',n.mr(dm,0.,-160.),n.m('MULTIPLY',n.val('outside_dim'),.75))))
bump=n.n('ShaderNodeBump',{'Strength':.8,'Distance':n.m('MULTIPLY',near,.11),'Height':tex})
mb=n.n('ShaderNodeBump',{'Strength':n.m('MULTIPLY',D,.45),'Distance':n.m('MULTIPLY',near,.025),'Height':n.m('ADD',n.m('MULTIPLY',grain,forest),n.m('MULTIPLY',patch,.35))})
n.t.links.new(bump.outputs['Normal'],mb.inputs['Normal'])
rough=n.m('ADD',.92,n.m('MULTIPLY',n.m('SUBTRACT',n1,.5),.12))
bs=n.n('ShaderNodeBsdfPrincipled',{'Base Color':col,'Roughness':rough,'Specular IOR Level':.25,'Normal':mb.outputs[0]})
bw=n.val('boundary_width_m');ln=n.m('MULTIPLY',n.mr(n.m('ABSOLUTE',dm),bw,n.m('MULTIPLY',bw,.45)),n.val('boundary_opacity'))
rl=n.m('MULTIPLY',n.mr(n.m('MULTIPLY',sd[1],255*4.),60.,22.),n.val('road_highlight'))
a=n.n('ShaderNodeMixShader',{0:rl,1:bs,2:n.n('ShaderNodeEmission',{0:(1,.93,.78,1),1:1.3})})
out(n.n('ShaderNodeMixShader',{0:ln,1:a,2:n.n('ShaderNodeEmission',{0:(1.,.62,.12,1),1:2.2})}).outputs[0])
MW,n,out=material('MAT_Terrain_Wide');o_=n.sep(n.n('ShaderNodeTexCoord').outputs['Object']);w=G['wide_half_m']/50
c=n.n('ShaderNodeHueSaturation',{'Saturation':n.val('saturation'),'Color':T(n,I_wide,n.com(n.m('MULTIPLY_ADD',o_[0],1/w,.5),n.m('MULTIPLY_ADD',o_[1],1/w,.5)))}).outputs[0]
c=n.vm('SCALE',c,sc=n.m('SUBTRACT',1.,n.m('MULTIPLY',n.val('outside_dim'),.75)))
wo=n.n('ShaderNodeTexCoord').outputs['Object'];wn=n.n('ShaderNodeTexNoise',{'Vector':wo,'Scale':2.5,'Detail':4.,'Roughness':.6}).outputs[0]
wb=n.n('ShaderNodeBump',{'Strength':.5,'Distance':.25,'Height':wn})
out(n.n('ShaderNodeBsdfPrincipled',{'Base Color':c,'Roughness':n.m('ADD',.92,n.m('MULTIPLY',n.m('SUBTRACT',wn,.5),.10)),'Specular IOR Level':.2,'Normal':wb.outputs[0]}).outputs[0])
# ---------- terrain meshes
def grid(name,x,y,z,mat,skirt=0,uvs=False,cut=None):
    h,w=z.shape;X,Y=np.meshgrid(x,y);v=np.stack([X,Y,z],-1).reshape(-1,3).astype('f4');i=np.arange(h*w).reshape(h,w)
    q=np.stack([i[1:,:-1],i[1:,1:],i[:-1,1:],i[:-1,:-1]],-1).reshape(-1,4)
    if cut is not None: q=q[~cut.reshape(-1)[q].all(1)]
    if skirt:
        ring=np.concatenate([i[0,:-1],i[:-1,-1],i[-1,:0:-1],i[:0:-1,0]]);s=v[ring].copy();s[:,2]-=skirt;b=len(v)+np.arange(len(ring));v=np.concatenate([v,s])
        q=np.concatenate([q,np.stack([ring,np.roll(ring,-1),np.roll(b,-1),b],-1)])
    me=bpy.data.meshes.new(name);me.vertices.add(len(v));me.vertices.foreach_set('co',v.ravel());me.loops.add(q.size);me.loops.foreach_set('vertex_index',q.ravel().astype('i4'));me.polygons.add(len(q));me.polygons.foreach_set('loop_start',np.arange(0,q.size,4,dtype='i4'))
    if uvs: u=me.uv_layers.new(name='UVMap');p=v[q.ravel()];u.data.foreach_set('uv',np.c_[p[:,0]/SX+.5,p[:,1]/SY+.5].astype('f4').ravel())
    me.update(calc_edges=True);me.validate();me.shade_smooth();me.materials.append(mat);return me
X=np.arange(W)*CELL-SX/2;Y=SY/2-np.arange(H)*CELL
for l,s in enumerate((1,2,4)):
    o=add(f'TERRAIN_WangSamMo_LOD{l}',grid(f'TERRAIN_WangSamMo_LOD{l}',X[::s],Y[::s],Z[::s,::s]/100,MT,1.,l>0),'02',ROOT)
    o['cell_m']=40*s;o['source']='Copernicus DEM GLO-30';o.hide_viewport=l<2;drv(o,'hide_render',f'v!={l}',v='terrain_lod')
Zw=np.load(R+'/data/raster/dem_wide_400m.npy')/100;k=np.arange(Zw.shape[0])*4-G['wide_half_m']/100;XX,YY=np.meshgrid(k,-k);ins=(abs(XX)<SX/2)&(abs(YY)<SY/2);deep=(abs(XX)<SX/2-9)&(abs(YY)<SY/2-9);Zw=Zw-ins*.6
add('TERRAIN_Surroundings_400m',grid('TERRAIN_Surroundings_400m',k,-k,Zw,MW,cut=deep),'02',ROOT)
# ---------- boundary
def poly(name,L,col,cyc=False,bevel=0,mat=None):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=bevel
    for p in L: s=c.splines.new('POLY');s.points.add(len(p)-1);s.points.foreach_set('co',np.c_[p,np.ones(len(p))].astype('f4').ravel());s.use_cyclic_u=cyc
    if mat:c.materials.append(mat)
    return add(name,c,col,ROOT)
b=poly('GEO_Boundary_WangSamMo_OSM_r18934630',[V['boundary'][:-1]],'01',True);b.hide_render=True;b['source']='OpenStreetMap relation 18934630 (ODbL)'
# ---------- asset library
def princ(name,base,rough=.9,rnd=0.,nscale=0,spec=.2):
    m,n,out=material(name);c=base
    if not isinstance(base,list): c=n.n('ShaderNodeHueSaturation',{'Hue':n.m('MULTIPLY_ADD',n.n('ShaderNodeObjectInfo').outputs['Random'],rnd*.16,.5-rnd*.08),'Value':n.m('MULTIPLY_ADD',n.n('ShaderNodeObjectInfo').outputs['Random'],rnd*2,1-rnd),'Color':(*base,1)}).outputs[0]
    else:
        r=n.n('ShaderNodeValToRGB',{0:n.n('ShaderNodeObjectInfo').outputs['Random']});r.color_ramp.interpolation='CONSTANT';e=r.color_ramp.elements
        while len(e)<len(base): e.new(.5)
        for i,q in enumerate(base): e[i].position=i/len(base);e[i].color=(*q,1)
        c=r.outputs[0]
    nor=None
    if nscale:
        t=n.n('ShaderNodeTexNoise',{'Vector':n.n('ShaderNodeTexCoord').outputs['Object'],'Scale':nscale,'Detail':4.}).outputs[0];c=n.vm('SCALE',c,sc=n.mr(t,.3,.7,.45,1.5));nor=n.n('ShaderNodeBump',{'Strength':1.,'Distance':.02,'Height':t})
    out(n.n('ShaderNodeBsdfPrincipled',{'Base Color':c,'Roughness':rough,'Specular IOR Level':spec,'Normal':nor}).outputs[0]);return m
Mleaf=princ('MAT_Foliage',(.042,.082,.022),.85,.45,55);Mleaf2=princ('MAT_Foliage_Light',(.065,.105,.030),.85,.45,55);Mbark=princ('MAT_Bark',(.11,.08,.055));Mrock=princ('MAT_Sandstone',(.28,.22,.16),.95,.2,14)
Mwall=princ('MAT_Wall',[(.55,.52,.46),(.42,.36,.28),(.60,.58,.54),(.33,.25,.18)],.9,0,6);Mroof=princ('MAT_Roof',[(.34,.35,.36),(.22,.22,.22),(.27,.12,.08),(.42,.43,.44),(.12,.18,.27),(.30,.21,.15),(.48,.30,.10),(.15,.25,.20)],.42,spec=.45,nscale=10)
rng=np.random.default_rng(7);TREES=bpy.data.collections.new('ASSET_Trees');ROCKS=bpy.data.collections.new('ASSET_Rocks');COL['14'].children.link(TREES);COL['14'].children.link(ROCKS)
def asset(name,bm,mats,col=None):
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free();[me.materials.append(m) for m in mats];o=bpy.data.objects.new(name,me);(col or COL['14']).objects.link(o);o.asset_mark();return o
for t in range(4):
    bm=bmesh.new();h=rng.uniform(.085,.13);bmesh.ops.create_cone(bm,segments=8,radius1=.0035,radius2=.0018,depth=h*.75,matrix=__import__('mathutils').Matrix.Translation((0,0,h*.36)))
    for f in bm.faces:f.material_index=1
    for j in range(8):
        a=rng.uniform(0,6.28);d=rng.uniform(.0,.034) if j else 0;c=Vector((math.cos(a)*d,math.sin(a)*d,h*rng.uniform(.58,.88)));r=rng.uniform(.02,.03)
        vs=bmesh.ops.create_icosphere(bm,subdivisions=2,radius=r)['verts']
        for v in vs: v.co=c+v.co*(1+.55*noise.noise(v.co*95+c*300))*1;v.co.z=c.z+(v.co.z-c.z)*.72
    for f in bm.faces:f.smooth=True
    asset(f'TREE_Dipterocarp_{t+1:02d}',bm,[Mleaf,Mbark],TREES)
bm=bmesh.new();h=rng.uniform(.14,.19);bmesh.ops.create_cone(bm,segments=8,radius1=.004,radius2=.002,depth=h*.8,matrix=__import__('mathutils').Matrix.Translation((0,0,h*.36)))
for f in bm.faces:f.material_index=1
for j in range(6):
    a=rng.uniform(0,6.28);d=rng.uniform(.0,.034) if j else 0;c=Vector((math.cos(a)*d,math.sin(a)*d,h*rng.uniform(.58,.88)));r=rng.uniform(.032,.045)
    vs=bmesh.ops.create_icosphere(bm,subdivisions=2,radius=r)['verts']
    for v in vs: v.co=c+v.co*(1+.55*noise.noise(v.co*95+c*300))*1;v.co.z=c.z+(v.co.z-c.z)*.72
for f in bm.faces:f.smooth=True
asset('TREE_Dipterocarp_05',bm,[Mleaf2,Mbark],TREES)
for t in range(3):
    bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=4,radius=.06)
    for v in bm.verts: v.co*=1+.5*noise.fractal(v.co*22+Vector((t*9,0,0)),1,2,4);v.co.z*=.6
    asset(f'ROCK_Sandstone_{t+1:02d}',bm,[Mrock],ROCKS)
bm=bmesh.new();vs=[bm.verts.new(p) for p in [(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0),(-.5,-.5,.62),(.5,-.5,.62),(.5,.5,.62),(-.5,.5,.62),(-.5,0,.97),(.5,0,.97)]]
for f in [(0,1,5,4),(1,2,6,9,5),(2,3,7,6),(3,0,4,8,7)]: bm.faces.new([vs[i] for i in f])
rv=[bm.verts.new(p) for p in [(-.55,-.6,.57),(.55,-.6,.57),(.55,0,1),(-.55,0,1),(.55,.6,.57),(-.55,.6,.57)]]
for f in [(0,1,2,3),(3,2,4,5)]: bm.faces.new([rv[i] for i in f]).material_index=1
HOUSE=asset('HOUSE_Gable_Unit',bm,[Mwall,Mroof]);COL['14'].hide_render=True;COL['14'].hide_viewport=False
# ---------- geometry nodes
def gn(name,ins=()):
    t=bpy.data.node_groups.new(name,'GeometryNodeTree');t.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');ids={}
    for a,ty,v in ins: s=t.interface.new_socket(a,in_out='INPUT',socket_type=ty);ids[a]=s.identifier;s.default_value=v
    t.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry');n=N(t);return t,n,n.n('NodeGroupInput').outputs,n.n('NodeGroupOutput').inputs[0],ids
def mod(o,t,ids,**drv_):
    m=o.modifiers.new(t.name,'NODES');m.node_group=t
    ins=getattr(getattr(m,'properties',None),'inputs',None)  # Blender 5.x stores GN inputs under modifier.properties.inputs
    for k,v in drv_.items():
        k=k.replace('_',' ')
        if ins is not None:
            s=getattr(ins,ids[k]);p=f'modifiers["{m.name}"].properties.inputs.{ids[k]}.value'
            if isinstance(v,str): drv(o,p,'v',v=v)
            else: s.value=v
        elif isinstance(v,str): drv(o,f'modifiers["{m.name}"]["{ids[k]}"]','v',v=v)
        else: m[ids[k]]=v
    return m
FL='NodeSocketFloat'
def cam(n,space='RELATIVE'): return n.n('GeometryNodeObjectInfo',{'Object':n.n('GeometryNodeInputActiveCamera').outputs[0]},transform_space=space).outputs
def gimg(n,i,p,off=0.,sx=SX,sy=SY):
    x=n.sep(p);t=n.n('GeometryNodeImageTexture',{'Vector':n.com(n.m('MULTIPLY_ADD',x[0],1/sx,.5),n.m('MULTIPLY_ADD',x[1],1/sy,.5))},extension='EXTEND');t.inputs['Image'].default_value=i;return n.sep(t.outputs[0])[0]
EXs,EYs=W*CELL,H*CELL  # DEM pixels are vertex centred
def scatter(name,coll,spacing,N_,mode):
    t,n,gi,go,ids=gn(name,[('Exaggeration',FL,1.),('Radius',FL,17.),('Density',FL,1.),('Max Camera Height',FL,38.),('Scale',FL,1.)])
    c=cam(n);loc=c['Location'];fw=n.n('FunctionNodeRotateVector',{0:(0,0,-1.),1:c['Rotation']}).outputs[0];q=n.sep(fw);R_=gi['Radius']
    ctr=n.vm('ADD',loc,n.com(n.m('MULTIPLY',q[0],n.m('MULTIPLY',R_,.8)),n.m('MULTIPLY',q[1],n.m('MULTIPLY',R_,.8))))
    sp=n.m('DIVIDE',n.m('MULTIPLY',R_,2.),float(N_-1));sp=n.m('MAXIMUM',sp,spacing);cc=n.sep(ctr);sn=n.com(n.m('SNAP',cc[0],sp),n.m('SNAP',cc[1],sp));sz=n.m('MULTIPLY',sp,float(N_-1))
    g=n.n('GeometryNodeMeshGrid',{'Size X':sz,'Size Y':sz,'Vertices X':N_,'Vertices Y':N_}).outputs[0];g=n.n('GeometryNodeSetPosition',{'Geometry':g,'Offset':sn}).outputs[0]
    pos=n.n('GeometryNodeInputPosition').outputs[0];p=n.sep(pos);rd=lambda a:n.m('ROUND',n.m('DIVIDE',a,sp))
    cid=n.m('ADD',n.m('MULTIPLY',rd(p[0]),6151.),rd(p[1]))
    st=n.n('GeometryNodeStoreNamedAttribute',{'Geometry':g,'Name':'cid','Value':cid},data_type='INT',domain='POINT');g=st.outputs[0]
    ID=n.n('GeometryNodeInputNamedAttribute',{0:'cid'},data_type='INT').outputs[0]
    def rnd(seed,a=0.,b=1.):
        k=n.n('FunctionNodeRandomValue',data_type='FLOAT');fl=[i for i in k.inputs if i.enabled and i.type=='VALUE'];n.put(fl[0],a);n.put(fl[1],b);n.put(k.inputs['ID'],ID);n.put(k.inputs['Seed'],seed);return [o for o in k.outputs if o.enabled][0]
    j=n.com(n.m('MULTIPLY',rnd(1,-.48,.48),sp),n.m('MULTIPLY',rnd(2,-.48,.48),sp));g=n.n('GeometryNodeSetPosition',{'Geometry':g,'Offset':j}).outputs[0]
    dz=lambda dx=0.,dy=0.:n.m('DIVIDE',gimg(n,I_dem,n.vm('ADD',pos,(dx,dy,0.)),sx=EXs,sy=EYs),100.)
    g=n.n('GeometryNodeSetPosition',{'Geometry':g,'Position':n.com(p[0],p[1],dz())}).outputs[0]
    if mode=='forest': mask=n.m('GREATER_THAN',gimg(n,I_tree,pos),.5)
    else:
        gx=n.m('SUBTRACT',dz(.4),dz(-.4));gy=n.m('SUBTRACT',dz(0.,.4),dz(0.,-.4));mask=n.m('GREATER_THAN',n.m('DIVIDE',n.m('SQRT',n.m('ADD',n.m('MULTIPLY',gx,gx),n.m('MULTIPLY',gy,gy))),.8),n.m('MULTIPLY_ADD',rnd(9),.5,.42))
    dd=n.vm('DISTANCE',n.com(p[0],p[1]),n.com(cc[0],cc[1]));fade=n.m('MULTIPLY',n.mr(dd,R_,n.m('MULTIPLY',R_,.6)),gi['Density'])
    ab=n.m('SUBTRACT',n.sep(loc)[2],dz());keep=n.m('MULTIPLY',n.m('MULTIPLY',mask,n.m('LESS_THAN',rnd(3),fade)),n.m('LESS_THAN',ab,gi['Max Camera Height']))
    keep=n.m('MULTIPLY',keep,n.m('MULTIPLY',n.m('LESS_THAN',n.m('ABSOLUTE',p[0]),SX/2-.5),n.m('LESS_THAN',n.m('ABSOLUTE',p[1]),SY/2-.5)))
    pts=n.n('GeometryNodeMeshToPoints',{'Mesh':g,'Selection':n.m('GREATER_THAN',keep,.5)}).outputs[0]
    ci=n.n('GeometryNodeCollectionInfo',{'Collection':coll,'Separate Children':True,'Reset Children':True}).outputs[0]
    s=n.m('MULTIPLY',rnd(5,.7,1.3) if mode=='forest' else rnd(5,.6,2.6),gi['Scale']);ex=n.m('DIVIDE',1.,gi['Exaggeration'])
    i=n.n('GeometryNodeInstanceOnPoints',{'Points':pts,'Instance':ci,'Pick Instance':True,'Instance Index':n.m('MULTIPLY',rnd(6),float(len(coll.objects))),'Rotation':n.com(0.,0.,rnd(7,0.,6.283)),'Scale':n.com(s,s,n.m('MULTIPLY',s,ex))}).outputs[0]
    n.put(go,i);return t,ids
def holder(name,col): return add(name,bpy.data.meshes.new(name),col,ROOT)
t,ids=scatter('GN_ForestScatter',TREES,.085,400,'forest');o=holder('FOREST_Scatter_WorldCover','04');mod(o,t,ids,Exaggeration='vertical_exaggeration',Radius='tree_radius',Density='tree_density');o['note']='Tree area = ESA WorldCover 2021. Individual tree positions are procedural.'
t,ids=scatter('GN_RockOutcrops',ROCKS,.12,180,'rock');o=holder('MTN_RockOutcrops_Escarpment','03');mod(o,t,ids,Exaggeration='vertical_exaggeration',Radius=14.);o['note']='Placed where DEM slope is steep. Individual rocks are procedural.'
# buildings
B=V['bld'];me=bpy.data.meshes.new('URBAN_Buildings_Overture');me.vertices.add(len(B));me.vertices.foreach_set('co',B[:,:3].ravel())
for i,a in enumerate(('len','wid','rot','hgt')): q=me.attributes.new(a,'FLOAT','POINT');q.data.foreach_set('value',B[:,3+i].copy())
o=add(me.name,me,'07',ROOT);o['source']='Overture Maps 2026-12-16 footprints. Heights are ASSUMED (3.4-8.4 m).'
t,n,gi,go,ids=gn('GN_Buildings',[('Exaggeration',FL,1.),('Radius',FL,70.),('Max Camera Height',FL,60.)]);loc=cam(n)['Location'];pos=n.n('GeometryNodeInputPosition').outputs[0]
at=lambda a:n.n('GeometryNodeInputNamedAttribute',{0:a},data_type='FLOAT').outputs[0]
sel=n.m('MULTIPLY',n.m('LESS_THAN',n.vm('DISTANCE',pos,loc),gi['Radius']),n.m('LESS_THAN',n.m('SUBTRACT',n.sep(loc)[2],n.sep(pos)[2]),gi['Max Camera Height']))
pts=n.n('GeometryNodeMeshToPoints',{'Mesh':gi[0],'Selection':n.m('GREATER_THAN',sel,.5)}).outputs[0];hi=n.n('GeometryNodeObjectInfo',{'Object':HOUSE,'As Instance':True}).outputs['Geometry']
n.put(go,n.n('GeometryNodeInstanceOnPoints',{'Points':pts,'Instance':hi,'Rotation':n.com(0.,0.,at('rot')),'Scale':n.com(at('len'),at('wid'),n.m('DIVIDE',at('hgt'),gi['Exaggeration']))}).outputs[0]);mod(o,t,ids,Exaggeration='vertical_exaggeration',Radius='building_radius')
# roads / rivers
Masph=princ('MAT_Asphalt',(.085,.085,.08),.82,0,12);Mlat=princ('MAT_LateriteTrack',(.32,.17,.09),.95,0,30)
Mwater,n,out=material('MAT_Water');oc=n.n('ShaderNodeTexCoord').outputs['Object'];wv=n.n('ShaderNodeTexNoise',{'Vector':oc,'Scale':22.,'Detail':5.,'Roughness':.6}).outputs[0]
wo=n.sep(oc);wd=n.m('MULTIPLY',n.m('SUBTRACT',n.sep(T(n,I_sdf,n.com(n.m('MULTIPLY_ADD',wo[0],1/SX,.5),n.m('MULTIPLY_ADD',wo[1],1/SY,.5))))[0],128/255),255*8.);bw=n.val('boundary_width_m')
wl=n.m('MULTIPLY',n.mr(n.m('ABSOLUTE',wd),bw,n.m('MULTIPLY',bw,.45)),n.val('boundary_opacity'))
wb_=(n.n('ShaderNodeBsdfPrincipled',{'Base Color':n.mix(n.n('ShaderNodeTexNoise',{'Vector':oc,'Scale':.12}).outputs[0],(.008,.024,.030,1),(.022,.055,.050,1)),'Roughness':.06,'IOR':1.333,'Specular IOR Level':.5,'Normal':n.n('ShaderNodeBump',{'Strength':.25,'Distance':.03,'Height':wv})}).outputs[0])
out(n.n('ShaderNodeMixShader',{0:wl,1:wb_,2:n.n('ShaderNodeEmission',{0:(1.,.62,.12,1),1:2.2})}).outputs[0])
tR,n,gi,go,rid=gn('GN_Ribbon',[('Half Width m',FL,3.),('Boost',FL,1.),('Material','NodeSocketMaterial',None)] if 0 else [('Half Width m',FL,3.),('Boost',FL,1.)])
hw=n.m('MULTIPLY',n.m('DIVIDE',gi['Half Width m'],100.),gi['Boost']);cv=n.n('GeometryNodeMeshToCurve',{0:gi[0]}).outputs[0];sn=n.n('GeometryNodeSetCurveNormal',{'Curve':cv});
try: sn.mode='Z_UP'
except Exception: sn.inputs['Mode'].default_value='Z Up'
pr=n.n('GeometryNodeCurvePrimitiveLine',{'Start':n.com(n.m('MULTIPLY',hw,-1.)),'End':n.com(hw)}).outputs[0];n.put(go,n.n('GeometryNodeSetMaterial',{'Geometry':n.n('GeometryNodeCurveToMesh',{'Curve':sn.outputs[0],'Profile Curve':pr}).outputs[0]}).outputs[0])
def setmat_group(mat):
    t=tR.copy();t.name='GN_Ribbon_'+mat.name[4:]
    [q for q in t.nodes if q.bl_idname=='GeometryNodeSetMaterial'][0].inputs['Material'].default_value=mat;return t
gr={m.name:setmat_group(m) for m in(Masph,Mlat,Mwater)}
for k,hwm,m,c in [('primary',6,Masph,'06'),('secondary',5,Masph,'06'),('tertiary',4,Masph,'06'),('local',3,Masph,'06'),('track',2,Mlat,'06'),('river',14,Mwater,'05'),('stream',5,Mwater,'05')]:
    p=V['line_'+k];L=V['len_'+k];nm=('ROAD_' if c=='06' else 'WATER_')+k.capitalize()+'_OSM';me=bpy.data.meshes.new(nm);e=np.stack([np.arange(len(p)-1),np.arange(1,len(p))],-1);e=np.delete(e,np.cumsum(L)[:-1]-1,0)
    me.vertices.add(len(p));me.vertices.foreach_set('co',p.ravel());me.edges.add(len(e));me.edges.foreach_set('vertices',e.ravel().astype('i4'));me.materials.append(m);o=add(nm,me,c,ROOT);o['source']='OpenStreetMap (ODbL)'
    mod(o,gr[m.name],rid,**{'Half_Width_m':float(hwm),'Boost':'road_width_boost' if c=='06' else 1.})
bpy.data.node_groups.remove(tR)
vs=[];fs=[]
for w in json.load(open(R+'/data/vector/water_local.json')):
    L=[[Vector((x,y,0)) for x,y in r] for r in w['rings'] if len(r)>2];b=len(vs);vs+=[(v.x,v.y,w['z']) for r in L for v in r];fs+=[tuple(b+i for i in t) for t in tessellate_polygon(L)]
me=bpy.data.meshes.new('WATER_Observed_S2_20261208');me.from_pydata(vs,[],fs);me.validate();bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);[f.normal_flip() for f in bm.faces if f.normal.z<0];bm.to_mesh(me);bm.free();me.materials.append(Mwater);add(me.name,me,'05',ROOT)
# ---------- POI
t,n,gi,go,ids=gn('GN_ScreenBillboard',[('Screen Size',FL,.03)]);c=cam(n,'ORIGINAL');me_=n.n('GeometryNodeObjectInfo',{'Object':n.n('GeometryNodeSelfObject').outputs[0]},transform_space='ORIGINAL').outputs['Location']
sc=n.m('MULTIPLY',n.vm('DISTANCE',c['Location'],me_),gi['Screen Size']);n.put(go,n.n('GeometryNodeTransform',{'Geometry':gi[0],'Rotation':c['Rotation'],'Scale':n.com(sc,sc,sc)}).outputs[0])
for p in POI:
    e=empty(p['id'],'08','SINGLE_ARROW',3,ROOT);e.location=p['local'];e['name_th']=p['name'];e['lon'],e['lat'],e['elev_dem_m'],e['osm']=p['lon'],p['lat'],p['elev_dem_m'],p['osm'];e['approx_position']=p['approx']
    a=p['aspect'];me=bpy.data.meshes.new('LABEL_'+p['id']);me.from_pydata([(-a/2,.25,0),(a/2,.25,0),(a/2,1.25,0),(-a/2,1.25,0),(-.03,-.0,0),(.03,-.0,0),(.03,.35,0),(-.03,.35,0)],[],[(0,1,2,3),(4,5,6,7)]);u=me.uv_layers.new()
    for i,q in enumerate([(0,0),(1,0),(1,1),(0,1)]+[(.0,.0)]*4): u.data[i].uv=q
    m,n,out=material('MAT_LABEL_'+p['id'],False);tx=n.n('ShaderNodeTexImage',image=img(p['label']));out(n.n('ShaderNodeMixShader',{0:n.m('MULTIPLY',tx.outputs[1],n.val('label_opacity')),1:n.n('ShaderNodeBsdfTransparent'),2:n.n('ShaderNodeEmission',{0:tx.outputs[0],1:1.6})}).outputs[0])
    m2,n,out=material('MAT_LABEL_Pin',False) if 'MAT_LABEL_Pin' not in bpy.data.materials else (bpy.data.materials['MAT_LABEL_Pin'],None,None)
    if n: out(n.n('ShaderNodeMixShader',{0:n.val('label_opacity'),1:n.n('ShaderNodeBsdfTransparent'),2:n.n('ShaderNodeEmission',{0:(1,.62,.12,1),1:2.})}).outputs[0])
    me.materials.append(m);me.materials.append(m2);me.polygons[1].material_index=1
    o=add('LABEL_'+p['id'],me,'08');o.location=p['local'];drv(o,'location',f'{p["local"][2]:.4f}*e+0.35',2,e='vertical_exaggeration');mod(o,t,ids);o.hide_render=o.hide_viewport=not(p['inside_district'] and p['kind'] in('town','tambon'));o.visible_shadow=o.visible_diffuse=o.visible_glossy=False
# ---------- clouds
import openvdb
CL=empty('CTRL_CLOUD_DRIFT','09','CUBE',10);Mc=bpy.data.materials.new('MAT_Cloud');Mc.use_nodes=True;Mc.node_tree.nodes.clear();n=N(Mc.node_tree)
n.n('ShaderNodeOutputMaterial',{'Volume':n.n('ShaderNodeVolumePrincipled',{'Color':(1,1,1,1),'Density':n.m('MULTIPLY_ADD',n.n('ShaderNodeLightPath').outputs['Is Shadow Ray'],-.84,1.05),'Anisotropy':.3,'Emission Strength':n.m('MULTIPLY',n.n('ShaderNodeVolumeInfo').outputs['Density'],.045),'Emission Color':(.62,.76,1,1)})});Mc.cycles.volume_step_rate=2
vols=[]
for i in(1,2,3):
    d=np.load(f'{R}/data/vdb/cloud_{i}.npy').astype('f4');g=openvdb.FloatGrid();g.copyFromArray(d,tolerance=.003);g.name='density';g.gridClass=openvdb.GridClass.FOG_VOLUME;xf=openvdb.createLinearTransform(.2);xf.postTranslate((-12.8,-11.2,0));g.transform=xf;openvdb.write(f'{R}/data/vdb/cloud_{i}.vdb',[g])
    v=bpy.data.volumes.new(f'VOL_Cumulus_{i}');v.filepath=f'//data/vdb/cloud_{i}.vdb';v.materials.append(Mc);vols.append(v)
rng=np.random.default_rng(21)
for i,(x,y) in enumerate([(-150,120),(-60,190),(70,150),(165,205),(190,60),(-190,-20),(-110,-90),(60,-150),(150,-90),(-30,-220),(110,-230),(-180,230),(20,60),(-200,-170)]):
    o=add(f'CLOUD_{i+1:02d}',vols[i%3],'09',CL);o.location=(x+rng.uniform(-12,12),y+rng.uniform(-12,12),rng.uniform(19,24));s=rng.uniform(1.2,2.4);o.scale=(s,s,s*.85);o.rotation_euler[2]=rng.uniform(0,6.28)
CL['note']='Artistic clouds, not observed weather'
# ---------- light
L=bpy.data.lights.new('LIGHT_Sun','SUN');L.angle=math.radians(.4);L.color=(1,.87,.70);drv(L,'energy','v',v='sun_strength');o=add('LIGHT_Sun',L,'10');o.location=(0,0,120);drv(o,'rotation_euler','radians(90-v)',0,v='sun_elevation_deg');drv(o,'rotation_euler','radians(180-v)',2,v='sun_azimuth_deg')
# ---------- cameras
PT={p['id']:Vector(p['local']) for p in POI};TOWN=PT['POI_town_493891723'];PK=PT['POI_peak_13324041159'];PD=PT['POI_peak_13324041158'];VP=PT['POI_viewpoint_11532845369']
F=240
def smooth(k,n,win,a=0,b=1,rev=False):
    L=V['len_'+k];i=int(np.argmax(L));s=L[:i].sum();p=V['line_'+k][s:s+L[i]][:,:2]
    if rev:p=p[::-1]
    p=p[int(len(p)*a):int(len(p)*b)];w=np.ones(win)/win;q=np.stack([np.convolve(np.pad(p[:,j],(win//2,win//2),'edge'),w,'valid') for j in(0,1)],-1);return q[np.linspace(0,len(q)-1,n).astype(int)]
def lift(q,h,win=.8):
    o=[]
    for x,y in q: a=np.linspace(-win,win,7);X,Y=np.meshgrid(x+a,y+a);o.append((x,y,float(zat(X,Y).max())+h))
    return o
def g(v,dx,dy,h): x,y=v[0]+dx,v[1]+dy;return (x,y,float(zat(x,y))+h)
riv=smooth('river',33,161);road=smooth('primary',33,41,.30,.52)
def path(q,h):
    p=np.array(lift(q,h));w=np.pad(p[:,2],3,'edge');p[:,2]=np.maximum(np.convolve(w,np.ones(7)/7,'valid'),p[:,2]-h*.45);return [tuple(map(float,a)) for a in p]
ang=[math.radians(200+i*20) for i in range(8)];mid=(PK+PD)/2
SHOTS=[
 ('CAMERA_01_AerialOverview',32,[(-30,-520,250),(10,-440,215),(40,-370,180)],[(0,-40,0),(0,-10,0),(10,20,0)]),
 ('CAMERA_02_HighAltitudeFlyover',28,[(-120,-190,75),(-50,-90,66),(30,10,58),(80,70,52)],[(0,-20,0),(70,50,2),(140,120,4),(190,170,4)]),
 ('CAMERA_03_MountainDescent',30,[g(PK,42,-52,26),g(PK,10,-46,17),g(PK,-22,-30,11),g(PK,-40,-4,9)],[g(PK,0,0,0),g(PK,-4,6,0),g(PD,-2,6,0),g(PD,-8,24,0)]),
 ('CAMERA_04_RiverTracking',26,path(riv[:25],3.6),path(riv[8:],0)),
 ('CAMERA_05_RoadFollowing',26,path(road[:25],2.8),path(road[8:],0)),
 ('CAMERA_06_LocationReveal',35,[g(TOWN,-34,-46,3.2),g(TOWN,-30,-38,6),g(TOWN,-25,-30,11),g(TOWN,-20,-24,16)],[g(TOWN,-14,-18,.5),g(TOWN,-6,-8,.3),g(TOWN,-1,-1,0),g(TOWN,0,0,0)]),
 ('CAMERA_07_CinematicOrbit',35,[(mid.x+math.cos(a)*48,mid.y+math.sin(a)*48,12.5) for a in ang],[tuple(mid),tuple(mid+Vector((.5,.5,0)))]),
 ('CAMERA_08_GroundToAerial',28,[g(PD,-30,-2,.6),g(PD,-31.5,-4,1.5),g(PD,-36,-9,8),g(PD,-52,-26,30)],[g(PD,-22,4,1.2),g(PD,-18,7,2.),g(PD,-8,8,1),g(PD,-4,4,0)])]
def bez(name,pts):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=24;c.use_path=True;s=c.splines.new('BEZIER');s.bezier_points.add(len(pts)-1)
    for b,p in zip(s.bezier_points,pts): b.co=p;b.handle_left_type=b.handle_right_type='AUTO'
    o=add(name,c,'11',ROOT);o.hide_render=True;return o
def follow(o,path,f0,f1):
    k=o.constraints.new('FOLLOW_PATH');k.name='PATH';k.target=path;k.use_fixed_location=True;k.use_curve_follow=False
    for f,v in((f0,0.),(f1,1.)): k.offset_factor=v;k.keyframe_insert('offset_factor',frame=f)
    for fc in fcurves(o):
        for kp in fc.keyframe_points: kp.interpolation='BEZIER';kp.handle_left_type=kp.handle_right_type='FREE'
        a,b=fc.keyframe_points;d=(b.co.x-a.co.x);a.handle_right=(a.co.x+d*.33,.12);a.handle_left=(a.co.x-d*.33,0);b.handle_left=(b.co.x-d*.33,.88);b.handle_right=(b.co.x+d*.33,1)
for i,(nm,lens,cp,tp) in enumerate(SHOTS):
    f0=i*F+1;f1=(i+1)*F;sh=nm[7:];a=bez('PATH_CAM_'+sh,cp);b=bez('PATH_TGT_'+sh,tp);t=empty('TARGET_'+sh,'11','SPHERE',1.5);follow(t,b,f0,f1)
    cd=bpy.data.cameras.new(nm);cd.lens=lens;cd.clip_start=.02;cd.clip_end=4000;cd.dof.use_dof=False;cd.dof.focus_object=t;cd.dof.aperture_fstop=.04;c=add(nm,cd,'11');follow(c,a,f0,f1)
    k=c.constraints.new('TRACK_TO');k.name='AIM';k.target=t;k.track_axis='TRACK_NEGATIVE_Z';k.up_axis='UP_Y';c['shot_start'],c['shot_end']=f0,f1
    m=S.timeline_markers.new(nm[:9],frame=f0);m.camera=c
S.camera=bpy.data.objects[SHOTS[0][0]];S.frame_start,S.frame_end=1,F*8
# ---------- keep clouds out of the flight paths (a camera inside a cloud renders white)
def cloud_clear():
    cams=[o for o in bpy.data.objects if o.type=='CAMERA' and 'shot_start' in o];cl=[o for o in bpy.data.objects if o.name.startswith('CLOUD_')];smp=[]
    for c in cams:
        for f in range(c['shot_start'],c['shot_end']+1,4):
            S.frame_set(f);smp.append((f,c.matrix_world.translation.copy()))
    rng2=np.random.default_rng(99);moved=[]
    for o in cl:
        R_=math.hypot(12.8,11.2)*o.scale[0]*1.2+6;top=o.location.z+1.05*o.scale[0]*1.2+3
        def clash(bx,by):
            for f,p in smp:
                t=(f-1)/float(F*8-1);x=bx+26*t;y=by+9*t
                if p.z>o.location.z-3 and p.z<top and math.hypot(p.x-x,p.y-y)<R_:return True
            return False
        old=(o.location.x,o.location.y)
        if clash(*old):
            for _ in range(4000):
                bx,by=rng2.uniform(-215,215),rng2.uniform(-215,215)
                if not clash(bx,by):break
            else: raise RuntimeError('no free sky for '+o.name)
            o.location.x,o.location.y=bx,by;moved.append((o.name,round(old[0]),round(old[1]),round(bx),round(by)))
    print('CLOUD_MOVED',moved)
cloud_clear()
# ---------- shot level animation of overlays
A=empty('CTRL_ANIMATION_NOTES','12','CUBE',5);A['info']='Overlay keys live on CTRL_MASTER. Camera keys: constraint PATH.offset_factor. Clouds: CTRL_CLOUD_DRIFT.'
def key(p,L):
    for f,v in L: CTRL[p]=v;CTRL.keyframe_insert(f'["{p}"]',frame=f)
key('boundary_opacity',[(30,0.),(90,1.),(210,1.),(240,0.)]);key('outside_dim',[(30,0.),(90,.55),(210,.55),(240,0.)])
q=5*F;key('haze_amount',[(1,.4),(239,.4),(241,1.)])
key('label_opacity',[(q+120,0.),(q+165,1.),(q+239,1.),(q+240,0.)])
CL.location=(0,0,0);CL.keyframe_insert('location',frame=1);CL.location=(26,9,0);CL.keyframe_insert('location',frame=F*8)
for fc in fcurves(CL):
    for k in fc.keyframe_points:k.interpolation='LINEAR'
# ---------- render base + tools
O=empty('OUT_RENDER_SETTINGS','13','CUBE',5);O['info']='Presets: see Text Editor > basemaps_tools.py or the N-panel tab BASE MAPS'
S.unit_settings.system='METRIC';S.unit_settings.scale_length=100
import basemaps_tools as bt
tx=bpy.data.texts.load(R+'/scripts/basemaps_tools.py');tx.filepath='//scripts/basemaps_tools.py';tx.use_module=True
bt.apply_format(S,'LANDSCAPE');bt.apply_quality(S,'FINAL');bt.apply_look(S)
for a in bpy.data.actions:a.use_fake_user=True
for m in bpy.data.materials:m.cycles.emission_sampling='NONE'  # overlays glow, they must not become mesh lights
bpy.ops.file.pack_all();bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=R+'/BASE_MAPS_BLENDER.blend',compress=True);print('SAVED',len(bpy.data.objects),'objects')
