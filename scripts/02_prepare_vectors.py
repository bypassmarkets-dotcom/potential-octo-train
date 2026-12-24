"""STEP A2 - vectors, masks, building points, POI, labels, cloud density grids.
Local coords: Blender units, 1 BU = 100 m, origin = config/geo.json origin_utm, +Y = grid north, Z = metres AMSL/100."""
import json,os,csv,sys,warnings,numpy as np
warnings.filterwarnings('ignore',category=DeprecationWarning)
from PIL import Image,ImageDraw,ImageFont
from pyproj import Transformer
from shapely.geometry import LineString,Polygon,Point,shape,mapping
from shapely.ops import polygonize,unary_union,linemerge,transform as stf
from shapely import wkt
from scipy.ndimage import map_coordinates,distance_transform_edt,gaussian_filter,zoom,uniform_filter1d
from rasterio.features import rasterize,shapes
from rasterio.transform import from_origin
csv.field_size_limit(10**9)
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G=json.load(open(f'{R}/config/geo.json'));x0,y0,x1,y1=G['core_bounds'];cx,cy=G['origin_utm'];C=40.
T=Transformer.from_crs(4326,32648,always_xy=True);INV=Transformer.from_crs(32648,4326,always_xy=True)
z=np.load(f'{R}/data/raster/dem_core_40m.npy')
def dem(x,y): return map_coordinates(z,[(y1-np.asarray(y))/C,(np.asarray(x)-x0)/C],order=1,mode='nearest')
def dem1(x,y): return float(dem(np.array([x]),np.array([y]))[0])
els=json.load(open(f'{R}/data/raw/osm_wang_sam_mo_20261224.json'))['elements']
def line(e): return LineString([T.transform(g['lon'],g['lat']) for g in e['geometry']])
from shapely.geometry import box
BOX=box(x0+60,y0+60,x1-60,y1-60)
rel=[e for e in els if e['type']=='relation' and e['id']==18934630][0]
D=max(polygonize(unary_union([line(m) for m in rel['members'] if m['type']=='way'])),key=lambda p:p.area)
KEEP={}
def parts(g): return [q for q in getattr(g,'geoms',[g]) if q.geom_type=='LineString' and q.length>15]
CL={'primary':'primary','trunk':'primary','secondary':'secondary','tertiary':'tertiary','unclassified':'local','residential':'local','service':'local','living_street':'local','road':'local','track':'track'}
roads={k:[] for k in('primary','secondary','tertiary','local','track')};feat=[]
ll=lambda g:mapping(stf(lambda a,b:INV.transform(a,b),g))
rivers={'river':[],'stream':[]}
for e in els:
    t=e.get('tags',{})
    if e['type']!='way' or len(e.get('geometry',[]))<2: continue
    if 'highway' in t:
        k=CL[t['highway'].replace('_link','')]; roads[k]+=parts(line(e).intersection(BOX))
        feat.append({'type':'Feature','properties':{'osm_id':e['id'],'highway':t['highway'],'ref':t.get('ref'),'name':t.get('name')},'geometry':ll(line(e))})
    elif t.get('waterway') in rivers:
        rivers[t['waterway']]+=parts(line(e).intersection(BOX))
        feat.append({'type':'Feature','properties':{'osm_id':e['id'],'waterway':t['waterway'],'name':t.get('name')},'geometry':ll(line(e))})
def gj(n,f): json.dump({'type':'FeatureCollection','features':f},open(f'{R}/data/vector/{n}.geojson','w'),ensure_ascii=False)
gj('roads_OSM',[f for f in feat if 'highway' in f['properties']]);gj('waterways_OSM',[f for f in feat if 'waterway' in f['properties']])
gj('district_boundary_OSM_r18934630',[{'type':'Feature','properties':rel['tags']|{'osm_relation':18934630},'geometry':ll(D)}])
HW={'primary':6,'secondary':5,'tertiary':4,'local':3,'track':2,'river':14,'stream':5}
def drape(l,hw,off,step=20,low=False):
    n=max(2,int(np.ceil(l.length/step))+1);s=np.linspace(0,l.length,n)
    p=np.array([l.interpolate(a).coords[0][:2] for a in s]);d=np.gradient(p,axis=0);d/=np.maximum(np.linalg.norm(d,axis=1,keepdims=True),1e-6)
    nrm=np.c_[-d[:,1],d[:,0]]*hw;q=np.max([dem(p[:,0]+k*nrm[:,0],p[:,1]+k*nrm[:,1]) for k in(-1,0,1)],0)
    if n>7: q=np.maximum(q,uniform_filter1d(q,5,mode='nearest'))
    return np.c_[(p[:,0]-cx)/100,(p[:,1]-cy)/100,(q+off)/100].astype('f4')
