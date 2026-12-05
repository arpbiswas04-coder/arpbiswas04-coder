"""Self-hosted GitHub dashboard. Credentials never persisted; bundled OFL typography."""
import base64
from motion import animate_svg
from typography import outline
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
P = dict(bg='#030014', secondary='#0D0A20', card='#141024', emerald='#CCFF00', cyan='#CCFF00', purple='#9693A8', gold='#E5FF7A', blue='#C2C0CC', text='#F4F4F8', muted='#9693A8', border='#242035')
BOUNDS = []

def esc(value):
    return html.escape(str(value), quote=True)

def text(x, y, value, size=16, color=None, weight=400, anchor='start'):
    # Conservative glyph-width estimate, also used by wrapping and validation.
    width = sum(1 if ord(c) > 127 else .62 for c in str(value)) * size
    left = x - (width if anchor == 'end' else width / 2 if anchor == 'middle' else 0)
    BOUNDS.append((left, y-size, left+width, y+size*.25, str(value)))
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color or P["muted"]}" font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'

def rect(x, y, w, h, fill=None, stroke=None, rx=8):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill or P["card"]}" stroke="{stroke or P["border"]}"/>'

def wrap(value, width, size, max_lines):
    limit = max(1, int(width/(size*.68)))
    import textwrap
    lines = textwrap.wrap(str(value), width=limit, break_long_words=True, break_on_hyphens=True)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:-1].rstrip(' .,;') + '…'
    return lines

def multiline(x, y, value, width, size, max_lines, color=None, weight=400):
    return ''.join(text(x, y+i*size*1.45, line, size, color, weight) for i, line in enumerate(wrap(value, width, size, max_lines)))

def icon(kind, x, y, color, scale=1):
    paths = {
        'repo': '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 3v18M12 8h4M12 12h4"/>',
        'star': '<path d="m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z"/>',
        'fork': '<circle cx="6" cy="4" r="2"/><circle cx="18" cy="4" r="2"/><circle cx="12" cy="20" r="2"/><path d="M6 6v3q0 4 6 4t6-4V6M12 13v5"/>',
        'commit': '<circle cx="12" cy="12" r="5"/><path d="M2 12h5m10 0h5"/>',
        'people': '<circle cx="9" cy="7" r="4"/><path d="M2 22v-4a7 7 0 0 1 14 0v4M17 4a4 4 0 0 1 0 8m2 3q4 1 3 7"/>',
    }
    return f'<g transform="translate({x} {y}) scale({scale})" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{paths[kind]}</g>'

def badge(x, y, label):
    w = len(label)*7+24
    return rect(x,y,w,27,P['secondary'],rx=8)+text(x+12,y+18,label,11,P['cyan']), w

def svg(name, height, body, width=900):
    for left, top, right, bottom, label in BOUNDS:
        if left < 0 or top < 0 or right > width or bottom > height:
            raise ValueError(f'Text outside {name}: {label}')
    BOUNDS.clear()
    defs = '''<defs>
    <linearGradient id="bg" x2="1" y2="1"><stop stop-color="#141024"/><stop offset=".6" stop-color="#0D0A20"/><stop offset="1" stop-color="#030014"/></linearGradient>
    <radialGradient id="light"><stop stop-color="#CCFF00" stop-opacity=".055"/><stop offset="1" stop-color="#CCFF00" stop-opacity="0"/></radialGradient>
    <radialGradient id="violet"><stop stop-color="#66637B" stop-opacity=".055"/><stop offset="1" stop-color="#66637B" stop-opacity="0"/></radialGradient>
    <linearGradient id="area" x2="0" y2="1"><stop stop-color="#CCFF00" stop-opacity=".28"/><stop offset="1" stop-color="#CCFF00" stop-opacity="0"/></linearGradient>
    <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="#CCFF00" stroke-opacity=".045"/></pattern>
    <clipPath id="frame"><rect x="1" y="1" width="898" height="HEIGHT" rx="10"/></clipPath>
    </defs>'''.replace('HEIGHT',str(height-2))
    result = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="900" height="{height}" viewBox="0 0 900 {height}" role="img" aria-label="{esc(name)}" font-family="Segoe UI,Arial,sans-serif"><title>{esc(name)}</title>{defs}'
    result += rect(1,1,898,height-2,'url(#bg)',rx=10)
    result += f'<g clip-path="url(#frame)"><ellipse cx="180" cy="0" rx="500" ry="240" fill="url(#light)"/><ellipse cx="850" cy="{height}" rx="350" ry="220" fill="url(#violet)"/>{body}</g></svg>'
    if width != 900:
        result=result.replace('width="900"',f'width="{width}"').replace(f'viewBox="0 0 900 {height}"',f'viewBox="0 0 {width} {height}"').replace('width="898"',f'width="{width-2}"')
    ET.fromstring(result)
    return result

