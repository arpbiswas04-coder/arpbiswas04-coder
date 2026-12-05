"""Regression checks for data integrity, variable calendars and safe publication."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
import generate as g

class DashboardTests(unittest.TestCase):
    def setUp(self):
        g.BOUNDS.clear()

    def days(self,count=371):
        return [{'date':str(dt.date(2025,1,1)+dt.timedelta(days=i)),'contributionCount':i%9} for i in range(count)]

    def test_variable_calendar_and_totals(self):
        for count in (1,365,366,371):
            days=self.days(count)
            cal={'totalContributions':sum(d['contributionCount'] for d in days),'weeks':[{'contributionDays':days[i:i+7]} for i in range(0,count,7)]}
            profile={'contributionsCollection':{'contributionCalendar':cal}}
            self.assertEqual(g.calendar(profile)[1],days)
            ET.fromstring(g.city(cal,days))
            ET.fromstring(g.activity(days))
            cal['totalContributions']+=1
            with self.assertRaises(ValueError):
                g.calendar(profile)

    def test_zero_activity(self):
        days=self.days(365)
        for day in days:
            day['contributionCount']=0
        cal={'totalContributions':0,'weeks':[{'contributionDays':days[i:i+7]} for i in range(0,365,7)]}
        city=g.city(cal,days)
        self.assertNotIn('contributions</title>',city)
        ET.fromstring(g.activity(days))

    def test_project_escape_and_no_languages(self):
        repo={'name':'A-very-long-name-'*9,'description':'<script> & "data" '*50,'stargazers_count':12,'forks_count':2}
        for langs in ({},{'Python':75,'JavaScript':25}):
            result=g.project(repo,langs,1,{})
            ET.fromstring(result)
            self.assertNotIn('<script>',result)
            if langs:
                self.assertIn('75.0%',result)
            else:
                self.assertIn('not available',result)

    def test_failed_fetch_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'dashboard.json').write_text('{}',encoding='utf-8')
            (root/'README.md').write_text('existing dashboard',encoding='utf-8')
            (root/'assets').mkdir()
            (root/'assets/identity.svg').write_text('<svg>known-good</svg>',encoding='utf-8')
            with patch.object(g,'ROOT',root),patch.object(g,'fetch',side_effect=RuntimeError('API unavailable')):
                with self.assertRaises(RuntimeError):
                    g.main()
            self.assertEqual((root/'README.md').read_text(encoding='utf-8'),'existing dashboard')
            self.assertEqual((root/'assets/identity.svg').read_text(encoding='utf-8'),'<svg>known-good</svg>')

    def test_unchanged_assets_preserve_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'assets').mkdir()
            (root/'assets/a.svg').write_text('<svg/>',encoding='utf-8')
            previous='dashboard\n_Last generated: yesterday UTC_\n'
            (root/'README.md').write_text(previous,encoding='utf-8')
            with patch.object(g,'ROOT',root):
                g.publish({'assets/a.svg':'<svg/>','README.md':'dashboard\n_Last generated: today UTC_\n'})
            self.assertEqual((root/'README.md').read_text(encoding='utf-8'),previous)

    def test_failed_replace_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'one').write_text('old',encoding='utf-8')
            real=g.os.replace
            calls=0
            def replace(src,dst):
                nonlocal calls
                calls+=1
                if calls==2:
                    raise OSError('simulated write failure')
                real(src,dst)
            with patch.object(g,'ROOT',root),patch.object(g.os,'replace',side_effect=replace):
                with self.assertRaises(OSError):
                    g.publish({'one':'new','two':'new'})
            self.assertEqual((root/'one').read_text(encoding='utf-8'),'old')
            self.assertFalse((root/'two').exists())

if __name__=='__main__':
    unittest.main()