out={}
for grp,off in((roads,1.6),(rivers,1.2)):
    for k,L in grp.items():
        m=linemerge(L) if len(L)>1 else L[0]; L=parts(m); P=[drape(l,HW[k],off+(.4 if k in('primary','secondary') else 0)) for l in L]
        out['line_'+k]=np.concatenate(P);out['len_'+k]=np.array([len(p) for p in P]);print(k,len(P),out['line_'+k].shape,round(sum(l.length for l in L)/1000),'km')
b=D.exterior;out['boundary']=drape(b,1,3,40)
# --- SDF texture 20 m: R=signed distance to boundary (128=edge, 8 m/step), G=distance to primary+secondary road (4 m/step), B=water
W2,H2=int((x1-x0)/20),int((y1-y0)/20);tr=from_origin(x0,y1,20,20)
ins=rasterize([(D,1)],(H2,W2),transform=tr);o=distance_transform_edt(ins==0)*20;i=distance_transform_edt(ins)*20
rd=rasterize([(l,1) for k in('primary','secondary') for l in roads[k]],(H2,W2),transform=tr,all_touched=True)
wat=np.asarray(Image.open(f'{R}/textures/MASK_water_S2_NDWI_10m.png'))
sdf=np.stack([np.clip(128+(i-o)/8,0,255),np.clip(distance_transform_edt(rd==0)*20/4,0,255),np.asarray(Image.fromarray(wat).resize((W2,H2),1))],-1)
Image.fromarray(sdf.astype('u1')).save(f'{R}/textures/SDF_boundary_road_water_20m.png')
# --- buildings -> oriented rectangles (footprints real, heights ASSUMED)
tr10=from_origin(x0,y1,10,10);W,H=W2*2,H2*2;B=[];src={}
for r in csv.DictReader(open(f'{R}/data/raw/overture_buildings_2026-12-16.csv')):
    g=stf(lambda a,b:T.transform(a,b),wkt.loads(r['wkt']))
    if g.area<14 or not BOX.contains(g.centroid): continue
    q=g.minimum_rotated_rectangle
    if q.geom_type!='Polygon': continue
    c=np.array(q.exterior.coords)[:4];e1,e2=c[1]-c[0],c[2]-c[1];l1,l2=np.linalg.norm(e1),np.linalg.norm(e2)
    if l2>l1: e1,l1,l2=e2,l2,l1
    B.append((q.centroid.x,q.centroid.y,l1,l2*min(1,g.area/(l1*l2)+.1),np.arctan2(e1[1],e1[0]),3.4+min(5,g.area/220)));src[r['src']]=src.get(r['src'],0)+1
B=np.array(B);print('buildings',len(B),src)
out['bld']=np.c_[(B[:,0]-cx)/100,(B[:,1]-cy)/100,(dem(B[:,0],B[:,1])-.3)/100,B[:,2]/100,B[:,3]/100,B[:,4],B[:,5]/100].astype('f4')
# --- tree mask 10 m : WorldCover tree class minus roads, buildings, water
wc=np.asarray(Image.open(f'{R}/data/raster/worldcover_2021_10m.png'));m=(wc==10)
m&=rasterize([(l,1) for k in roads for l in roads[k]],(H,W),transform=tr10,all_touched=True)==0
m[np.clip(((y1-B[:,1])/10).astype(int),0,H-1),np.clip(((B[:,0]-x0)/10).astype(int),0,W-1)]=False
m&=wat<100;Image.fromarray((m*255).astype('u1')).save(f'{R}/textures/MASK_trees_10m.png')
f=gaussian_filter((wc==10).astype('f4'),1.5);yy=np.clip(np.arange(z.shape[0])*4,0,H-1);xx=np.clip(np.arange(z.shape[1])*4,0,W-1);out['forest_v']=f[np.ix_(yy,xx)].astype('f4')
# --- observed water polygons (Sentinel-2 NDWI) 
wf=[];polys=[]
for s,v in shapes((wat>128).astype('u1'),mask=wat>128,transform=tr10):
    g=shape(s)
    if g.area<8000: continue
    g=g.buffer(7).buffer(-7).simplify(6)
    for q in getattr(g,'geoms',[g]):
        hh=[Polygon(r).area for r in q.interiors];q=Polygon(q.exterior,[r for r,a in zip(q.interiors,hh) if a>3000]).intersection(BOX)
        if q.geom_type!='Polygon' or q.area<5000: continue
        a=rasterize([(q,1)],z.shape,transform=from_origin(x0-20,y1+20,40,40),all_touched=True)>0;lv=float(np.median(z[a]));polys.append((q,lv));wf.append({'type':'Feature','properties':{'area_m2':round(q.area),'dem_level_m':round(lv,1),'source':'Sentinel-2 2026-12-08 NDWI>0.125'},'geometry':ll(q)})
