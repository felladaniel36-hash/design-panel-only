.pragma library
function box(x,y,endX,endY,w,h,center,square){
    var dx=endX-x,dy=endY-y;
    if(square){var edge=Math.max(Math.abs(dx)*w,Math.abs(dy)*h);dx=(dx<0?-1:1)*edge/w;dy=(dy<0?-1:1)*edge/h;}
    return {sx:center?x-Math.abs(dx):x+Math.min(0,dx),sy:center?y-Math.abs(dy):y+Math.min(0,dy),sw:Math.max(.001,Math.abs(dx)*(center?2:1)),sh:Math.max(.001,Math.abs(dy)*(center?2:1))};
}
function distance(p,a,b){var dx=b[0]-a[0],dy=b[1]-a[1],d=dx*dx+dy*dy,t=d?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/d)):0;return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);}
function simplify(points,epsilon){if(points.length<3)return points;var iMax=0,max=0;for(var i=1;i<points.length-1;i++){var d=distance(points[i],points[0],points[points.length-1]);if(d>max){max=d;iMax=i;}}return max>epsilon?simplify(points.slice(0,iMax+1),epsilon).slice(0,-1).concat(simplify(points.slice(iMax),epsilon)):[points[0],points[points.length-1]];}
function path(points,closed){
    var xs=points.map(function(p){return p[0]}),ys=points.map(function(p){return p[1]});
    var x=Math.min.apply(null,xs),y=Math.min.apply(null,ys), w=Math.max(.001,Math.max.apply(null,xs)-x),h=Math.max(.001,Math.max.apply(null,ys)-y);
    return {sx:x,sy:y,sw:w,sh:h,closed:closed,points:JSON.stringify(points.map(function(p){return [(p[0]-x)/w,(p[1]-y)/h,(p[2]||0)/w,(p[3]||0)/h]}))};
}
function rectPolygon(b){return [[b.sx,b.sy],[b.sx+b.sw,b.sy],[b.sx+b.sw,b.sy+b.sh],[b.sx,b.sy+b.sh]];}
function orientation(a,b,p){return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);}
function onEdge(a,b,p){return Math.abs(orientation(a,b,p))<1e-9&&p[0]>=Math.min(a[0],b[0])-1e-9&&p[0]<=Math.max(a[0],b[0])+1e-9&&p[1]>=Math.min(a[1],b[1])-1e-9&&p[1]<=Math.max(a[1],b[1])+1e-9;}
function contains(poly,p){
    var inside=false;
    for(var i=0,j=poly.length-1;i<poly.length;j=i++){
        var a=poly[j],b=poly[i];if(onEdge(a,b,p))return true;
        if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside;
    }
    return inside;
}
function polygonPick(area,object,touch){
    function edgesCross(a,b,c,d){var p=orientation(a,b,c),q=orientation(a,b,d),r=orientation(c,d,a),s=orientation(c,d,b);return p*q < -1e-20 && r*s < -1e-20;}
    var enclosed=object.every(function(p){return contains(area,p)});
    for(var i=0;i<area.length;i++)for(var j=0;j<object.length;j++){
        var a=area[i], b=area[(i+1)%area.length], c=object[j], d=object[(j+1)%object.length];
        if(edgesCross(a,b,c,d))return !!touch;
        if(touch&&(onEdge(a,b,c)||onEdge(a,b,d)||onEdge(c,d,a)||onEdge(c,d,b)))return true;
    }
    return enclosed||!!touch&&(object.some(function(p){return contains(area,p)})||area.some(function(p){return contains(object,p)}));
}
function arrange(boxes,action){
    if(!boxes.length)return [];
    var h=['left','center','right','gap-x'].includes(action), start=h?'l':'t', end=h?'r':'b';
    var low=Math.min.apply(null,boxes.map(function(b){return b[start]})), high=Math.max.apply(null,boxes.map(function(b){return b[end]}));
    if(action.indexOf('gap-')===0){
        var sorted=boxes.slice().sort(function(a,b){return a[start]-b[start]}),used=sorted.reduce(function(s,b){return s+b[end]-b[start]},0);
        if(sorted.length<3||high-low<used)return [];
        var gap=(high-low-used)/(sorted.length-1),cursor=low;
        return sorted.map(function(b){var delta=cursor-b[start];cursor+=b[end]-b[start]+gap;return {id:b.id,dx:h?delta:0,dy:h?0:delta}});
    }
    return boxes.map(function(b){
        var d=action==='left'||action==='top'?low-b[start]:action==='right'||action==='bottom'?high-b[end]:(low+high-b[start]-b[end])/2;
        return {id:b.id,dx:h?d:0,dy:h?0:d};
    });
}
