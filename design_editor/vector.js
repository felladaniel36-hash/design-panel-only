.pragma library

// Local coordinates are relative to the object's box. Handles are absolute
// within that local space, not offsets from the anchor.
function point(x,y) { return {x:x,y:y}; }
function node(x,y,inX,inY,outX,outY,type) {
    return {x:x,y:y,incoming:inX===undefined?null:point(inX,inY),outgoing:outX===undefined?null:point(outX,outY),type:type||'corner'};
}
function read(o) {
    if(o.vector) return JSON.parse(o.vector);
    return {closed:!!o.closed,nodes:JSON.parse(o.points||'[]').map(function(p){
        var x=p[0],y=p[1],dx=p[2]||0,dy=p[3]||0;
        return dx||dy?node(x,y,x-dx,y-dy,x+dx,y+dy,'symmetrical'):node(x,y);
    })};
}
function handle(n,key,x,y,independent) {
    n[key]=point(x,y);
    if(independent)n.type='corner';
    if(n.type==='corner')return;
    var opposite=key==='incoming'?'outgoing':'incoming';
    var dx=x-n.x,dy=y-n.y,len=Math.hypot(dx,dy);
    var h=n[opposite],size=n.type==='symmetrical'||!h?len:Math.hypot(h.x-n.x,h.y-n.y);
    if(len>0)n[opposite]=point(n.x-dx/len*size,n.y-dy/len*size);
    else if(n.type==='symmetrical')n[opposite]=point(n.x,n.y);
}
function commands(v) {
    var n=v.nodes;if(!n.length)return [];
    var result=[['M',n[0].x,n[0].y]];
    for(var i=1;i<n.length+(v.closed?1:0);i++){
        var a=n[i-1],b=n[i%n.length];
        if(a.outgoing||b.incoming){var c=a.outgoing||a,d=b.incoming||b;result.push(['C',c.x,c.y,d.x,d.y,b.x,b.y]);}
        else result.push(['L',b.x,b.y]);
    }
    if(v.closed)result.push(['Z']);return result;
}
// R7 (Step 20): polygon side notches. `notches` is a JSON string of per-edge
// indentation fractions (the edge midpoint pulled that far toward the center);
// absent/empty/all-zero renders the regular n-gon, byte-identical to the
// pre-notch builder. Each fraction is clamped to [0, 0.99] — Step 25's
// no-hard-stop owner spec, superseding Step 20's conservative 0.45 star
// inset ceiling (documented override). 0.99 stops just short of the center,
// so the polygon stays simple at n >= 3 and the grip rides the rendered
// geometry at every t the drag can produce.
function readNotches(o) {
    var raw=[];
    if(o.notches){try{raw=JSON.parse(o.notches);}catch(e){raw=[];}}
    if(!Array.isArray(raw))raw=[];
    var t=[];
    for(var i=0;i<raw.length;i++){
        var v=Number(raw[i]);
        t.push(isFinite(v)?Math.min(.99,Math.max(0,v)):0);
    }
    return t;
}

// Regular n-gon vertices in local [0,1] space, apex at the top — the exact
// expression the pre-notch Polygon branch used (kept for byte identity).
function polygonVertices(count) {
    var v=[];
    for(var i=0;i<count;i++){
        var a=i*2*Math.PI/count-Math.PI/2;
        v.push(node(.5+.5*Math.cos(a),.5+.5*Math.sin(a)));
    }
    return v;
}

// Un-notched midpoint of every edge (local space) — the R7 handle anchors.
function polygonMidpoints(o) {
    var v=polygonVertices(o.sides),m=[];
    for(var e=0;e<v.length;e++){
        var p=v[e],q=v[(e+1)%v.length];
        m.push([(p.x+q.x)/2,(p.y+q.y)/2]);
    }
    return m;
}

// B4 (Step 25): notch drag soft limit. The raw projection along the
// midpoint→center axis maps to the stored depth t: 1:1 for t ≤ 0.95, then a
// 0.1× resistance rate up to the 0.99 geometric max (just shy of the center,
// where the polygon would collapse) — the drag never dead-ends. Outward
// floors at 0 (a midpoint cannot travel outside the shape).
function notchDragT(raw) {
    if(!isFinite(raw)||raw<=0)return 0;
    if(raw<=0.95)return raw;
    return Math.min(0.99,0.95+(raw-0.95)*0.1);
}

