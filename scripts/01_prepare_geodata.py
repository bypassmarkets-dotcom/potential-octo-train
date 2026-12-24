"""STEP A - Geographic data. Everything is read from public sources; nothing is invented.
Out: data/raster/*.npy|tif, textures/*.jpg|png, config/geo.json   CRS: EPSG:32648 (UTM 48N)"""
import json, os, sys, urllib.request
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
from pyproj import Transformer
from PIL import Image
os.environ.update(AWS_NO_SIGN_REQUEST='YES', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_CACHEMAX='128')
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRS='EPSG:32648'; T=Transformer.from_crs(4326,CRS,always_xy=True)
osm=json.load(open(f'{R}/data/raw/osm_wang_sam_mo_20261224.json'))
rel=[e for e in osm['elements'] if e['type']=='relation' and e['id']==18934630][0]
pts=np.array([T.transform(g['lon'],g['lat']) for m in rel['members'] if m['type']=='way' for g in m['geometry']])
CELL=40.; PAD=4000
x0,y0=np.floor((pts.min(0)-PAD)/CELL)*CELL; x1,y1=np.ceil((pts.max(0)+PAD)/CELL)*CELL
if int((x1-x0)/CELL)%4: x1+=CELL*(4-int((x1-x0)/CELL)%4)
if int((y1-y0)/CELL)%4: y1+=CELL*(4-int((y1-y0)/CELL)%4)
cx,cy=(x0+x1)/2,(y0+y1)/2
WIDE=110000.
COP='https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N{0}_00_E{1}_00_DEM/Copernicus_DSM_COG_10_N{0}_00_E{1}_00_DEM.tif'
def dem(bounds,res,tiles,ov=False,half=True):
    """values at grid VERTICES (pixel centres on vertex positions)"""
    bx0,by0,bx1,by1=bounds; w=int(round((bx1-bx0)/res))+1; h=int(round((by1-by0)/res))+1
    tr=from_origin(bx0-res/2,by1+res/2,res,res); out=np.full((h,w),np.nan,'f4')
    for la,lo in tiles:
        kw={'overview_level':2} if ov else {}
        with rasterio.open('/vsicurl/'+COP.format(la,lo) ,**kw) as s:
            a=np.full((h,w),np.nan,'f4')
            reproject(rasterio.band(s,1),a,dst_transform=tr,dst_crs=CRS,dst_nodata=np.nan,resampling=Resampling.bilinear if res<=45 else Resampling.average)
            out=np.where(np.isnan(out),a,out)
    if np.isnan(out).any():
        from scipy.ndimage import distance_transform_edt as D
        i=D(np.isnan(out),return_distances=False,return_indices=True); print('filled NaN',np.isnan(out).sum()); out=out[tuple(i)]
    return out,tr
core=(x0,y0,x1,y1)
d,tr=dem(core,CELL,[(16,103),(17,103)])
np.save(f'{R}/data/raster/dem_core_40m.npy',d)
with rasterio.open(f'{R}/data/raster/dem_core_40m_EPSG32648.tif','w',driver='GTiff',width=d.shape[1],height=d.shape[0],count=1,dtype='float32',crs=CRS,transform=tr,compress='deflate',predictor=3) as o:o.write(d,1)
print('core',core,d.shape,d.min(),d.max())
wb=(cx-WIDE,cy-WIDE,cx+WIDE,cy+WIDE)
dw,_=dem(wb,400,[(a,o) for a in(15,16,17,18) for o in(102,103,104)],ov=True)
np.save(f'{R}/data/raster/dem_wide_400m.npy',dw); print('wide',dw.shape,dw.min(),dw.max())
# ---- Sentinel-2 L2A
def search(bbox,dt,cc,extra=None):
    q={'collections':['sentinel-2-l2a'],'bbox':bbox,'datetime':dt,'query':{'eo:cloud_cover':{'lt':cc}},'limit':250}
    r=urllib.request.Request('https://earth-search.aws.element84.com/v1/search',json.dumps(q).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(r,timeout=60))['features']
def refl(f,band,bounds,res,rs=Resampling.bilinear):
    a=f['assets'][band]; b0=a['raster:bands'][0]; w=int(round((bounds[2]-bounds[0])/res)); h=int(round((bounds[3]-bounds[1])/res))
    with rasterio.open(a['href']) as s, WarpedVRT(s,crs=CRS,transform=from_origin(bounds[0],bounds[3],res,res),width=w,height=h,resampling=rs,nodata=0,src_nodata=0) as v:
        q=v.read(1)
    boost=f['properties'].get('earthsearch:boa_offset_applied')
    off=0 if boost else b0.get('offset',0)
    m=q>0; return np.where(m,np.clip(q*np.float32(b0.get('scale',1e-4))+np.float32(off),0,1),0).astype('f4'),m
