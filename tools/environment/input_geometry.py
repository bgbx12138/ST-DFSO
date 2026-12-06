"""Common deterministic initial geometry; coordinates use the pilot's (i=latitude,j=longitude) convention."""
import heapq
import math
import numpy as np

def get_geometry(c,depth):
    south,north,west,east=c['area']
    blocked=(~np.isfinite(depth)) | (depth<=6.15)
    ny,nx=blocked.shape
    def wet(p):return 0<=p[0]<ny and 0<=p[1]<nx and not blocked[p]
    def touched(a,b):
        di=b[0]-a[0];dj=b[1]-a[1];i,j=a;u=v=0
        yield (i,j)
        while (i,j)!=b:
            balance=(1+2*u)*abs(dj)-(1+2*v)*abs(di)
            if balance==0:
                ii=i+int(np.sign(di));jj=j+int(np.sign(dj))
                yield (ii,j); yield (i,jj)
                i,j=ii,jj;u+=1;v+=1
            elif balance<0: i+=int(np.sign(di));u+=1
            else: j+=int(np.sign(dj));v+=1
            yield (i,j)
    def clear(a,b):return all(wet(p) for p in touched(a,b))
    def repair(a,b):
        q=[(math.dist(a,b),0,a)];best={a:0};prev={}
        while q:
            _,g,x=heapq.heappop(q)
            if g!=best[x]:continue
            if x==b:break
            for di,dj in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                y=(x[0]+di,x[1]+dj);cost=g+math.hypot(di,dj)
                if wet(y) and clear(x,y) and cost<best.get(y,math.inf):
                    best[y]=cost;prev[y]=x;heapq.heappush(q,(cost+math.dist(y,b),cost,y))
        full=[b]
        while full[-1]!=a:full.append(prev[full[-1]])
        full.reverse();filtered=[a];i=0
        while i+1<len(full):
            j=max(j for j in range(i+1,min(i+12,len(full))) if math.dist(full[i],full[j])<=10 and clear(full[i],full[j]))
            filtered.append(full[j]);i=j
        return filtered[1:]
    anchors=[(round((la-south)*12),round((lo-west)*12)) for la,lo in c['anchors']]
    if not all(wet(a) for a in anchors): raise ValueError(('non-water anchor',c['id'],[(p,a) for p,a in zip(c['anchors'],anchors) if not wet(a)]))
    pts=[anchors[0]]
    for a,b in zip(anchors,anchors[1:]):
        n=math.ceil(math.dist(a,b)/9)
        normal=[tuple(round(x+(y-x)*k/n) for x,y in zip(a,b)) for k in range(1,n+1)]
        if all(wet(y) and clear(x,y) for x,y in zip([a]+normal,normal)):pts.extend(normal)
        else:pts.extend(repair(a,b))
    assert len(set(pts))==len(pts) and all(clear(a,b) and math.dist(a,b)<=10 for a,b in zip(pts,pts[1:]))
    assert all(abs(la-(south+p[0]/12))<1e-7 and abs(lo-(west+p[1]/12))<1e-7 for (la,lo),p in zip(c['anchors'],anchors))
    cells={p for a,b in zip(pts,pts[1:]) for p in touched(a,b)}
    def length(a,b):
        lat1,lon1=map(math.radians,(south+a[0]/12,west+a[1]/12))
        lat2,lon2=map(math.radians,(south+b[0]/12,west+b[1]/12))
        h=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
        return 2*6371008.8/1852*math.asin(math.sqrt(h))
    distance=sum(length(a,b) for a,b in zip(pts,pts[1:]))
    area=dict(latMin=south,latMax=north,lonMin=west,lonMax=east)
    grid=dict(nx=nx,ny=ny)
    obstacles=dict(projectName='obstacle',area=area,gridXY=grid,obstacleMap=blocked.tolist(),
                   obstacleCodeMap=blocked.astype(int).tolist(),obstacleCount=int(blocked.sum()))
    return obstacles,~blocked,[dict(i=i,j=j) for i,j in pts],cells,distance

