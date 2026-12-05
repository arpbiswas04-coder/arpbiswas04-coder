"""OBSIDIAN / VOLT motion primitives. No transform-box or runtime dependencies."""
import datetime as dt
import re
import xml.etree.ElementTree as ET
NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS);ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
def tag(name):return '{'+NS+'}'+name

def effect(node,name,delay=0,duration=None):
    node.set('class',(node.get('class','')+' '+name).strip())
    node.set('style',node.get('style','')+f';--delay:{delay}s'+(f';--duration:{duration}s' if duration else ''))
    return node

def particle(parent,path,duration=12,delay=0,color='#CCFF00'):
    n=ET.SubElement(parent,tag('circle'),{'r':'1.7','fill':color,'opacity':'0','class':'particle','aria-hidden':'true'})
    ET.SubElement(n,tag('animate'),{'attributeName':'opacity','values':'0;.65;.65;0','keyTimes':'0;.1;.9;1','dur':f'{duration}s','begin':f'{delay}s','repeatCount':'indefinite'})
    ET.SubElement(n,tag('animateMotion'),{'path':path,'dur':f'{duration}s','begin':f'{delay}s','repeatCount':'indefinite','calcMode':'paced'})
    return n

CSS='''
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
@keyframes light{0%,100%{stroke-opacity:.2}50%{stroke-opacity:.8}}
@keyframes orbit{to{transform:rotate(360deg)}}
@keyframes enter{from{opacity:0}to{opacity:1}}
@keyframes construct{from{transform:scaleY(.01)}to{transform:scaleY(1)}}
@keyframes draw{from{stroke-dasharray:0 var(--length,1000)}}
@keyframes mask{from{width:0}to{width:var(--width)}}
@keyframes ambient{0%,100%{stop-opacity:.035}50%{stop-opacity:.10}}
@keyframes role{0%,20%{opacity:1}22%,100%{opacity:0}}
@keyframes decode{0%,1%{opacity:.7}4%,100%{opacity:0}}
@keyframes perimeter{to{stroke-dashoffset:-1400}}
.pulse{animation:pulse var(--duration,4s) ease-in-out var(--delay,0s) infinite}
.light{animation:light var(--duration,5s) ease-in-out var(--delay,0s) infinite}
.orbit{transform-origin:716px 198px;animation:orbit var(--duration,16s) linear infinite}
.reverse{animation-direction:reverse}
.enter{animation:enter 1.6s cubic-bezier(.16,1,.3,1) var(--delay,0s) backwards}
.build{transform-origin:0px var(--base);animation:construct 1.2s cubic-bezier(.16,1,.3,1) var(--delay,0s) backwards}
.draw{animation:draw var(--duration,2.4s) ease-out var(--delay,0s) backwards}
.mask{animation:mask 1.4s cubic-bezier(.16,1,.3,1) var(--delay,0s) backwards}
.ambient{animation:ambient 16s ease-in-out infinite}
.role{animation:role 16s linear var(--delay,0s) infinite}
.decode{animation:decode 16s linear var(--delay,0s) infinite}
.perimeter{animation:perimeter 9s linear var(--delay,0s) infinite}
@media(prefers-reduced-motion:reduce){*{animation:none!important}.particle,.decode{display:none!important}}
'''

def masked(node,defs,ident,width=900,delay=0):
    clip=ET.SubElement(defs,tag('clipPath'),{'id':ident})
    box=ET.SubElement(clip,tag('rect'),{'width':str(width),'height':'1000','x':node.get('x','0'),'y':'0'})
    effect(box,'mask',delay);box.set('style',box.get('style')+f';--width:{width}px')
    node.set('clip-path',f'url(#{ident})')

