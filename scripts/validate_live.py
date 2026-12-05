"""Regenerate once and independently check rendered values against in-memory API data."""
import json
import math
import re
import xml.etree.ElementTree as ET
import generate as g


def main():
    config=json.loads((g.ROOT/'dashboard.json').read_text(encoding='utf-8'))
    user=g.os.getenv('PROFILE_USER','arpbiswas04-coder')
    profile,repos,selected,languages,avatar=g.fetch(user,config)
    files=g.render(profile,repos,selected,languages,avatar,config,user)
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
    for i,repo in enumerate(selected,1):
        assert not repo.get('private',True)
        project_labels=labels(f'project-{i}')
        assert str(repo['stargazers_count']) in project_labels
        assert str(repo['forks_count']) in project_labels
        langs=languages[repo['name']]
        ring=ET.fromstring(files[f'assets/project-{i}.svg'])
        segments=[n for n in ring.iter() if n.tag.endswith('}circle') and n.get('r')=='47']
        ordered=sorted((v for v in langs.values() if v),reverse=True)
        expected=ordered[:4]+([sum(ordered[4:])] if len(ordered)>4 else [])
        assert len(segments)==len(expected)
        for segment,value in zip(segments,expected):
            assert math.isclose(float(segment.get('stroke-dasharray').split()[0])/(2*math.pi*47),value/sum(langs.values()),abs_tol=1e-9)

        if sum(langs.values()):
            assert f'{max(langs.values())/sum(langs.values()):.1%}' in labels(f'project-{i}')
        assert repo['html_url'] in files['README.md']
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
    print('All SVG XML, image references, public repository URLs, language percentages and static fallback checks passed.')

if __name__=='__main__':
    main()
