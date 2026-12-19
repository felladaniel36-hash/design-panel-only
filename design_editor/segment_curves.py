"""Mapping between a hit-test polyline and the editable source Bézier path."""
from bisect import bisect_right
from math import hypot


def lerp(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def bisect_curve(c,t):
    a,b,c1,d=c
    e,f,g=lerp(a,b,t),lerp(b,c1,t),lerp(c1,d,t)
    h,i=lerp(e,f,t),lerp(f,g,t)
    p=lerp(h,i,t)
    return (a,e,h,p),(p,i,g,d)


class CurveOutline:
    def __init__(self, commands, closed):
        self.points=[]
        self.runs=[]
        self.length=0
        start=None
        for op,*coords in commands:
            if op=='M':
                start=tuple(coords)
                self.points.append(start)
            elif op=='L' or op=='Z':
                end=tuple(coords) if op=='L' else start
                if end!=self.points[-1]:
                    self.add((self.points[-1],end))
            elif op=='C':
                self.add((self.points[-1],tuple(coords[:2]),tuple(coords[2:4]),tuple(coords[4:])))
        if closed and self.points and self.points[-1]!=start:
            self.add((self.points[-1],start))
        self.ends=[run[0][-1] for run in self.runs]

    def add(self, curve):
        distances=[self.length]
        params=[0.]

        def append(t,p):
            q=self.points[-1]
            step=hypot(p[0]-q[0],p[1]-q[1])
            if step>1e-12:
                self.length+=step
                self.points.append(p)
                distances.append(self.length)
                params.append(t)

        def sample(c,a,b,depth=0):
            chord=hypot(c[3][0]-c[0][0],c[3][1]-c[0][1])
            length=sum(hypot(q[0]-p[0],q[1]-p[1]) for p,q in zip(c,c[1:]))
            # A maximum parameter interval also preserves non-uniform speed on straight cubics.
            if depth>=13 or (b-a<=1/32 and length-chord<=.015):
                append(b,c[-1]);return
            left,right=bisect_curve(c,.5)
            mid=(a+b)/2
            sample(left,a,mid,depth+1);sample(right,mid,b,depth+1)

        if len(curve)==4: sample(curve,0.,1.)
        else: append(1.,curve[-1])
        if len(distances)>1:
            self.runs.append((distances,params,curve))

    def section(self,a,b):
        if a>=self.length-1e-8 or b-a<1e-8:
            return []
        result=[]
        for dist,param,c in self.runs[bisect_right(self.ends,a+1e-8):]:
            if dist[0]>=b-1e-8: break

            def at(value):
                if value<=dist[0]+1e-8: return 0.
                if value>=dist[-1]-1e-8: return 1.
                i=bisect_right(dist,value)-1
                return param[i]+(param[i+1]-param[i])*(value-dist[i])/(dist[i+1]-dist[i])

            t,u=at(a),at(b)
            if len(c)==4:
                left,_=bisect_curve(c,u)
                _,part=bisect_curve(left,t/u)
                result.append(part)
            else:
                result.append((lerp(*c,t),lerp(*c,u)))
        return result

    def path(self, intervals, start, end):
        parts=[]
        for a,b in intervals:
            if a>=self.length:
                parts+=self.section(a-self.length,b-self.length)
            else:
                parts+=self.section(a,min(b,self.length))
                if b>self.length:
                    parts+=self.section(0,b-self.length)
        if not parts:
            return []
        # Pin both cut endpoints to the same computed contacts, so adjoining
        # paths meet exactly; move the relevant control with its endpoint.
        def pin(part,p,first):
            part=list(part)
            idx=0 if first else -1
            old=part[idx]
            if len(part)==4:
                ctrl=1 if first else -2
                part[ctrl]=tuple(x+y-z for x,y,z in zip(part[ctrl],p,old))
            part[idx]=p
            return part
        parts[0]=pin(parts[0],start,True)
        parts[-1]=pin(parts[-1],end,False)
        return [['M',*start]]+[['L',*s[1]] if len(s)==2 else ['C',*s[1],*s[2],*s[3]] for s in parts]