def animate_svg(source,kind):
    root=ET.fromstring(source);root.set('data-asset',kind)
    defs=root.find(tag('defs'));ET.SubElement(defs,tag('style')).text=CSS
    body=next(n for n in root if n.tag==tag('g'));nodes=list(body.iter())
    width,height=map(float,root.get('viewBox').split()[2:])
    for gradient in defs.findall('.//'+tag('radialGradient')):
        effect(gradient.find(tag('stop')),'ambient')
    if kind=='identity':
        for i,n in enumerate(n for n in nodes if 'orbit' in n.get('class','')):
            effect(n,'reverse' if i%2 else 'light',-i,12+i*4)
        for n in nodes:
            if n.tag==tag('text') and n.text in ('ARPAN','BISWAS'):masked(n,defs,'name-'+n.text,540,0 if n.text=='ARPAN' else .25)
            if n.get('class')=='status':effect(n,'pulse',0,2.8)
        role=next(n for n in nodes if n.tag==tag('text') and n.text=='AI / ML Developer')
        for i,label in enumerate(['AI / ML Developer','Generative AI','Agentic Systems','Full-Stack Developer']):
            n=role if i==0 else ET.SubElement(body,tag('text'),dict(role.attrib))
            n.text=label;n.set('opacity','1' if i==0 else '0');n.set('style','');effect(n,'role',-16+i*4)
            scramble=ET.SubElement(body,tag('text'),dict(n.attrib));scramble.text=''.join(c if j%3==0 else '/' if c!=' ' else ' ' for j,c in enumerate(label));scramble.set('class','decode');scramble.set('opacity','0');scramble.set('aria-hidden','true')
            scramble.set('style',f'--delay:{-16+i*4-.45}s')
        particle(body,'M557 159H579V198H603',10,2)
    elif kind=='city':
        buildings=[n for n in nodes if n.get('data-building')=='true']
        dates=[dt.date.fromisoformat(n.get('data-date')) for n in buildings]
        start=min(dates) if dates else None;span=max(1,(max(dates)-start).days) if dates else 1
        for i,n in enumerate(buildings):
            effect(n,'build',(dates[i]-start).days/span*1.6);n.set('style',n.get('style')+f';--base:{n.get("data-base")}px')
            roof=list(n)[-1];effect(roof,'light',-i*.43,3+i%5)
            roof.set('data-roof','true')
            point=re.match(r'M([\d.]+),([\d.]+)',roof.get('d',''))
            count=int(n.find(tag('title')).text.split(':')[1].split()[0])
            if point and count>=5:
                x,y=map(float,point.groups())
                for row in range(min(3,count//5)):
                    lamp=ET.SubElement(n,tag('path'),{'d':f'M{x-3},{y+10+row*6}l3.5,1','stroke':'#E5FF7A','stroke-width':'1','opacity':'.55'})
                    effect(lamp,'pulse',-i*.7-row*.4,3+i%5)
        if buildings:
            peak=max(buildings,key=lambda n:int(n.find(tag('title')).text.split(':')[1].split()[0]))
            roof=next(n for n in peak if n.get('data-roof'))
            match=re.match(r'M([\d.]+),([\d.]+)',roof.get('d'))
            if match:
                x,y=match.groups();n=ET.SubElement(peak,tag('circle'),{'cx':x,'cy':y,'r':'3','fill':'#E5FF7A'});effect(n,'pulse',0,3)
        grounds=[n for n in nodes if n.tag==tag('path') and n.get('stroke-width')=='.5']
        for i,n in enumerate(grounds):
            if i%23==0:effect(n,'light',-i*.11,7)
        # Local paths follow actual foundation edges, never a broad reflection plane.
        for n in grounds[::max(1,len(grounds)//5)]:particle(body,n.get('d'),12,2)
    elif kind=='telemetry':
        for i,n in enumerate(n for n in nodes if n.tag==tag('text') and n.get('font-size')=='52'):
            masked(n,defs,'number-'+str(i),180,i*.16)
        for n in nodes:
            if n.tag==tag('g') and n.get('stroke'):effect(n,'light',-1.4)
    elif kind.startswith('project-'):
        delay=int(kind[-1])*.16
        for i,n in enumerate(nodes):
            if n.tag==tag('circle') and n.get('stroke-dasharray'):
                effect(n,'draw',delay+i*.005,2);n.set('style',n.get('style')+';--length:'+n.get('stroke-dasharray').split()[1])
            if n.get('class')=='language-bar':
                effect(n,'draw',delay+.5,2);n.set('style',n.get('style')+';--length:100')
            if n.tag==tag('text'):effect(n,'enter',delay+float(n.get('y'))*.001)
        border=ET.SubElement(body,tag('rect'),{'x':'2','y':'2','width':str(width-4),'height':str(height-4),'rx':'8','fill':'none','stroke':'#CCFF00','stroke-opacity':'.45','stroke-dasharray':'32 1368','pathLength':'1400','stroke-width':'1'})
        effect(border,'perimeter',-delay*10)
    elif kind=='activity':
        for n in nodes:
            if n.tag==tag('path') and n.get('stroke')=='#CCFF00' and n.get('stroke-width')=='1.8':
                n.set('pathLength','1000');n.set('stroke-dasharray','1000 1000');effect(n,'draw',0,3);particle(body,n.get('d'),18,3)
            if n.tag==tag('path') and n.get('fill')=='url(#area)':effect(n,'enter',.2)
            if n.tag==tag('circle') and n.get('fill')=='#E5FF7A':effect(n,'pulse',0,3)
            if n.tag==tag('path') and n.get('stroke-dasharray')=='3 6':effect(n,'light',-2,6)
        particle(body,'M48 268L868 268L868 122L48 122Z',16,4)
    elif kind=='connect':
        for n in nodes:
            if n.get('class')=='cursor':effect(n,'pulse',0,2.8)
        particle(body,'M32 263H868',10)
    elif kind.startswith('contact-'):
        for n in nodes:
            if n.tag==tag('g') and n.get('stroke'):effect(n,'light',-2)
    result=ET.tostring(root,encoding='unicode')
    ids=[n.get('id') for n in root.iter() if n.get('id')]
    for old in sorted(ids,key=len,reverse=True):
        new=kind+'-'+old
        result=result.replace('id="'+old+'"','id="'+new+'"').replace('url(#'+old+')','url(#'+new+')').replace('href="#'+old+'"','href="#'+new+'"')
    validate(result);return result

def validate(source):
    root=ET.fromstring(source);ids=[n.get('id') for n in root.iter() if n.get('id')]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate SVG IDs')
    for ref in re.findall(r'url\(#([^)]*)\)|href="#([^"]*)"',source):
        if next(x for x in ref if x) not in ids:raise ValueError('Unresolved SVG reference')
    if any(n.tag in (tag('script'),tag('foreignObject')) for n in root.iter()):raise ValueError('Unsafe SVG content')
