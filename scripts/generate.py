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
COLORS = ['#CCFF00','#C2C0CC','#9693A8','#66637B','#35471A']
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
        batch = request(f'https://api.github.com/users/{urllib.parse.quote(user)}/repos?per_page=100&page={page}',token)
        if not isinstance(batch,list):
            raise RuntimeError('Invalid repository response.')
        repos.extend(r for r in batch if not r.get('private',True))
        if len(batch)<100:
            break
        page += 1
    eligible = [r for r in repos if not r['fork'] and r['name'].lower()!=user.lower()]
    eligible.sort(key=lambda r:(r['stargazers_count'],r['pushed_at'] or ''),reverse=True)
    selected = []
    for name in config.get('featured_repositories',[]):
        match = next((r for r in repos if name.lower() in (r['name'].lower(),r['full_name'].lower())),None)
        if not match:
            raise RuntimeError(f'Configured featured repository is not publicly available: {name}')
        if match not in selected:
            selected.append(match)
    selected = selected or eligible[:4]
    if len(selected)>4:
        raise ValueError('Select at most four featured repositories.')
    languages = {r['name']:request(r['languages_url'],token) for r in selected}
    avatar = request(profile['avatarUrl'],binary=True)  # Never send API credentials to the avatar host.
    return profile,repos,selected,languages,avatar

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


def display_title(name):
    return re.sub(r'[-_]+',' ',name).strip()

def project(repo,langs,index,overrides):
    if any(not isinstance(v,int) or v<0 for v in langs.values()):
        raise ValueError('Invalid language byte counts.')
    override=overrides.get(repo['name'],{})
    title=override.get('title') or display_title(repo['name'])
    description=override.get('description',repo['description']) or 'No repository description provided.'
    b=f'<title>{esc(description)}</title>'+text(22,29,f'04 / SELECTED WORK {index:02}',12,P['emerald'],600)
    b+='<path d="M392 51h22v22m0-22-24 24" fill="none" stroke="#CCFF00" stroke-width="1.5"/>'+multiline(22,84,title,360,32,2,P['text'],700)
    b+=multiline(22,151,description,396,14,3)
    b+=icon('star',22,220,P['gold'],.8)+text(49,236,repo['stargazers_count'],14)
    b+=icon('fork',118,220,P['blue'],.8)+text(145,236,repo['forks_count'],14)
    total=sum(langs.values()); ordered=sorted(((k,v) for k,v in langs.items() if v),key=lambda item:-item[1])
    b+='<path d="M22 254H418" stroke="#242035"/>'
    if total:
        top=ordered[:4]+([('Other',sum(v for _,v in ordered[4:]))] if len(ordered)>4 else [])
        offset=0; circumference=2*math.pi*47
        for j,(label,value) in enumerate(top):
            fraction=value/total
            b+=f'<circle cx="82" cy="317" r="47" fill="none" stroke="{COLORS[j]}" stroke-width="8" stroke-dasharray="{fraction*circumference} {circumference}" stroke-dashoffset="{-offset}" transform="rotate(-90 82 317)"/>'
            offset+=fraction*circumference
            b+=text(158,279+j*23,label,11,COLORS[j])+text(416,279+j*23,f'{fraction:.1%}',11,anchor='end')
            b+=f'<path class="language-bar" d="M158 {285+j*23}h{180*fraction}" stroke="{COLORS[j]}" stroke-width="2" pathLength="100" stroke-dasharray="100 100"/>'
        for i,line in enumerate(wrap(ordered[0][0],80,10,2)):
            b+=text(82,300+i*13,line,10,P['text'],600,'middle')
        b+=text(82,337,f'{ordered[0][1]/total:.1%}',19,P['cyan'],700,'middle')
    else:
        b+=icon('repo',25,274,P['muted'],1.5)
        b+=text(78,293,'Language data not available',16,P['text'],600)
        b+=text(78,320,'No byte counts reported by GitHub.',13)
    return svg('Project '+title,390,b,width=440)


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


def render(profile,repos,selected,languages,avatar,config,user):
    cal,days=calendar(profile)
    assets={'identity':identity(avatar,config,profile,repos),'city':city(cal,days),'telemetry':telemetry(profile,repos),'activity':activity(days)}
    for i,repo in enumerate(selected,1):
        assets[f'project-{i}']=project(repo,languages[repo['name']],i,config.get('project_overrides',{}))
    readme='## 01 / Developer Identity\n\n![Arpan Biswas - AI/ML Developer](assets/identity.svg)\n\n'
    for heading,name,alt in [('02 / Volt City','city','Volt City - real contribution history'),('03 / Developer Telemetry','telemetry','Public GitHub statistics')]:
        readme+=f'## {heading}\n\n![{alt}](assets/{name}.svg)\n\n'
    readme+='## 04 / Selected Works\n\n'
    readme+='<p>\n'
    for i,repo in enumerate(selected,1):
        # Restrict links to the public repository path from GitHub, and use a static alt label.
        expected=f'https://github.com/{repo["full_name"]}'
        if repo['html_url']!=expected or repo.get('private',True):
            raise ValueError('Invalid or non-public repository link.')
        readme+=f'<a href="{esc(expected)}"><img src="assets/project-{i}.svg" width="400" alt="{esc(repo["name"])}" /></a>\n'
    readme+='</p>\n\n'
    readme+='## 05 / Activity Signal\n\n![Daily contributions](assets/activity.svg)\n\n## 06 / Establish Connection\n\n'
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
    preview='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Arpan Biswas · Dashboard preview</title><style>body{margin:0;background:#030014;color:#f4f4f8;font:15px Segoe UI,Arial,sans-serif}main{max-width:850px;margin:40px auto;padding:0 20px}img{display:block;max-width:100%;height:auto;margin:12px 0 22px}main>img{width:100%}main>a{display:inline-block;margin-right:8px}p{display:flex;flex-wrap:wrap;gap:12px;max-width:812px}p a{flex:1 1 340px}p img{width:100%;margin:0}h2{font-family:monospace;color:#9693a8;font-size:13px;font-weight:500;margin-top:32px}a{color:#ccff00}footer{padding:20px 0 40px;color:#9693a8}</style><main>'
    for line in readme.splitlines():
        if line.startswith('## '):
            preview+=f'<h2>{esc(line[3:])}</h2>'
        elif line.startswith('<p>') or line.startswith('</p>') or line.startswith('<a href='):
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
    # A successful no-op refresh must not churn the README timestamp.
    svg_files={name:content for name,content in files.items() if name.endswith('.svg')}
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
            target.write_text(content,encoding='utf-8')
            old=ROOT/name
            originals[name]=old.read_bytes() if old.exists() else None
        changed=[]
        try:
            for name in files:
                target=ROOT/name; target.parent.mkdir(parents=True,exist_ok=True)
                os.replace(staging/name,target); changed.append(name)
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
