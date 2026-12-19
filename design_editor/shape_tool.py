"""Node editing on the shared local-coordinate vector document."""
from copy import deepcopy
from math import hypot


def point(x, y): return {'x': x, 'y': y}
def mix(a, b, t): return point(a['x']+(b['x']-a['x'])*t, a['y']+(b['y']-a['y'])*t)
def shifted(p, dx, dy): return point(p['x']+dx,p['y']+dy)


def control(vector, i):
    a=vector['nodes'][i]; b=vector['nodes'][(i+1)%len(vector['nodes'])]
    curved=bool(a.get('outgoing') or b.get('incoming'))
    if not curved: return a,mix(a,b,1/3),mix(a,b,2/3),b
    return a,a.get('outgoing') or a,b.get('incoming') or b,b


def subdivision(a,b,c,d,t):
    q0,q1,q2=mix(a,b,t),mix(b,c,t),mix(c,d,t)
    r0,r1=mix(q0,q1,t),mix(q1,q2,t)
    return q0,q2,r0,r1,mix(r0,r1,t)


def insert(vector,i,t):
    n=vector['nodes']; a,b,c,d=control(vector,i)
    q0,q2,r0,r1,p=subdivision(a,b,c,d,min(.999,max(.001,t)))
    curved=bool(a.get('outgoing') or d.get('incoming'))
    if curved:
        a['outgoing']=q0;d['incoming']=q2
        for endpoint in (a,d):
            if endpoint.get('type')=='symmetrical': endpoint['type']='smooth'
    n.insert(i+1,dict(p,incoming=r0 if curved else None,outgoing=r1 if curved else None,type='smooth' if curved else 'corner'))
    return i+1


def toggle_closed(vector):
    """Open/close the path while keeping M/L/C/Q/Z output valid.

    Closing adds the Z segment (the closing curve stays editable like any
    other); a path needs at least two nodes to be closeable.
    """
    if len(vector.get('nodes') or [])>=2:
        vector['closed']=not bool(vector.get('closed'))
    return vector


def tangent(n,key,p,independent=False):
    n[key]=p
    if independent:n['type']='corner'
    typ=n.get('type','corner')
    if typ=='corner':return
    other='incoming' if key=='outgoing' else 'outgoing'
    dx,dy=p['x']-n['x'],p['y']-n['y']; length=hypot(dx,dy)
    old=n.get(other)
    size=hypot(old['x']-n['x'],old['y']-n['y']) if old and typ=='smooth' else length
    if length:n[other]=shifted(n,-dx/length*size,-dy/length*size)
    elif typ=='symmetrical':n[other]=point(n['x'],n['y'])