def srgb(x): x=np.clip(x,0,1); return np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)
GAIN=2.2  # stored albedo = reflectance*GAIN (documented; undone in no place, purely exposure)
ll=transform_bounds(CRS,4326,*core)
fs=sorted([f for f in search(list(ll),'2026-12-08T00:00:00Z/2026-12-08T23:59:59Z',1)],key=lambda f:f['id'])
print([f['id'] for f in fs],[f['properties'].get('earthsearch:boa_offset_applied') for f in fs])
W,H=int((x1-x0)/10),int((y1-y0)/10); B={}
for b in('red','green','blue','nir'):
    acc=None
    for f in fs:
        a,m=refl(f,b,core,10)
        acc=a if acc is None else np.where(acc>0,acc,a)
    B[b]=(acc*20000).clip(0,65535).astype('u2'); print(b,np.percentile(acc[::9,::9],[1,50,99]),(acc==0).mean())
g=B['green'].astype('f4');n=B['nir'].astype('f4');ndwi=((g-n)/(g+n+1)); r=B['red'].astype('f4'); ndvi=(n-r)/(n+r+1)
Image.fromarray((np.clip((ndwi-0.0)/.25,0,1)*255).astype('u1')).save(f'{R}/textures/MASK_water_S2_NDWI_10m.png')
np.save(f'{R}/data/raster/ndvi_10m_u8.npy',(np.clip(ndvi,0,1)*255).astype('u1')); del ndwi,ndvi,g,n,r
rgb=np.zeros((H,W,3),'u1')
for i,b in enumerate(('red','green','blue')): rgb[...,i]=(srgb(B[b].astype('f4')/20000*GAIN)*255+.5).astype('u1')
Image.fromarray(rgb).save(f'{R}/textures/TEX_core_S2_20261208_10m.jpg',quality=93,subsampling=0); print('core tex',rgb.shape)
del rgb,B
# ESA WorldCover 10m 2021
with rasterio.open('/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N15E102_Map.tif') as s, WarpedVRT(s,crs=CRS,transform=from_origin(x0,y1,10,10),width=W,height=H,resampling=Resampling.nearest) as v: wc=v.read(1)
Image.fromarray(wc).save(f'{R}/data/raster/worldcover_2021_10m.png'); u,c=np.unique(wc,return_counts=True); print('worldcover',{int(a):round(float(b)/wc.size*100,2) for a,b in zip(u,c)})
Image.fromarray(((wc==10)*255).astype('u1')).save(f'{R}/textures/MASK_forest_WorldCover_10m.png')
# wide mosaic at 110 m
res=110; N=int(2*WIDE/res); acc=np.zeros((N,N,3),'f4'); have=np.zeros((N,N),bool)
ll=transform_bounds(CRS,4326,*wb); c=search(list(ll),'2026-10-25T00:00:00Z/2026-12-23T00:00:00Z',8)
c=[f for f in c if f['properties'].get('s2:nodata_pixel_percentage',0)<95]; best={}
for f in c: best.setdefault(f['id'].split('_')[1],[]).append(f)
used=[]
for t,l in sorted(best.items()):
    l.sort(key=lambda f:(f['properties']['eo:cloud_cover']*2+f['properties'].get('s2:nodata_pixel_percentage',0)+(0 if '20261208' in f['id'] else 1)))
    for f in l[:3]:
        bb=transform_bounds(4326,CRS,*f['bbox']); 
        try: ch=[refl(f,b,wb,res,Resampling.nearest) for b in('red','green','blue')]
        except Exception as e: print('skip',f['id'],e); continue
        m=ch[0][1]&~have
        if m.sum()<200: break
        for i in range(3): acc[...,i][m]=ch[i][0][m]
        have|=m; used.append(f['id'])
print('wide cover',have.mean(),used)
med=[float(np.median(acc[...,i][have])) for i in range(3)]
for i in range(3): acc[...,i][~have]=med[i]
Image.fromarray((srgb(acc*GAIN)*255).astype('u1')).save(f'{R}/textures/TEX_wide_S2_110m.jpg',quality=92,subsampling=0)
json.dump({'crs':CRS,'origin_utm':[cx,cy],'origin_lonlat':list(Transformer.from_crs(CRS,4326,always_xy=True).transform(cx,cy)),'metres_per_blender_unit':100,'core_bounds':core,'core_cell_m':CELL,'core_shape':list(d.shape),'wide_half_m':WIDE,'wide_cell_m':400,'wide_shape':list(dw.shape),'albedo_gain':GAIN,'sentinel2_core':[f['id'] for f in fs],'sentinel2_wide':used,'sentinel2_wide_gap_fraction':float(1-have.mean()),'elev_core_min_max_m':[float(d.min()),float(d.max())]},open(f'{R}/config/geo.json','w'),indent=1)