def credential():
    if os.getenv('GITHUB_TOKEN'):
        return os.environ['GITHUB_TOKEN']
    gh = shutil.which('gh')
    if not gh:
        candidate = Path(os.environ.get('ProgramFiles','C:/Program Files'))/'GitHub CLI/gh.exe'
        gh = str(candidate) if candidate.exists() else None
    if gh:
        result = subprocess.run([gh,'auth','token'],capture_output=True,text=True,encoding='utf-8')
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    raise RuntimeError('Set GITHUB_TOKEN or sign in using the existing GitHub CLI session.')

def request(url, token=None, data=None, binary=False):
    headers = {'User-Agent':'profile-dashboard','Accept':'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer '+token
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url,data=json.dumps(data).encode('utf-8') if data is not None else None,headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=45) as response:
            raw = response.read()
            if binary:
                mime = response.headers.get_content_type()
                if mime not in ('image/png','image/jpeg','image/webp'):
                    raise RuntimeError('Avatar returned an unsupported image type.')
                return 'data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')
            return json.loads(raw.decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'GitHub request failed (HTTP {exc.code}); existing dashboard preserved.') from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        raise RuntimeError('Network or invalid API response; existing dashboard preserved.') from None

def fetch(user, config):
    token = credential()
    query = '''query($login:String!){user(login:$login){name avatarUrl followers{totalCount} repositories(privacy:PUBLIC,ownerAffiliations:OWNER){totalCount} contributionsCollection{startedAt endedAt totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}'''
    response = request('https://api.github.com/graphql',token,{'query':query,'variables':{'login':user}})
    if response.get('errors') or not response.get('data',{}).get('user'):
        raise RuntimeError('GitHub GraphQL failed; existing dashboard preserved.')
    profile = response['data']['user']
    repos = []
    page = 1
    while True:
        batch = request(f'https://api.github.com/users/{urllib.parse.quote(user)}/repos?type=owner&per_page=100&page={page}',token)
        if not isinstance(batch,list):
            raise RuntimeError('Invalid repository response.')
        repos.extend(r for r in batch if not r.get('private',True))
        if len(batch)<100:
            break
        page += 1
    eligible=eligible_repositories(repos,user)
    languages={r['name']:request(r['languages_url'],token) for r in eligible}
    aggregate_languages(languages)  # Validate every response before rendering or publication.
    avatar=request(profile['avatarUrl'],binary=True)
    return profile,repos,eligible,languages,avatar

def eligible_repositories(repos,user):
    return sorted((r for r in repos if not r.get('private',True) and not r.get('fork',True)
                   and r.get('owner',{}).get('login','').lower()==user.lower()
                   and r['name'].lower()!=user.lower()),key=lambda r:r['name'].lower())

def aggregate_languages(languages):
    totals={}
    for values in languages.values():
        if not isinstance(values,dict):raise ValueError('Invalid language response')
        for language,count in values.items():
            if not isinstance(language,str) or type(count) is not int or count<0:
                raise ValueError('Invalid language byte count')
            if count:totals[language]=totals.get(language,0)+count
    return sorted(totals.items(),key=lambda item:(-item[1],item[0]))

