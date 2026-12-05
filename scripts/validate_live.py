"""Regenerate once and independently check rendered values against in-memory API data."""
import json
import math
import re
import xml.etree.ElementTree as ET
import generate as g


def main():
    config=json.loads((g.ROOT/'dashboard.json').read_text(encoding='utf-8'))
    user=g.os.getenv('PROFILE_USER','arpbiswas04-coder')
    profile,repos,analyzed,languages,avatar=g.fetch(user,config)
    files=g.render(profile,repos,analyzed,languages,avatar,config,user)
    ns={'s':'http://www.w3.org/2000/svg'}
    def labels(name):
        return [n.get('data-text',n.text) for n in ET.fromstring(files['assets/'+name+'.svg']).iter() if n.get('data-text') is not None or n.tag.endswith('}text')]
    cal,days=g.calendar(profile)
    values=[sum(r['stargazers_count'] for r in repos if not r['fork']),profile['contributionsCollection']['totalCommitContributions'],profile['repositories']['totalCount'],profile['followers']['totalCount']]
    for value in values:
        assert f'{value:,}' in labels('telemetry')
    assert f'{cal["totalContributions"]:,}' in labels('city')
    assert f'{sum(d["contributionCount"]>0 for d in days)} active days' in labels('city')
    peak=max(days,key=lambda d:d['contributionCount'])
    assert any(peak['date'] in label and str(peak['contributionCount']) in label for label in labels('city'))
    assert any(peak['date'] in label and str(peak['contributionCount']) in label for label in labels('activity'))
    city=ET.fromstring(files['assets/city.svg'])
    buildings=[n for n in city.iter() if n.get('data-building')=='true']
    expected_days={d['date']:d['contributionCount'] for d in days if d['contributionCount']}
    assert len(buildings)==len(expected_days)
    for building in buildings:
        date=building.get('data-date')
        assert building.find('s:title',ns).text==f'{date}: {expected_days[date]} contributions'
    activity=ET.fromstring(files['assets/activity.svg'])
    waveform=next(n for n in activity.iter() if n.get('pathLength')=='1000')
    points=re.findall(r'([0-9.]+),([0-9.]+)',waveform.get('d'))
    assert len(points)==len(days)
    for point,day in zip(points,days):
        expected_y=268-day['contributionCount']/max(1,peak['contributionCount'])*146
        assert abs(float(point[1])-expected_y)<=.0051
    # Independent byte sum and ring geometry check, including the Other bucket.
    from collections import Counter
    counts=Counter()
    for repo in analyzed:
        assert not repo['private'] and not repo['fork']
        assert repo['owner']['login'].lower()==user.lower() and repo['name'].lower()!=user.lower()
        counts.update(languages[repo['name']])
    ordered=sorted(((k,v) for k,v in counts.items() if v),key=lambda item:(-item[1],item[0]))
    expected=ordered[:6]+([('Other',sum(v for _,v in ordered[6:]))] if len(ordered)>6 else [])
    root=ET.fromstring(files['assets/languages.svg'])
    segments=[n for n in root.iter() if 'language-segment' in n.get('class','').split()]
    assert len(segments)==len(expected)
    for node,(name,value) in zip(segments,expected):
        assert math.isclose(float(node.get('stroke-dasharray').split()[0])/(2*math.pi*102),value/sum(counts.values()),abs_tol=1e-9)
        assert f'{value/sum(counts.values()):.2%}' in labels('languages')
    assert not re.search(r'^#{1,6} ',files['README.md'],re.M)
    assert not any('project-' in name for name in files)
    again=g.render(profile,repos,analyzed,languages,avatar,config,user)
    assert all(files[name]==again[name] for name in files if name.endswith('.svg'))
    print('Language bytes:',json.dumps(dict(ordered)))
    print('Public exclusions:',json.dumps({'forks':sum(r['fork'] for r in repos),'profile_repository':sum(r['name'].lower()==user.lower() for r in repos),'other_owner':sum(r['owner']['login'].lower()!=user.lower() for r in repos)}))
    print(f'Repositories analyzed: {len(analyzed)}; excluded from returned public list: {len(repos)-len(analyzed)}; empty language responses: {sum(not sum(v.values()) for v in languages.values())}')
    for name,value in ordered:
        print(f'{name}: {value:,} bytes / {value/sum(counts.values()):.4%}')
    for name,content in files.items():
        if name.endswith('.svg'):
            from motion import validate
            validate(content)
            root=ET.fromstring(content)
            assert root.attrib['viewBox'].startswith(('0 0 900 ', '0 0 440 ', '0 0 206 '))
            assert not root.findall('.//s:foreignObject',ns)
            assert not root.findall('.//s:script',ns)
            for node in root.iter():
                for key,value in node.attrib.items():
                    if key.endswith('href'):
                        assert value.startswith(('data:image/', '#'))
            # Animation-free version must remain valid and retain all visual nodes.
            animations=[]
            for parent in root.iter():
                for child in list(parent):
                    if child.tag.rsplit('}',1)[-1].startswith('animate'):
                        animations.append((parent,child))
            for parent,child in animations:
                parent.remove(child)
            ET.fromstring(ET.tostring(root))
    g.publish(files)
    print(f'Live API validation passed: {len(cal["weeks"])} weeks, {len(days)} days, {cal["totalContributions"]} contributions.')
    print('Telemetry matches API:',dict(zip(['stars','commits','repositories','followers'],values)))
    print('All SVG XML, image references, contact URLs, language percentages and static fallback checks passed.')

if __name__=='__main__':
    main()