gj('water_observed_S2_20261208',wf)
json.dump([{'z':(lv+.8)/100,'rings':[[[round((x-cx)/100,4),round((y-cy)/100,4)] for x,y in list(r.coords)[:-1]] for r in [q.exterior,*q.interiors]]} for q,lv in polys],open(f'{R}/data/vector/water_local.json','w'));print('water polys',len(polys),sum(q.area for q,_ in polys)/1e6,'km2')
# --- POI (only OSM named features)
poi=[]
SEL=lambda t:('town' if t.get('place')=='town' else 'tambon' if t.get('place')=='municipality' else 'peak' if t.get('natural')=='peak' else 'hospital' if t.get('amenity')=='hospital' else 'heritage' if 'historic' in t else 'viewpoint' if t.get('tourism')=='viewpoint' else 'museum' if t.get('tourism')=='museum' else 'park' if t.get('boundary') in('protected_area','national_park') else None)
for e in els:
    t=e.get('tags',{});k=SEL(t);nm=t.get('name') or t.get('name:en')
    if not k or not nm or e['id'] in(671958698,12695299): continue   # duplicate hospital node / Lam Pao reserve outside
    if e['type']=='node': lo,la=e['lon'],e['lat']
    else:
        b=e['bounds'];lo,la=(b['minlon']+b['maxlon'])/2,(b['minlat']+b['maxlat'])/2
    x,y=T.transform(lo,la)
    if not D.buffer(3500).contains(Point(x,y)): continue
    poi.append({'id':f'POI_{k}_{e["id"]}','osm':f'{e["type"]}/{e["id"]}','kind':k,'name':nm,'name_en':t.get('name:en'),'lon':lo,'lat':la,'approx':e['type']!='node','inside_district':bool(D.contains(Point(x,y))),'elev_dem_m':round(dem1(x,y),1),'ele_osm':t.get('ele'),'local':[(x-cx)/100,(y-cy)/100,dem1(x,y)/100]})
ft=ImageFont.truetype(f'{R}/textures/fonts/IBMPlexSansThai-SemiBold.ttf',92,layout_engine=ImageFont.Layout.RAQM)
for p in poi:
    s=p['name'];bb=ft.getbbox(s);w=bb[2]-bb[0]+60;im=Image.new('RGBA',(w,190),(255,255,255,0));d=ImageDraw.Draw(im)
    sh=Image.new('L',im.size,0);ImageDraw.Draw(sh).text((30-bb[0],30),s,font=ft,fill=255);sh=sh.filter(__import__('PIL.ImageFilter',fromlist=['x']).GaussianBlur(7)).point(lambda v:min(190,int(v*1.6)))
    im=Image.merge('RGBA',(*[Image.new('L',im.size,8)]*3,sh));d=ImageDraw.Draw(im);d.text((30-bb[0],30),s,font=ft,fill=(255,255,255,255));p['label']=f'textures/labels/{p["id"]}.png';p['aspect']=w/190;im.save(f'{R}/{p["label"]}')
json.dump(poi,open(f'{R}/config/poi.json','w'),ensure_ascii=False,indent=1);print('poi',[(p['kind'],p['name'],p['inside_district']) for p in poi])
np.savez_compressed(f'{R}/data/vector/vectors_local.npz',**out)
# --- cumulus density grids (artistic, NOT observed clouds)
for s in range(3):
    rng=np.random.default_rng(s+4);N=(128,112,60);X,Y,Z=np.meshgrid(*[np.arange(n,dtype='f4') for n in N],indexing='ij');d=np.full(N,-9.,'f4')
    for _ in range(26):
        px,py=rng.normal(64,19),rng.normal(56,14);r=rng.uniform(8,19)*max(.45,1-np.hypot(px-64,py-56)/60);pz=8+rng.uniform(0,1)*max(0,28-np.hypot(px-64,py-56)*.6);d=np.maximum(d,1-np.sqrt((X-px)**2+(Y-py)**2+((Z-pz)*1.15)**2)/r)
    n=sum(zoom(rng.normal(size=[k//f+2 for k in N]).astype('f4'),f,order=1)[:N[0],:N[1],:N[2]]*a for f,a in((16,.16),(8,.15),(4,.12),(2,.07)))
    d=np.clip((d+n*1.25)*3.2,0,1)*np.clip((Z-5)/3,0,1);e=6;d[:e]=d[-e:]=0;d[:,:e]=d[:,-e:]=0;d[...,-3:]=0
    np.save(f'{R}/data/vdb/cloud_{s+1}.npy',gaussian_filter(d,.6).astype('f2'));print('cloud',s,(d>.05).mean())

# 20 m copies used inside Blender (saves about 500 MB RAM)
for k in('trees','forest_WorldCover'):
    i=Image.open(f'{R}/textures/MASK_{k}_10m.png');i.resize((i.width//2,i.height//2),Image.BOX).save(f'{R}/textures/MASK_{k}_20m.png')
