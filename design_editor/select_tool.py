"""Pick engine over the editor's existing normalized, ID-based document.

Box transforms remain non-destructive: canonical path nodes are not rewritten.
Pointer math uses artboard pixels, including on non-square viewports.
"""
from copy import deepcopy
import math

HANDLES = dict(tl=(0,0), t=(.5,0), tr=(1,0), r=(1,.5), br=(1,1), b=(.5,1), bl=(0,1), l=(0,.5))


class SelectTool:
    def begin(self, nodes, ids, handle, mode, x, y, width, height, pivot=None, bounds=None, snap_rotation=True, primary=None, local_bounds=None):
        self.nodes = [deepcopy(n) for n in nodes if n['uid'] in ids and not (n.get('locked') or n.get('hidden'))]
        if not self.nodes or min(width,height) <= 0:
            return False
        self.width, self.height = width, height
        self.start, self.handle, self.mode = (x,y), handle, mode
        self.box = (min(n['sx']*width for n in self.nodes), min(n['sy']*height for n in self.nodes),
                    max((n['sx']+n['sw'])*width for n in self.nodes), max((n['sy']+n['sh'])*height for n in self.nodes))
        if bounds is not None:
            self.box = tuple(bounds)
        l,t,r,b = self.box
        self.snap_rotation = snap_rotation
        self.reference_angle = next((n.get("angle", 0) for n in self.nodes if n["uid"] == primary), self.nodes[0].get("angle", 0))
        self.pivot = pivot or [(l+r)/2,(t+b)/2]
        self.local_box = tuple(local_bounds) if local_bounds is not None and len(self.nodes)==1 else None
        return True

    def update(self, x, y, shift=False, alt=False, ctrl=False):
        dx,dy = x-self.start[0], y-self.start[1]
        w,h = self.width,self.height
        l,t,r,b = self.box
        px,py = self.pivot
        if self.handle == 'pivot':
            return {'pivot':[px+dx,py+dy], 'updates':[]}
        a,c = HANDLES[self.handle]
        output = []
        snapped_angle = None
        if self.mode == 'resize':
            local = self.local_box
            if local:
                l,t,r,b=local
                theta=math.radians(self.nodes[0].get('angle',0));cs,s=math.cos(theta),math.sin(theta)
                dx,dy=cs*dx+s*dy,-s*dx+cs*dy
            paragraph = len(self.nodes)==1 and bool(self.nodes[0].get('paragraphText'))
            centered = shift or (alt and not paragraph)
            ox = (l+r)/2 if centered else r-(r-l)*a
            oy = (t+b)/2 if centered else b-(b-t)*c
            hx,hy=l+(r-l)*a,t+(b-t)*c
            sx = 1+dx/(hx-ox) if a!=.5 and hx!=ox else 1
            sy = 1+dy/(hy-oy) if c!=.5 and hy!=oy else 1
            corner=a!=.5 and c!=.5
            point_text=len(self.nodes)==1 and self.nodes[0].get('kind')=='Text' and self.nodes[0].get('autoText')
            if corner or point_text:
                factor = sx if c==.5 else sy if a==.5 else max((sx,sy),key=lambda f:abs(f-1))
                if point_text and corner and not ctrl:
                    # Project onto the resize diagonal rather than amplifying
                    # tiny vertical movements on a wide, shallow ink box.
                    vx,vy=hx-ox,hy-oy
                    length_sq=vx*vx+vy*vy
                    factor=1+(dx*vx+dy*vy)/length_sq if length_sq else 1
                    sx=sy=factor
                sx = math.copysign(abs(factor),sx if a!=.5 else 1)
                sy = math.copysign(abs(factor),sy if c!=.5 else 1)
            sx,sy=(math.copysign(max(.02,abs(f)),f) if ctrl else max(.02,f) for f in (sx,sy))
            for n in self.nodes:
                if local:
                    initial_w,initial_h=n['sw']*w,n['sh']*h
                    cx,cy=initial_w/2,initial_h/2
                    world_x,world_y=n['sx']*w+cx,n['sy']*h+cy
                    dcx,dcy=ox+(cx-ox)*sx-cx,oy+(cy-oy)*sy-cy
                    new_x,new_y=world_x+cs*dcx-s*dcy,world_y+s*dcx+cs*dcy
                    span_w,span_h=abs(initial_w*sx),abs(initial_h*sy)
                    left,top=new_x-span_w/2,new_y-span_h/2
                else:
                    left=ox+(n['sx']*w-ox)*sx; right=left+n['sw']*w*sx
                    top=oy+(n['sy']*h-oy)*sy; bottom=top+n['sh']*h*sy
                    left,top,span_w,span_h=min(left,right),min(top,bottom),abs(right-left),abs(bottom-top)
                output.append(dict(uid=n['uid'],sx=left/w,sy=top/h,sw=span_w/w,sh=span_h/h,
                    flipX=bool(n.get('flipX')) != (sx<0),flipY=bool(n.get('flipY')) != (sy<0)))
                if n.get('kind')=='Text' and (point_text or corner and (alt or not n.get('paragraphText'))):
                    output[-1]['fontSize']=max(1,round(n.get('fontSize',16)*abs(sx),2))
                    if n.get('textTracking'):
                        output[-1]['textTracking']=max(-.4*output[-1]['fontSize'],min(48,n['textTracking']*abs(sx)))
                    if n.get('textCurve'):
                        output[-1]['textCurve']=max(-400,min(400,n['textCurve']*abs(sx)))
            if local:
                ux,uy=cs*(px-world_x)+s*(py-world_y)+cx,-s*(px-world_x)+cs*(py-world_y)+cy
                ux,uy=ox+(ux-ox)*sx-cx,oy+(uy-oy)*sy-cy
                pivot=[world_x+cs*ux-s*uy,world_y+s*ux+cs*uy]
            else: pivot=[ox+(px-ox)*sx,oy+(py-oy)*sy]
        elif a!=.5 and c!=.5:
            delta=math.atan2(y-py,x-px)-math.atan2(self.start[1]-py,self.start[0]-px)
            deg=(math.degrees(delta)+180)%360-180
            absolute=self.reference_angle+deg
            snap_angle=math.floor(absolute/45+.5)*45
            if not alt and (ctrl or (self.snap_rotation and abs(absolute-snap_angle)<=6)):
                deg=snap_angle-self.reference_angle
                snapped_angle=snap_angle%360
            elif shift:
                deg=round(deg/15)*15
            output=self.rotation_updates(deg)
            pivot=self.pivot
        else:
            kx=dx/(t-py if c==0 else b-py) if a==.5 and (t-py if c==0 else b-py) else 0
            ky=dy/(l-px if a==0 else r-px) if c==.5 and (l-px if a==0 else r-px) else 0
            kx,ky=(min(1.7,max(-1.7,k)) for k in (kx,ky))
            for n in self.nodes:
                cx=(n['sx']+n['sw']/2)*w-px; cy=(n['sy']+n['sh']/2)*h-py
                output.append(dict(uid=n['uid'],sx=n['sx']+kx*cy/w,sy=n['sy']+ky*cx/h,
                    skew=max(-60,min(60,n.get('skew',0)+math.degrees(math.atan(kx)))),
                    skewY=max(-60,min(60,n.get('skewY',0)+math.degrees(math.atan(ky))))))
            pivot=self.pivot
        return {'updates':output,'pivot':pivot,'angleSnap':snapped_angle}

    def rotation_updates(self, degrees):
        w,h=self.width,self.height
        px,py=self.pivot
        s,cs=math.sin(math.radians(degrees)),math.cos(math.radians(degrees))
        updates=[]
        for n in self.nodes:
            cx=(n['sx']+n['sw']/2)*w-px; cy=(n['sy']+n['sh']/2)*h-py
            updates.append(dict(uid=n['uid'],sx=(px+cx*cs-cy*s)/w-n['sw']/2,
                sy=(py+cx*s+cy*cs)/h-n['sh']/2,angle=n.get('angle',0)+degrees))
        return updates

    def rotate_to(self, angle):
        return {'updates':self.rotation_updates(angle-self.reference_angle),'pivot':self.pivot}

    @staticmethod
    def order(nodes, ids, action):
        ids=set(ids); nodes=list(nodes)
        if action in ('front','back'):
            selected=[n for n in nodes if n['uid'] in ids]
            rest=[n for n in nodes if n['uid'] not in ids]
            return rest+selected if action=='front' else selected+rest
        steps=range(len(nodes)-2,-1,-1) if action=='forward' else range(1,len(nodes))
        for i in steps:
            j=i+(1 if action=='forward' else -1)
            if nodes[i]['uid'] in ids and nodes[j]['uid'] not in ids: nodes[i],nodes[j]=nodes[j],nodes[i]
        return nodes
