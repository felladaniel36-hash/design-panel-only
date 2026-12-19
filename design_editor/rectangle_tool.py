"""Rectangle gestures in artboard pixels, emitting the shared scene schema."""
from math import atan2, copysign, degrees, hypot

KAPPA = .5522847498307936


def rectangle_nodes(width, height, radius=0):
    r=max(0,min(radius,width/2,height/2))
    def node(x,y,incoming=None,outgoing=None):
        def local(p): return None if p is None else dict(x=p[0]/width,y=p[1]/height)
        return dict(x=x/width,y=y/height,incoming=local(incoming),outgoing=local(outgoing),type='smooth' if incoming or outgoing else 'corner')
    if not r:
        return [node(0,0),node(width,0),node(width,height),node(0,height)]
    k=KAPPA*r
    return [node(r,0,(r-k,0)),node(width-r,0,outgoing=(width-r+k,0)),
            node(width,r,(width,r-k)),node(width,height-r,outgoing=(width,height-r+k)),
            node(width-r,height,(width-r+k,height)),node(r,height,outgoing=(r-k,height)),
            node(0,height-r,(0,height-r+k)),node(0,r,outgoing=(0,r-k))]


class RectangleTool:
    def __init__(self,min_size=2):
        self.min_size=min_size
        self.cancel()

    def cancel(self):
        self.stage=0;self.start=None;self.baseline=None

    def press(self,x,y,angled):
        if self.stage==2 and angled:return
        self.cancel();self.start=(x,y);self.angled=angled;self.stage=1

    def preview(self,x,y,shift=False,ctrl=False):
        if not self.stage:return None
        a,b=self.start;dx,dy=x-a,y-b
        if not self.angled:
            if ctrl:
                edge=max(abs(dx),abs(dy));dx=copysign(edge,dx);dy=copysign(edge,dy)
            if shift:return dict(x=a-abs(dx),y=b-abs(dy),w=2*abs(dx),h=2*abs(dy),angle=0)
            return dict(x=min(a,a+dx),y=min(b,b+dy),w=abs(dx),h=abs(dy),angle=0)
        if self.stage==1:return dict(line=[a,b,x,y])
        bx,by=self.baseline;vx,vy=bx-a,by-b;w=hypot(vx,vy)
        nx,ny=-vy/w,vx/w
        depth=(x-a)*nx+(y-b)*ny;h=abs(depth)
        cx=(a+bx+nx*depth)/2;cy=(b+by+ny*depth)/2
        return dict(x=cx-w/2,y=cy-h/2,w=w,h=h,angle=degrees(atan2(vy,vx)))

    def release(self,x,y,shift=False,ctrl=False):
        draft=self.preview(x,y,shift,ctrl)
        if draft is None:return None
        if 'line' in draft:
            if hypot(x-self.start[0],y-self.start[1])>=self.min_size:
                self.baseline=(x,y);self.stage=2
            else:self.cancel()
            return None
        if min(draft['w'],draft['h'])<self.min_size:
            if not self.angled:self.cancel()
            return None
        self.cancel();return draft
