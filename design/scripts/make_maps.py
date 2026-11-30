import json, math, sys
import os
P=os.path.join(os.path.dirname(__file__),'..','..')+'/'
OUT=os.path.join(os.path.dirname(__file__),'..','assets')+'/'
G=json.load(open(P+'web/public/districts.geojson'))
S=json.load(open(P+'web/public/states.geojson'))
D={d['lgd']:d for d in json.load(open(P+'artifacts/districts.json'))}
KEY='rabi_2026_27:current'
COL={'low':'#E8DDC7','medium':'#E1A23C','high':'#9E3B1E',None:'#D3CABB','no_data':'#D3CABB'}
def band(l):
    r=(D.get(l) or {}).get('risk',{}).get(KEY) or {}
    return r.get('band')
def rings(geom):
    if geom['type']=='Polygon': return geom['coordinates']
    return [r for p in geom['coordinates'] for r in p]
def dp(pts,eps):
    if len(pts)<3: return pts
    a,b=pts[0],pts[-1];dx,dy=b[0]-a[0],b[1]-a[1];n=math.hypot(dx,dy) or 1e-9
    i,dm=0,0
    for k in range(1,len(pts)-1):
        p=pts[k];d=abs(dy*p[0]-dx*p[1]+b[0]*a[1]-b[1]*a[0])/n if n>1e-9 else math.hypot(p[0]-a[0],p[1]-a[1])
        if d>dm:i,dm=k,d
    if dm>eps: return dp(pts[:i+1],eps)[:-1]+dp(pts[i:],eps)
    return [a,b]
def make(feats,sfeats,W,eps,name,hl=None,pad=8,sw=0.35,ssw=0.9,bbox=None):
    xs=[];ys=[]
    lat0=22
    k=math.cos(math.radians(lat0))
    for f in feats:
        for r in rings(f['geometry']):
            for x,y in r: xs.append(x*k);ys.append(y)
    x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
    s=(W-2*pad)/(x1-x0);H=int((y1-y0)*s+2*pad)
    def pr(x,y): return ((x*k-x0)*s+pad,(y1-y)*s+pad)
    def path(geom):
        out=[]
        for r in rings(geom):
            pts=[pr(x,y) for x,y in r]
            pts=dp(pts,eps)
            if len(pts)<3: continue
            out.append('M'+'L'.join(f'{x:.1f},{y:.1f}' for x,y in pts)+'Z')
        return ''.join(out)
    el=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    for f in feats:
        l=f['properties']['lgd'];c=COL[band(l)]
        el.append(f'<path d="{path(f["geometry"])}" fill="{c}" stroke="#FBF8F2" stroke-width="{sw}"/>')
    for f in sfeats:
        el.append(f'<path d="{path(f["geometry"])}" fill="none" stroke="#3A332B" stroke-opacity="0.55" stroke-width="{ssw}" stroke-linejoin="round"/>')
    if hl:
        for f in feats:
            if f['properties']['lgd']==hl:
                el.append(f'<path d="{path(f["geometry"])}" fill="none" stroke="#1D1A16" stroke-width="3" stroke-linejoin="round"/>')
    el.append('</svg>')
    open(OUT+name,'w').write(''.join(el));print(name,W,H,len(''.join(el))//1024,'KB')
from collections import Counter
print(Counter(band(f['properties']['lgd']) for f in G['features']))
make(G['features'],S['features'],720,0.7,'map_india_rabi.svg')
ka=[f for f in G['features'] if f['properties']['state']=='Karnataka']
kas=[f for f in S['features'] if f['properties']['state']=='Karnataka']
make(ka,kas,420,0.5,'map_karnataka_kalaburagi.svg',hl=538,sw=0.8,ssw=1.2)

KEY='rabi_2026_27:neutral'
make(G['features'],S['features'],720,0.7,'map_india_rabi_neutral.svg')
# pixel position of Kalaburagi centroid in the 720 map
k=math.cos(math.radians(22));xs=[];ys=[]
for f in G['features']:
    for r in rings(f['geometry']):
        for x,y in r: xs.append(x*k);ys.append(y)
x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys);s=(720-16)/(x1-x0)
c=D[538]['centroid'];print('kal px',(c[0]*k-x0)*s+8,(y1-c[1])*s+8)
