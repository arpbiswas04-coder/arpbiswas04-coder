import unittest,tempfile,re
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
import generate as g

class LanguageTests(unittest.TestCase):
    def setUp(self):g.BOUNDS.clear()
    def repo(self,name,**extra):
        return {'name':name,'owner':{'login':'owner'},'private':False,'fork':False,'languages_url':'https://api.github.com/repos/owner/'+name+'/languages',**extra}
    def test_weighted_aggregation_and_other(self):
        values={'a':{'Python':900,'HTML':100},'b':{'HTML':100}}
        self.assertEqual(g.aggregate_languages(values),[('Python',900),('HTML',200)])
        self.assertAlmostEqual(dict(g.aggregate_languages(values))['Python']/1100,9/11)
        values={'a':{f'L{i}':i for i in range(1,9)}}
        segments=g.language_segments(values)
        self.assertEqual(len(segments),7);self.assertEqual(segments[-1],('Other',3))
        self.assertEqual(sum(v for _,v in segments),36)
    def test_exclusions(self):
        repos=[self.repo('ok'),self.repo('owner'),self.repo('fork',fork=True),self.repo('private',private=True),self.repo('foreign',owner={'login':'other'})]
        self.assertEqual([r['name'] for r in g.eligible_repositories(repos,'OWNER')],['ok'])
    def test_empty_invalid_and_escape(self):
        self.assertEqual(g.aggregate_languages({'empty':{}}),[])
        ET.fromstring(g.language_intelligence({'empty':{}},1))
        self.assertIn('No language data',g.language_intelligence({},0))
        ET.fromstring(g.language_intelligence({'a':{'<XML & language>':5}},1))
        for response in (None,[],{'Python':-1},{'Python':True},{'Python':'5'}):
            with self.assertRaises(ValueError):g.aggregate_languages({'a':response})
    def test_pagination_and_language_failure(self):
        first=[self.repo(f'r{i}') for i in range(100)]
        second=[self.repo('owner'),self.repo('fork',fork=True),self.repo('last')]
        def api(url,*args,**kwargs):
            if 'graphql' in url:return {'data':{'user':{'avatarUrl':'https://avatar'}}}
            if '&page=1' in url:return first
            if '&page=2' in url:return second
            if url=='https://avatar':return 'data:image/png;base64,abc'
            return {'Python':1}
        with patch.object(g,'credential',return_value='test'),patch.object(g,'request',side_effect=api) as call:
            _,repos,eligible,langs,_=g.fetch('owner',{})
            self.assertEqual(len(repos),103);self.assertEqual(len(eligible),101)
            self.assertEqual(g.aggregate_languages(langs),[('Python',101)])
            self.assertTrue(any('&page=2' in c.args[0] for c in call.call_args_list))
        def fail(url,*args,**kwargs):
            if url.endswith('/last/languages'):raise RuntimeError('API failed')
            return api(url,*args,**kwargs)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'dashboard.json').write_text('{}',encoding='utf-8');(root/'assets').mkdir()
            (root/'assets/project-1.svg').write_text('preserve',encoding='utf-8')
            with patch.object(g,'ROOT',root),patch.dict(g.os.environ,{'PROFILE_USER':'owner'}),patch.object(g,'credential',return_value='test'),patch.object(g,'request',side_effect=fail):
                with self.assertRaises(RuntimeError):g.main()
            self.assertEqual((root/'assets/project-1.svg').read_text(encoding='utf-8'),'preserve')
    def test_retirement_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'assets').mkdir()
            for i in (1,2):(root/f'assets/project-{i}.svg').write_text(f'old{i}',encoding='utf-8')
            unlink=Path.unlink
            def fail(path,*args,**kwargs):
                if path.name=='project-2.svg':raise OSError('simulated deletion failure')
                return unlink(path,*args,**kwargs)
            with patch.object(g,'ROOT',root),patch.object(Path,'unlink',fail):
                with self.assertRaises(OSError):g.publish({'assets/languages.svg':'<svg/>'})
            for i in (1,2):self.assertEqual((root/f'assets/project-{i}.svg').read_text(encoding='utf-8'),f'old{i}')
            self.assertFalse((root/'assets/languages.svg').exists())

    def test_readme_and_retirement(self):
        profile={'contributionsCollection':{'contributionCalendar':{'totalContributions':0,'weeks':[{'contributionDays':[{'date':'2026-01-01','contributionCount':0}]}]},'totalCommitContributions':0},'repositories':{'totalCount':0},'followers':{'totalCount':0}}
        files=g.render(profile,[],[],{},'data:image/png;base64,abc',{'links':{}},'owner')
        self.assertFalse(re.search(r'^#{1,6} ',files['README.md'],re.M))
        self.assertNotIn('project-',files['README.md']);self.assertIn('assets/languages.svg',files)
        again=g.render(profile,[],[],{},'data:image/png;base64,abc',{'links':{}},'owner')
        self.assertEqual({k:v for k,v in files.items() if k.endswith('.svg')},{k:v for k,v in again.items() if k.endswith('.svg')})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'assets').mkdir();(root/'assets/project-1.svg').write_text('obsolete',encoding='utf-8')
            with patch.object(g,'ROOT',root):
                g.publish(files);g.publish(files)
            self.assertFalse((root/'assets/project-1.svg').exists());self.assertTrue((root/'assets/languages.svg').exists())

if __name__=='__main__':unittest.main()