def language_segments(languages):
    totals=aggregate_languages(languages)
    return totals[:6]+([('Other',sum(v for _,v in totals[6:]))] if len(totals)>6 else [])


def calendar(profile):
    cal = profile['contributionsCollection']['contributionCalendar']
    days = [d for w in cal['weeks'] for d in w['contributionDays']]
    if not days or any(not isinstance(d['contributionCount'],int) or d['contributionCount']<0 for d in days):
        raise ValueError('Empty or invalid contribution calendar.')
    dates = [dt.date.fromisoformat(d['date']) for d in days]
    if dates != sorted(set(dates)) or any((b-a).days!=1 for a,b in zip(dates,dates[1:])):
        raise ValueError('Contribution calendar must contain unique consecutive dates.')
    if sum(d['contributionCount'] for d in days)!=cal['totalContributions']:
        raise ValueError('Calendar total does not match daily contribution counts.')
    return cal,days

def identity(avatar, config, profile, repos):
    b='<path d="M0 0H900V440H0Z" fill="url(#grid)"/>'
    b+=text(32,33,'01 / DEVELOPER IDENTITY',12,P['muted'])+text(868,33,'OBSIDIAN / VOLT',12,P['emerald'],600,'end')
    b+='<path d="M32 50H868" stroke="#242035"/>'
    b+=text(28,150,'ARPAN',96,P['text'],700)+text(28,244,'BISWAS',96,P['emerald'],700)
    b+=text(34,284,'AI / ML Developer',23,P['text'],600)
    b+=text(34,313,'GENERATIVE AI / AGENTIC SYSTEMS / FULL-STACK',11)
    b+='<defs><clipPath id="avatar"><circle cx="716" cy="198" r="80"/></clipPath></defs>'
    b+=f'<image x="636" y="118" width="160" height="160" xlink:href="{esc(avatar)}" clip-path="url(#avatar)"/>'
    for r,dash,color in [(92,'100 24 5 70',P['emerald']),(111,'2 14',P['muted']),(126,'145 80',P['border'])]:
        b+=f'<circle class="orbit" data-center="716 198" cx="716" cy="198" r="{r}" fill="none" stroke="{color}" stroke-width="1" stroke-dasharray="{dash}"/>'
    b+='<path d="M557 159h22v39h24M824 284v35h24" fill="none" stroke="#35471A"/><circle class="status" cx="667" cy="350" r="3" fill="#CCFF00"/>'
    b+=text(680,354,'SYSTEM ONLINE',11,P['emerald'])
    b+='<path d="M32 375H868" stroke="#242035"/>'
    counts=[('CONTRIBUTIONS',profile['contributionsCollection']['contributionCalendar']['totalContributions']),('PUBLIC REPOS',profile['repositories']['totalCount']),('PUBLIC STARS',sum(r['stargazers_count'] for r in repos if not r['fork']))]
    for i,(label,value) in enumerate(counts):
        x=34+i*290
        b+=text(x,414,f'{value:03}',26,P['text'],600)+text(x+86,410,label,11)
    return svg('Arpan Biswas / AI and ML Developer',440,b)


