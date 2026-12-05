"""Outline bundled OFL fonts; reuse glyph paths inside each SVG."""
from pathlib import Path
from functools import lru_cache
import xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from motion import tag
ROOT=Path(__file__).resolve().parents[1]
@lru_cache(maxsize=12)
def face(family,weight):
    font=TTFont(ROOT/'vendor/fonts'/f'{family}.ttf')
    return font,font.getGlyphSet(location={'wght':weight}),font.getBestCmap()

def outline(source):
    root=ET.fromstring(source);defs=root.find(tag('defs'));cache={}
    prefix=root.get('data-asset','asset')
    width,height=map(float,root.get('viewBox').split()[2:])
    for parent in list(root.iter()):
        for node in list(parent):
            if node.tag!=tag('text'):continue
            label=node.text or '';size=float(node.get('font-size','16'));weight=int(node.get('font-weight','400'))
            family=node.get('data-font') or ('SpaceGrotesk' if size>=24 else 'JetBrainsMono' if size<=13 else 'Manrope')
            font,glyphs,cmap=face(family,weight);scale=size/font['head'].unitsPerEm
            glyphnames=[cmap.get(ord(c)) for c in label]
            # Uncovered characters retain escaped, accessible system-font text.
            if any(n is None for n in glyphnames):continue
            spacing=float(node.get('letter-spacing','0'))
            advance=sum(glyphs[n].width*scale+spacing for n in glyphnames)-spacing if glyphnames else 0
            x=float(node.get('x','0'));y=float(node.get('y','0'));anchor=node.get('text-anchor')
            x-=advance if anchor=='end' else advance/2 if anchor=='middle' else 0
            group=ET.Element(tag('g'),{k:v for k,v in node.attrib.items() if k not in ('x','y','font-size','font-weight','text-anchor')})
            group.set('data-text',label);group.set('aria-label',label);group.set('data-font',family)
            ET.SubElement(group,tag('title')).text=label
            for name in glyphnames:
                key=(family,weight,name)
                if key not in cache:
                    pen=SVGPathPen(glyphs,ntos=lambda v:format(v,'.2f').rstrip('0').rstrip('.'))
                    glyphs[name].draw(pen);ident=f'{prefix}-glyph-{len(cache)}';cache[key]=ident
                    ET.SubElement(defs,tag('path'),{'id':ident,'d':pen.getCommands()})
                pen=BoundsPen(glyphs);glyphs[name].draw(pen)
                if pen.bounds:
                    x0,y0,x1,y1=pen.bounds
                    if x+x0*scale < -.5 or x+x1*scale>width+.5 or y-y1*scale<-.5 or y-y0*scale>height+.5:
                        raise ValueError('Outlined text outside canvas: '+label)
                ET.SubElement(group,tag('use'),{'href':'#'+cache[key],'transform':f'translate({x:.3f} {y:.3f}) scale({scale:.6f} {-scale:.6f})'})
                x+=glyphs[name].width*scale+spacing
            parent.insert(list(parent).index(node),group);parent.remove(node)
    result=ET.tostring(root,encoding='unicode')
    from motion import validate
    validate(result)
    return result