// Handle position per edge: the midpoint pulled toward the center by that
// edge's current notch (0 = the midpoint itself).
function polygonHandles(o) {
    var m=polygonMidpoints(o),t=readNotches(o),out=[];
    for(var e=0;e<m.length;e++){
        var d=t[e]||0;
        out.push([m[e][0]+(.5-m[e][0])*d,m[e][1]+(.5-m[e][1])*d]);
    }
    return out;
}

function convert(o,w,h) {
    if(o.kind==='Path')return read(o);
    var k=.5522847498307936,n=[];
    if(o.kind==='Ellipse'){
        if(o.ellipseMode==='Arc'||o.ellipseMode==='Pie')return ellipseSector(o.arcStart,o.arcSweep,o.ellipseMode==='Pie');
        var r=k/2;
        n=[node(.5,0,.5-r,0,.5+r,0,'symmetrical'),node(1,.5,1,.5-r,1,.5+r,'symmetrical'),node(.5,1,.5+r,1,.5-r,1,'symmetrical'),node(0,.5,0,.5+r,0,.5-r,'symmetrical')];
    } else if(o.kind==='Polygon'){
        var count=o.sides;
        var verts=polygonVertices(count),t=readNotches(o),notched=false;
        for(var e=0;e<count;e++)if(t[e]>0){notched=true;break;}
        if(!notched)n=verts;
        else for(var e=0;e<count;e++){
            n.push(verts[e]);
            var d=t[e];
            if(d>0){
                var next=verts[(e+1)%count];
                var mx=(verts[e].x+next.x)/2,my=(verts[e].y+next.y)/2;
                n.push(node(mx+(.5-mx)*d,my+(.5-my)*d));
            }
        }
    } else {
        var radius=Math.min(o.corner,Math.min(w,h)/2),x=radius/w,y=radius/h;
        if(!radius)n=[node(0,0),node(1,0),node(1,1),node(0,1)];
        else n=[node(x,0,x*(1-k),0),node(1-x,0,undefined,undefined,1-x*(1-k),0),node(1,y,1,y*(1-k)),node(1,1-y,undefined,undefined,1,1-y*(1-k)),node(1-x,1,1-x*(1-k),1),node(x,1,undefined,undefined,x*(1-k),1),node(0,1-y,0,1-y*(1-k)),node(0,y,undefined,undefined,0,y*(1-k))];
    }
    return {closed:true,nodes:n};
}

// Parametric rectangles share one radius across all four corners.
function dragRectangleCorner(anchor, radius, width, height, dx, dy) {
    var limit=Math.min(width,height)/2;
    var start=Math.max(0,Math.min(radius,limit));
    var ix=(anchor.x<.5?1:-1)*dx, iy=(anchor.y<.5?1:-1)*dy;
    var onX=anchor.x<=1e-7||anchor.x>=1-1e-7, onY=anchor.y<=1e-7||anchor.y>=1-1e-7;
    var delta=onX&&onY ? (Math.abs(ix)>=Math.abs(iy)?ix:iy) : onY?ix:iy;
    return Math.round(Math.max(0,Math.min(limit,start+delta))*100)/100;
}

function canRoundRectangle(o, w, h) {
    if(o.kind==='Rectangle'||o.kind==='Section')return true;
    if(o.kind!=='Path')return false;
    var v=read(o), nodes=v.nodes, eps=1e-5;
    if(!v.closed)return false;
    function near(a,b){return Math.abs(a-b)<=eps;}
    if(nodes.length===4 && nodes.every(function(n){return !n.incoming&&!n.outgoing;})){
        var seen={};
        for(var i=0;i<4;i++){
            var n=nodes[i], next=nodes[(i+1)%4], x=Math.round(n.x),y=Math.round(n.y);
            if((x!==0&&x!==1)||(y!==0&&y!==1)||!near(n.x,x)||!near(n.y,y)||seen[x+','+y])return false;
            if(near(n.x,next.x)===near(n.y,next.y))return false;
            seen[x+','+y]=true;
        }
        return true;
    }
    if(nodes.length!==8||!(o.corner>0))return false;
    var expected=convert({kind:'Rectangle',corner:o.corner},w,h).nodes;
    function same(a,b){return a&&b?near(a.x,b.x)&&near(a.y,b.y):!a&&!b;}
    return nodes.every(function(n,i){var m=expected[i];return same(n,m)&&same(n.incoming,m.incoming)&&same(n.outgoing,m.outgoing);});
}