def city(cal,days):
    total = cal['totalContributions']; active = sum(d['contributionCount']>0 for d in days)
    peak = max(days,key=lambda d:d['contributionCount']); maximum = max(1,peak['contributionCount'])
    b = text(28,32,'02 / VOLT CITY',11,P['emerald'],600)
    b += text(28,78,f'{total:,}',42,P['text'],700)+text(44+len(f'{total:,}')*25,76,'contributions',16)
    b += text(872,36,f'{days[0]["date"]} — {days[-1]["date"]}',13,anchor='end')
    b += text(872,64,f'{len(cal["weeks"])} weeks · {len(days)} calendar days',11,anchor='end')
    nweek = len(cal['weeks']); sx = min(14,700/max(1,nweek)); sy = sx*.30; dx=9; dy=dx*.30
    def project(week,weekday):
        return 98+week*sx-weekday*dx, 185+week*sy+weekday*dy
    cells=[]
    for wi,week in enumerate(cal['weeks']):
        for day in week['contributionDays']:
            dow=(dt.date.fromisoformat(day['date']).weekday()+1)%7
            cells.append((wi,dow,day))
    # Draw the entire ground first; then painter-order buildings from far to near.
    for wi,dow,day in cells:
        x,y=project(wi,dow)
        b += f'<path d="M{x},{y}l{sx},{sy} -{dx},{dy} -{sx},-{sy}Z" fill="#0D0A20" stroke="#242035" stroke-width=".5"/>'
    for wi,dow,day in sorted(cells,key=lambda c:(project(c[0],c[1])[1],c[0])):
        count=day['contributionCount']
        if not count:
            continue
        x,y=project(wi,dow); h=6+78*math.sqrt(count/maximum); width=sx*.82; depth=dx*.82; ys=sy*.82; yd=dy*.82
        level=min(3,int(count/maximum*3))
        top=['#35471A','#697F22','#A3C630','#CCFF00'][level]
        b += f'<g data-building="true" data-base="{y+ys+yd}" data-date="{day["date"]}"><title>{day["date"]}: {count} contributions</title><path d="M{x},{y}l{width+5},{ys+3} -{depth},{yd} -{width+5},-{ys+3}Z" fill="#000" opacity=".18"/>'
        b += f'<path d="M{x-depth},{y+yd}l{width},{ys}v{-h}l-{width},-{ys}Z" fill="#141024" stroke="#35471A" stroke-width=".4"/><path d="M{x+width-depth},{y+ys+yd}l{depth},-{yd}v{-h}l-{depth},{yd}Z" fill="#080619" stroke="#242035" stroke-width=".4"/>'
        b += f'<path d="M{x},{y-h}l{width},{ys} -{depth},{yd} -{width},-{ys}Z" fill="{top}" stroke="#E5FF7A" stroke-opacity=".35" stroke-width=".6"/></g>'
    seen=set()
    last_marker=-100
    for wi,dow,day in cells:
        date=dt.date.fromisoformat(day['date']); key=(date.year,date.month)
        if key not in seen:
            seen.add(key)
            x,y=project(wi,7.8)
            if x-last_marker > 28:
                b += text(x,y+19,date.strftime('%b'),12)
                last_marker=x
    b += '<path d="M28 428H872" stroke="#242035"/>'
    b += text(28,456,f'{active} active days',14,P['text'],600)
    b += text(250,456,f'Peak · {peak["date"]} / {peak["contributionCount"]} contributions',12)
    b += text(28,483,'One building per active day. Height follows contribution intensity.',11)
    b += text(688,483,'Low',10)
    for i,color in enumerate(['#0D0A20','#35471A','#697F22','#A3C630','#CCFF00']):
        b += rect(720+i*21,472,15,12,color,color,3)
    b += text(866,483,'High',10,anchor='end')
    return svg('Volt City / real contribution calendar',505,b)

def telemetry(profile,repos):
    metrics=[('PUBLIC STARS',sum(r['stargazers_count'] for r in repos if not r['fork']),'Non-fork repositories','star'),('COMMITS',profile['contributionsCollection']['totalCommitContributions'],'Calendar period','commit'),('REPOSITORIES',profile['repositories']['totalCount'],'Public repositories','repo'),('FOLLOWERS',profile['followers']['totalCount'],'GitHub community','people')]
    b=text(28,30,'03 / DEVELOPER TELEMETRY',12,P['muted'])
    for i,(label,value,caption,kind) in enumerate(metrics):
        x=20+i*220
        b+=rect(x,50,200,190,P['secondary'],rx=8)
        b+=text(x+16,76,f'SYS / 0{i+1}',10)+icon(kind,x+162,61,P['emerald'],.8)
        b+=text(x+16,145,f'{value:,}',52,P['text'],600)
        b+=text(x+16,183,label,12,P['emerald'])+text(x+16,214,caption,11)
        b+=f'<path d="M{x+16} 227h18" stroke="#CCFF00" stroke-width="2"/>'
    return svg('Developer telemetry / public GitHub statistics',258,b)


