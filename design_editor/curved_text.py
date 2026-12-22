"""Render live, shaped text along a circular-arc baseline in Qt Quick."""
import bisect
import json
import math

from functools import lru_cache
from PySide6.QtCore import QObject, Slot, Qt
from PySide6.QtGui import QFont, QPainterPath, QTextLayout, QTextOption, QTransform

from .render_helpers import arc_points, arc_tangent_deg


class CurvedTextLayout(QObject):
    @Slot(str,result=str)
    def geometry(self,payload):
        return self._geometry(payload)

    @staticmethod
    @lru_cache(maxsize=96)
    def _geometry(payload):
        d=json.loads(payload)
        path=CurvedTextLayout.build(d)
        bounds=path.boundingRect()
        if not path.isEmpty() and d['stroke']:
            pad=d['stroke']/2
            bounds=bounds.adjusted(-pad,-pad,pad,pad)
        steps=[]
        i=0
        while i<path.elementCount():
            e=path.elementAt(i)
            if e.type==QPainterPath.ElementType.CurveToElement:
                points=[path.elementAt(i+j) for j in range(3)]
                steps.append('C'+' '.join(f'{p.x:.4f} {p.y:.4f}' for p in points));i+=3
            else:
                letter='M' if e.type==QPainterPath.ElementType.MoveToElement else 'L'
                steps.append(f'{letter}{e.x:.4f} {e.y:.4f}');i+=1
        return json.dumps(dict(path=' '.join(steps),box=[bounds.x(),bounds.y(),bounds.width(),bounds.height()]))

    @staticmethod
    def build(d):
        path=QPainterPath()
        width=max(1,d['width']);bend=d['bend']
        font=QFont(d['family']);font.setPixelSize(max(1,round(d['fontSize'])))
        font.setWeight(QFont.Weight(max(100,min(900,round(d['weight']/100)*100))))
        font.setItalic(d['italic'])
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,d.get('tracking',0))
        baseline=d['baseline']
        leading=max(1,d['leading'])
        for block in d['text'].split('\n'):
            layout=QTextLayout(block,font)
            option=QTextOption()
            option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if d['wrap'] else QTextOption.WrapMode.NoWrap)
            layout.setTextOption(option)
            layout.beginLayout()
            lines=[]
            while (line:=layout.createLine()).isValid():
                line.setLineWidth(width)
                lines.append(line)
            layout.endLayout()
            for line in lines:
                # Center the actual shaped run on the apex, not the text frame.
                span=max(1,line.naturalTextWidth())
                slack=max(0,d.get('frameWidth',width)-span)
                origin=d['x']+(slack/2 if d['align']=='Center' else slack if d['align']=='Right' else 0)
                # B1 (Step 27): circular arc through the line ends with
                # sagitta = bend (drag feel unchanged: bend is still the
                # apex height); glyph rotation follows the circle tangent.
                samples=arc_points(span,bend,128)
                lengths=[0.]
                for a,b in zip(samples,samples[1:]):lengths.append(lengths[-1]+math.dist(a,b))
                align=(lengths[-1]-span)/2
                for run in line.glyphRuns():
                    raw=run.rawFont();indices=run.glyphIndexes();positions=run.positions()
                    advances=raw.advancesForGlyphIndexes(indices)
                    for glyph,pos,step in zip(indices,positions,advances):
                        half=step.x()/2
                        dist=align+pos.x()+half
                        n=max(0,min(127,bisect.bisect_right(lengths,dist)-1))
                        k=(dist-lengths[n])/(lengths[n+1]-lengths[n])
                        ax,ay=samples[n];bx,by=samples[n+1]
                        t=(n+max(0,min(1,k)))/128
                        angle=arc_tangent_deg(span,bend,t)
                        transform=QTransform()
                        transform.translate(origin+ax+k*(bx-ax),baseline+ay+k*(by-ay))
                        transform.rotate(angle)
                        transform.translate(-half,pos.y()-line.ascent())
                        path.addPath(transform.map(raw.pathForGlyph(glyph)))
                baseline+=leading
            if not lines:baseline+=leading
        path.setFillRule(Qt.FillRule.WindingFill)
        return path