class ShapeTool:
    def begin(self, vector, selected, x,y,width,height,tolerance,shift=False):
        self.vector=deepcopy(vector)
        self.start=(x,y);self.width=width;self.height=height;self.tolerance=tolerance
        self.selected=[i for i in selected if 0<=i<len(vector['nodes'])]
        hit=self.hit(x,y)
        if hit[0]=='node':
            i=hit[1]
            if shift:
                if i in self.selected:self.selected.remove(i)
                else:self.selected.append(i)
            elif i not in self.selected:self.selected=[i]
        elif hit[0]=='segment':
            self.selected=[hit[1],(hit[1]+1)%len(vector['nodes'])]
        elif hit[0]=='marquee' and not shift:self.selected=[]
        self.hit_result=hit
        return {'mode':hit[0],'selected':self.selected}

    def distance(self,p,x,y):return hypot((p['x']-x)*self.width,(p['y']-y)*self.height)

    def hit(self,x,y):
        n=self.vector['nodes'];r=self.tolerance
        anchors=[(self.distance(p,x,y),i) for i,p in enumerate(n)]
        nearby=min(anchors,default=(float('inf'),-1))
        if nearby[0]<=r*.65:return 'node',nearby[1],None
        grips=[(self.distance(n[i][k],x,y),i,k) for i in self.selected for k in ('incoming','outgoing') if n[i].get(k)]
        g=min(grips,default=(float('inf'),-1,None))
        if g[0]<=r:return 'handle',g[1],g[2]
        if nearby[0]<=r:return 'node',nearby[1],None
        best=(r,-1,0)
        for i in range(len(n) if self.vector['closed'] else max(0,len(n)-1)):
            pts=control(self.vector,i)
            def dist(t):return self.distance(subdivision(*pts,t)[-1],x,y)
            steps=32; k=min(range(steps+1),key=lambda k:dist(k/steps)); lo=max(0,(k-1)/steps); hi=min(1,(k+1)/steps)
            for _ in range(14):
                a=(2*lo+hi)/3;b=(lo+2*hi)/3
                if dist(a)<dist(b):hi=b
                else:lo=a
            t=(lo+hi)/2; d=dist(t)
            if d<best[0]:best=d,i,t
        return ('segment',best[1],best[2]) if best[1]>=0 else ('marquee',None,None)

    def update(self,x,y,alt=False):
        v=deepcopy(self.vector); n=v['nodes'];mode,i,key=self.hit_result
        dx,dy=x-self.start[0],y-self.start[1]
        if mode=='node':
            for idx in self.selected:
                o=n[idx];o.update(shifted(o,dx,dy))
                for k in ('incoming','outgoing'):
                    if o.get(k):o[k]=shifted(o[k],dx,dy)
        elif mode=='handle':tangent(n[i],key,shifted(n[i][key],dx,dy),alt)
        elif mode=='segment':
            j=(i+1)%len(n);a,d=n[i],n[j];t=min(.85,max(.15,key))
            c1=a.get('outgoing') or mix(a,d,1/3);c2=d.get('incoming') or mix(a,d,2/3)
            weight=1/(3*t*(1-t))
            tangent(a,'outgoing',shifted(c1,dx*weight,dy*weight),alt)
            tangent(d,'incoming',shifted(c2,dx*weight,dy*weight),alt)
        return v

    def release(self,x,y):
        if self.hit_result[0]=='marquee':
            a,b=self.start;l,r=sorted((a,x));t,d=sorted((b,y))
            self.selected=sorted(set(self.selected)|{i for i,n in enumerate(self.vector['nodes']) if l<=n['x']<=r and t<=n['y']<=d})
        return self.selected

    def double_click(self,x,y):
        mode,i,key=self.hit(x,y)
        v=deepcopy(self.vector)
        if mode=='segment':return v,[insert(v,i,key)]
        if mode=='node':return v,self.delete(v,[i])
        return v,self.selected

    @staticmethod
    def delete(v,indices):
        n=v['nodes'];minimum=3 if v['closed'] else 2
        for i in sorted(set(indices),reverse=True):
            if not 0<=i<len(n) or len(n)<=minimum:continue
            prev=n[(i-1)%len(n)] if i>0 or v['closed'] else None
            nxt=n[(i+1)%len(n)] if i+1<len(n) or v['closed'] else None
            n.pop(i)
            if prev is not None and nxt is not None:
                # Keep tangent directions and constrain length to the new chord.
                limit=hypot(prev['x']-nxt['x'],prev['y']-nxt['y'])/2
                for o,key in ((prev,'outgoing'),(nxt,'incoming')):
                    h=o.get(key)
                    if h:
                        dx=h['x']-o['x'];dy=h['y']-o['y'];mag=hypot(dx,dy)
                        if mag>limit:
                            o[key]=shifted(o,dx*limit/mag,dy*limit/mag)
                            if o.get('type')=='symmetrical':o['type']='smooth'
            elif prev is not None:
                prev['outgoing']=None
                if prev.get('type')=='symmetrical':prev['type']='smooth'
            elif nxt is not None:
                nxt['incoming']=None
                if nxt.get('type')=='symmetrical':nxt['type']='smooth'
        return []