def language_intelligence(languages,analyzed_count):
    totals=aggregate_languages(languages);total=sum(v for _,v in totals)
    segments=language_segments(languages)
    colors=['#CCFF00','#B4CC65','#C2C0CC','#9693A8','#9C92C0','#7E8A9C','#85816E']
    b=text(28,32,'04 / LANGUAGE INTELLIGENCE',12,P['emerald'])
    b+=text(28,83,'Code composition.',38,P['text'],700)
    b+=text(28,114,'Programming language distribution across public repositories.',15)
    b+='<circle cx="218" cy="284" r="129" fill="none" stroke="#242035" stroke-width="1"/>'
    if total:
        circumference=2*math.pi*102;offset=0
        for i,(label,value) in enumerate(segments):
            fraction=value/total;y=164+i*37
            b+=f'<circle class="language-segment" cx="218" cy="284" r="102" fill="none" stroke="{colors[i]}" stroke-width="22" stroke-dasharray="{fraction*circumference} {circumference}" stroke-dashoffset="{-offset}" transform="rotate(-90 218 284)"><title>{esc(label)}: {value} bytes ({fraction:.4%})</title></circle>'
            offset+=fraction*circumference
            b+=f'<g class="language-legend" data-rank="{i}">'
            b+=text(400,y,f'{i+1:02}',11,P['muted'])+text(434,y,label,14,colors[i],600)+text(866,y,f'{fraction:.2%}',13,P['text'],400,'end')
            b+=f'<path class="language-bar" data-rank="{i}" d="M434 {y+12}h{430*fraction}" stroke="{colors[i]}" stroke-width="3" pathLength="100" stroke-dasharray="100 100"/></g>'
        name,value=totals[0]
        for i,line in enumerate(wrap(name,150,17,2)):
            b+=text(218,264+i*24,line,17,P['text'],600,'middle')
        b+=text(218,324,f'{value/total:.2%}',34,P['emerald'],700,'middle')
        b+=text(218,348,'OF LANGUAGE BYTES',10,anchor='middle')
    else:
        b+='<circle cx="218" cy="284" r="102" fill="none" stroke="#242035" stroke-width="22"/>'
        b+=text(218,281,'No language data',19,P['text'],600,'middle')
        b+=text(218,309,'0 reported bytes',12,anchor='middle')
        b+=text(400,254,'No language bytes reported.',21,P['text'],600)
        b+=text(400,286,'Empty repositories are included in the count.',13)
    b+='<path d="M28 437H872" stroke="#242035"/>'
    b+=text(28,463,f'GITHUB LANGUAGE API / {analyzed_count} REPOSITORIES ANALYZED',11)
    b+=text(872,463,f'{total:,} BYTES',11,P['emerald'],400,'end')
    b+=text(28,488,'Repository byte counts, not skill level, coding hours or proficiency.',12)
    return svg('Language Intelligence / public repository language bytes',510,b)


