"""Google Material Symbols SVG normalization and Google Fonts request helpers."""
from functools import lru_cache
from math import ceil
from urllib.parse import urlencode, urlsplit
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET

ASSETS=Path(__file__).with_name('assets')
SYMBOL_NAME=re.compile(r'[a-z0-9]+(?:_[a-z0-9]+)*\Z')
SYMBOL_ROOT='https://raw.githubusercontent.com/google/material-design-icons/master/symbols/web/'
FONT_CSS='https://fonts.googleapis.com/css2'


@lru_cache(maxsize=1)
def template_symbols():
    return json.loads((ASSETS/'material-template-symbols.json').read_text(encoding='utf-8'))


@lru_cache(maxsize=1)
def font_catalog():
    return json.loads((ASSETS/'google-fonts-index.json').read_text(encoding='utf-8'))


def symbol_url(name):
    if not SYMBOL_NAME.fullmatch(name): raise ValueError('Invalid symbol name')
    return f'https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsoutlined/{name}/default/24px.svg'


def symbol_source_url(name):
    if not SYMBOL_NAME.fullmatch(name):raise ValueError('Invalid symbol name')
    return f'{SYMBOL_ROOT}{name}/materialsymbolsoutlined/{name}_24px.svg'


def normalize_symbol(svg):
    from svgpathtools import Arc, CubicBezier, QuadraticBezier, parse_path
    if len(svg)>32000 or '<!' in svg: raise ValueError('Invalid symbol SVG')
    root=ET.fromstring(svg)
    viewbox=[float(v) for v in re.split(r'[\s,]+',root.get('viewBox','0 0 '+root.get('width','24')+' '+root.get('height','24')).strip())]
    if len(viewbox)!=4 or min(viewbox[2:])<=0:raise ValueError('Invalid symbol bounds')
    x,y,w,h=viewbox
    def xy(z):return f'{(z.real-x)*24/w:.5f} {(z.imag-y)*24/h:.5f}'
    def local_name(el):return el.tag.rsplit('}',1)[-1]
    commands=[]
    for child in root:
        if local_name(child)!='path' or child.get('transform') or len(child):raise ValueError('Expected simple Google symbol paths')
        for sub in parse_path(child.get('d','')).continuous_subpaths():
            if not sub:continue
            commands.append('M'+xy(sub.start))
            for part in sub:
                if isinstance(part,Arc):
                    commands.extend('C'+xy(c.control1)+' '+xy(c.control2)+' '+xy(c.end) for c in part.as_cubic_curves(max(1,ceil(abs(part.delta)/45))))
                elif isinstance(part,CubicBezier): commands.append('C'+xy(part.control1)+' '+xy(part.control2)+' '+xy(part.end))
                elif isinstance(part,QuadraticBezier): commands.append('Q'+xy(part.control)+' '+xy(part.end))
                else:commands.append('L'+xy(part.end))
            if sub.isclosed():commands.append('Z')
    if not commands:raise ValueError('Empty symbol')
    # A single filled compound path preserves counters/holes in the source glyph.
    return '<path fill="currentColor" d="'+' '.join(commands)+'"/>'


def font_css_url(family, weight=None, italic=False):
    if family not in font_catalog(): raise ValueError('Unknown Google Font family')
    args=family
    if weight is not None:
        if italic:args+=f':ital,wght@1,{int(weight)}'
        else:args+=f':wght@{int(weight)}'
    return FONT_CSS+'?'+urlencode({'family':args,'display':'swap'})


def font_variant(family, weight, italic):
    values=font_catalog().get(family,[])
    if not values:raise ValueError('Unknown Google Font family')
    styles=[(int(v.rstrip('i')),v.endswith('i')) for v in values]
    return min(styles,key=lambda s:(s[1]!=italic,abs(s[0]-weight)))


def ttf_url(css):
    for candidate in re.findall(r'url\(([^)]+)\)',css):
        url=candidate.strip(' \t\'"')
        host=urlsplit(url)
        if host.scheme=='https' and host.netloc=='fonts.gstatic.com' and host.path.lower().endswith(('.ttf','.otf')):
            return url
    raise ValueError('Google Fonts did not return a desktop font file')
