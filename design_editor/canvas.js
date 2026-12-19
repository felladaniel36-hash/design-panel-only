.pragma library

function screen(width, height, mode, contentHeight, frameWidth, frameHeight) {
    var w0=frameWidth||(mode==="Mobile app"?390:1440), mobile=w0<600;
    var base=frameHeight||(mobile?844:810), ratio=w0/base;
    var w = Math.max(0, Math.min(width - 24, (height - 91) * ratio));
    return { x: Math.floor((width - w) / 2), y: 62, w: w, h: w / ratio * ((contentHeight || base) / base), fold: w / ratio, mobile: mobile };
}

// Adapted from the reference workspace's grid-spacing-system tokens.css.
function grid(mobile, contentHeight, frameWidth) {
    var w = frameWidth || (mobile ? 390 : 1440), h = contentHeight || (mobile ? 844 : 810);
    var unit = 4, cols = w<600?4:w<1024?8:12;
    var gutter = clamp(12 + 0.015 * w, 16, 32);
    var inset = Math.max(gutter, (w - 1280) / 2);
    var pad = Math.ceil(gutter / unit) * unit;
    var bottom = Math.floor((h - pad) / unit) * unit;
    var track = (w - 2 * inset - (cols - 1) * gutter) / cols;
    var x = [], y = [];
    for (var i = 0; i < cols; i++) {
        var left = inset + i * (track + gutter);
        x.push(left / w, (left + track) / w);
    }
    for (var j = pad; j <= bottom; j += unit) y.push(j / h);
    return { w: w, h: h, unit: unit, cols: cols, gutter: gutter, x: x, y: y };
}

function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }

function nearest(value, guides) {
    var result = guides[0];
    for (var i = 1; i < guides.length; i++)
        if (Math.abs(value - guides[i]) < Math.abs(value - result)) result = guides[i];
    return result;
}

function span(start, end, guides) {
    var a = nearest(start, guides), b = nearest(end, guides);
    if (a === b) {
        var i = guides.indexOf(a), direction = end < start ? -1 : 1;
        b = guides[i + direction] !== undefined ? guides[i + direction] : guides[i - direction];
    }
    return [Math.min(a, b), Math.abs(a - b)];
}

function place(value, size, guides) {
    var low = guides[0], high = guides[guides.length - 1];
    var a = clamp(nearest(value, guides), low, high - size);
    var b = clamp(nearest(value + size, guides) - size, low, high - size);
    return Math.abs(a - value) <= Math.abs(b - value) ? a : b;
}

// Match start, center or end to the closest guide within screen tolerance.
function smartSnap(origin,size,targets,tolerance) {
    var best={delta:0, guide:-1}, distance=tolerance;
    for(var i=0;i<targets.length;i++)for(var j=0;j<3;j++){
        var delta=targets[i]-(origin+size*j/2);
        if(Math.abs(delta)<=distance){distance=Math.abs(delta);best={delta:delta,guide:targets[i]};}
    }
    return best;
}