def activity(days):
    values=[d['contributionCount'] for d in days]; peak=max(values); active=sum(v>0 for v in values)
    b=text(28,32,'05 / ACTIVITY SIGNAL - HISTORICAL',11,P['emerald'],600)
    b+=text(28,66,f'{active} active days',22,P['text'],600)+text(872,64,f'{sum(values)/len(values):.2f} contributions / day',13,anchor='end')
    b+=rect(43,113,830,163,P['bg'],rx=2)
    left,right,top,bottom=48,868,122,268
    for fraction in (0,.5,1):
        y=bottom-(bottom-top)*fraction
        b+=f'<path d="M{left} {y}H{right}" stroke="#242035" stroke-opacity=".5" stroke-dasharray="3 6"/>'
        b+=text(35,y+4,f'{max(1,peak)*fraction:g}',12,anchor='end')
    points=[(left+i*(right-left)/max(1,len(values)-1),bottom-v/max(1,peak)*(bottom-top)) for i,v in enumerate(values)]
    path='M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in points)
    b+=f'<path d="{path} L{right},{bottom} L{left},{bottom}Z" fill="url(#area)"/><path d="{path}" fill="none" stroke="#CCFF00" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>'
    # Rounded joins keep the exact daily vertices; no spline overshoot or invented events.
    for point,day in zip(points,days):
        b+=f'<circle cx="{point[0]:.2f}" cy="{point[1]:.2f}" r="2" fill="#CCFF00" fill-opacity="0"><title>{day["date"]}: {day["contributionCount"]}</title></circle>'
    idx=values.index(peak); x,y=points[idx]
    b+=f'<circle cx="{x:.2f}" cy="{y:.2f}" r="6" fill="#E5FF7A" stroke="#030014" stroke-width="2"/>'
    b+=text(48,99,f'PEAK / {peak} contributions · {days[idx]["date"]}',11,P['gold'])
    previous=-100
    for i,day in enumerate(days):
        date=dt.date.fromisoformat(day['date']); x=points[i][0]
        if (i==0 or date.day==1) and x-previous>45 and x<847:
            b+=text(x,291,date.strftime('%b'),12)
            previous=x
    b+=text(48,321,f'{days[0]["date"]} — {days[-1]["date"]} · {len(days)} observed days',11)
    return svg('Historical daily contributions / decorative signal traversal',344,b)

def connect():
    b=text(30,32,'06 / ESTABLISH CONNECTION',12)
    b+=text(27,111,"LET'S BUILD",70,P['text'],700)+text(27,187,"WHAT'S NEXT.",70,P['emerald'],700)
    b+='<path class="cursor" d="M548 141v51" stroke="#CCFF00" stroke-width="16"/>'
    b+=text(32,241,'DESIGNED TO BUILD. DRIVEN BY CURIOSITY.',12)
    b+=text(868,241,'END / BEGIN',12,P['muted'],400,'end')
    b+='<path d="M32 263H868" stroke="#242035"/>'
    return svg("Let's build what's next / establish connection",282,b)

def contact_button(label):
    kind={'GitHub':'repo','Portfolio':'commit','LinkedIn':'people'}.get(label,'repo')
    b=icon(kind,16,18,P['emerald'])+text(53,36,label,16,P['text'],600)
    b+='<path d="M174 22h12v12m0-12-14 14" fill="none" stroke="#CCFF00"/>'
    return svg('Visit '+label,60,b,width=206)