function svgData(vector,w,h) {
    return commands(vector).map(function(op){
        return op[0]+op.slice(1).map(function(value,i){return String(value*(i%2?h:w));}).join(' ');
    }).join(' ');
}

function ellipseSector(start,sweep,pie){
    var limit=Math.max(-359.99,Math.min(359.99,Number(sweep)||0)), a=(Number(start)||0)*Math.PI/180;
    var count=Math.max(1,Math.ceil(Math.abs(limit)/90)),step=limit*Math.PI/180/count,n=[];
    for(var i=0;i<=count;i++){
        var t=a+i*step,x=.5+.5*Math.cos(t),y=.5+.5*Math.sin(t),s=2/3*Math.tan(step/4);
        n.push(node(x,y,i?x+s*Math.sin(t):undefined,i?y-s*Math.cos(t):undefined,i<count?x-s*Math.sin(t):undefined,i<count?y+s*Math.cos(t):undefined,'smooth'));
    }
    if(pie)n.push(node(.5,.5));
    return {closed:pie,nodes:n};
}

// Tight bounds of the painted centerline, using cubic derivative roots rather
// than either the original container or the Bézier control polygon.
function bounds(v) {
    if(!v.nodes.length)return null;
    var l=Infinity,t=Infinity,r=-Infinity,b=-Infinity;
    function include(x,y){l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);}
    function extrema(p,q,r,s){
        var a=-p+3*q-3*r+s,d=2*(p-2*q+r),c=q-p;
        if(Math.abs(a)<1e-12)return Math.abs(d)<1e-12?[]:[-c/d];
        var disc=d*d-4*a*c;if(disc<0)return [];
        var root=Math.sqrt(disc);return [(-d-root)/(2*a),(-d+root)/(2*a)];
    }
    function at(p,q,r,s,u){var w=1-u;return w*w*w*p+3*w*w*u*q+3*w*u*u*r+u*u*u*s;}
    for(var i=0;i<v.nodes.length;i++)include(v.nodes[i].x,v.nodes[i].y);
    for(var j=0;j<v.nodes.length-(v.closed?0:1);j++){
        var a=v.nodes[j],d=v.nodes[(j+1)%v.nodes.length];
        if(!a.outgoing&&!d.incoming)continue;
        var c=a.outgoing||a,e=d.incoming||d;
        extrema(a.x,c.x,e.x,d.x).concat(extrema(a.y,c.y,e.y,d.y)).forEach(function(u){
            if(u>0&&u<1)include(at(a.x,c.x,e.x,d.x,u),at(a.y,c.y,e.y,d.y,u));
        });
    }
    return {l:l,t:t,r:r,b:b};
}

function fitBox(o) {
    if(o.kind!=='Path'||o.angle||o.skew||o.skewY||o.flipX||o.flipY||o.crop||o.clipL||o.clipT||o.clipR||o.clipB||!(o.sw>0&&o.sh>0))return null;
    var v=read(o),g=bounds(v);if(!g||!isFinite(g.l+g.t+g.r+g.b))return null;
    var w=Math.max(0.000001/o.sw,g.r-g.l),h=Math.max(0.000001/o.sh,g.b-g.t);
    var x=(g.l+g.r-w)/2,y=(g.t+g.b-h)/2;
    if(Math.abs(x)+Math.abs(y)+Math.abs(w-1)+Math.abs(h-1)<1e-9)return null;
    function normalize(p){if(p){p.x=(p.x-x)/w;p.y=(p.y-y)/h;}}
    v.nodes.forEach(function(n){normalize(n);normalize(n.incoming);normalize(n.outgoing);});
    return {sx:o.sx+x*o.sw,sy:o.sy+y*o.sh,sw:w*o.sw,sh:h*o.sh,vector:JSON.stringify(v),closed:v.closed};
}