def render(profile,repos,analyzed,languages,avatar,config,user):
    cal,days=calendar(profile)
    assets={'identity':identity(avatar,config,profile,repos),'city':city(cal,days),'telemetry':telemetry(profile,repos),'activity':activity(days)}
    assets['languages']=language_intelligence(languages,len(analyzed))
    readme='![Arpan Biswas - AI/ML Developer](assets/identity.svg)\n\n'
    readme+='![Volt City - real contribution history](assets/city.svg)\n\n'
    readme+='![Public GitHub statistics](assets/telemetry.svg)\n\n'
    readme+='![Language Intelligence - public repository language byte distribution](assets/languages.svg)\n\n'
    readme+='![Historical daily contributions](assets/activity.svg)\n\n'
    assets['connect']=connect()
    readme+='![Establish connection](assets/connect.svg)\n\n'
    links={'GitHub':f'https://github.com/{user}',**config.get('links',{})}
    for label,url in links.items():
        if not re.fullmatch(r'https://[^\s<>"()]+',url) or not re.fullmatch(r'[A-Za-z ]+',label):
            raise ValueError('Invalid connection link.')
    for label,url in links.items():
        name='contact-'+label.lower()
        assets[name]=contact_button(label)
        readme+=f'<a href="{esc(url)}"><img src="assets/{name}.svg" width="180" alt="Visit {label}" /></a>\n'
    readme+='\n'
    readme+=f'\n\n_Last generated: {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC_\n'
    preview='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Arpan Biswas · Dashboard preview</title><style>body{margin:0;background:#030014;color:#f4f4f8;font:15px Segoe UI,Arial,sans-serif}main{max-width:850px;margin:40px auto;padding:0 20px}img{display:block;max-width:100%;height:auto;margin:12px 0 22px}main>img{width:100%}main>a{display:inline-block;margin-right:8px}a{color:#ccff00}footer{padding:20px 0 40px;color:#9693a8}</style><main>'
    for line in readme.splitlines():
        if line.startswith('<a href='):
            preview+=line
        elif '](assets/' in line:
            name=re.search(r'\(assets/([\w-]+)\.svg\)',line).group(1)
            img=f'<img src="assets/{name}.svg" alt="{esc(name)}">'
            url=re.search(r'\]\((https://[^)]+)\)$',line)
            preview+=f'<a href="{esc(url.group(1))}">{img}</a>' if url else img
    preview+='</main></html>'
    files={f'assets/{key}.svg':outline(animate_svg(value,key)) for key,value in assets.items()}
    files.update({'README.md':readme,'preview.html':preview})
    for ref in re.findall(r'(assets/[\w-]+\.svg)',readme):
        if ref not in files:
            raise ValueError('Missing README image.')
    return files

def publish(files):
    files=dict(files)
    # Remove only the four retired generated cards, within the same rollback transaction.
    for i in range(1,5):
        name=f'assets/project-{i}.svg'
        if (ROOT/name).is_file():files[name]=None

    # A successful no-op refresh must not churn the README timestamp.
    svg_files={name:content for name,content in files.items() if name.endswith('.svg') and content is not None}
    if svg_files and all((ROOT/name).exists() and (ROOT/name).read_text(encoding='utf-8')==content for name,content in svg_files.items()):
        readme=ROOT/'README.md'
        if readme.exists() and 'README.md' in files:
            previous=readme.read_text(encoding='utf-8')
            stamp=r'_Last generated: [^\n]+_'
            if re.sub(stamp,'',previous)==re.sub(stamp,'',files['README.md']):
                files=dict(files)
                files['README.md']=previous
    # Complete fetching, rendering and XML validation before touching published files.
    # Stage on the same volume; rollback if a replacement fails.
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.dashboard-') as folder:
        staging=Path(folder); originals={}
        for name,content in files.items():
            target=staging/name; target.parent.mkdir(parents=True,exist_ok=True)
            if content is not None:target.write_text(content,encoding='utf-8')
            old=ROOT/name
            originals[name]=old.read_bytes() if old.exists() else None
        changed=[]
        try:
            for name in files:
                target=ROOT/name; target.parent.mkdir(parents=True,exist_ok=True)
                if files[name] is None:target.unlink()
                else:os.replace(staging/name,target)
                changed.append(name)
        except OSError:
            for name in reversed(changed):
                target=ROOT/name
                if originals[name] is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(originals[name])
            raise

def main():
    config=json.loads((ROOT/'dashboard.json').read_text(encoding='utf-8'))
    user=os.getenv('PROFILE_USER','arpbiswas04-coder')
    if not re.fullmatch(r'[A-Za-z0-9-]+',user):
        raise ValueError('Invalid GitHub username.')
    data=fetch(user,config)
    files=render(*data,config,user)
    publish(files)
    print(f'Validated and generated {len(files)-2} SVG assets, README.md and local preview.html.')

if __name__=='__main__':
    try:
        main()
    except (RuntimeError,ValueError,KeyError,OSError) as exc:
        # Deliberately avoid dumping request objects, response bodies or credentials.
        print(f'Dashboard generation stopped: {exc}')
        raise SystemExit(1)
