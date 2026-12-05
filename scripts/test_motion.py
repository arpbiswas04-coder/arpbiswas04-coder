"""Motion regressions using generated assets, without credentials or network access."""
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from motion import validate,tag

class MotionTests(unittest.TestCase):
    def test_all_assets_have_resolved_references_and_reduced_motion(self):
        for path in (Path(__file__).resolve().parents[1]/'assets').glob('*.svg'):
            source=path.read_text(encoding='utf-8')
            validate(source)
            self.assertIn('prefers-reduced-motion:reduce',source)
            root=ET.fromstring(source)
            self.assertFalse(root.findall('.//'+tag('script')))
            self.assertLess(path.stat().st_size,500000)

    def test_fonts_palette_and_public_links(self):
        import hashlib,json,re
        base=Path(__file__).resolve().parents[1]
        for item in json.loads((base/'vendor/fonts/manifest.json').read_text(encoding='utf-8')):
            self.assertEqual(hashlib.sha256((base/'vendor/fonts'/item['file']).read_bytes()).hexdigest(),item['sha256'])
        for path in (base/'assets').glob('*.svg'):
            source=path.read_text(encoding='utf-8')
            root=ET.fromstring(source)
            self.assertFalse(root.findall('.//'+tag('text')),path.name)
            self.assertNotIn('transform-box',source)
            self.assertNotIn('#5EEAD4',source)
            self.assertNotIn('#34D399',source)
            for node in root.iter():
                for key,value in node.attrib.items():
                    if key.endswith('href'):
                        self.assertTrue(value.startswith(('#','data:image/')))
        readme=(base/'README.md').read_text(encoding='utf-8')
        for name in re.findall(r'assets/[\w-]+\.svg',readme):
            self.assertTrue((base/name).is_file())
        self.assertEqual(len(re.findall(r'<a href=',readme)),3)

    def test_static_identity_keeps_single_role(self):
        root=ET.parse(Path(__file__).resolve().parents[1]/'assets/identity.svg').getroot()
        roles=[n for n in root.iter() if 'role' in n.get('class','').split()]
        self.assertEqual(len(roles),4)
        self.assertEqual([n.get('data-text',n.text) for n in roles if n.get('opacity')=='1'],['AI / ML Developer'])

    def test_construction_is_once_and_waveform_motion_uses_exact_path(self):
        base=Path(__file__).resolve().parents[1]/'assets'
        city=ET.parse(base/'city.svg').getroot()
        style=city.find('.//'+tag('style')).text
        rule=style.split('.build{')[1].split('}')[0]
        self.assertNotIn('infinite',rule)
        activity=ET.parse(base/'activity.svg').getroot()
        line=next(n for n in activity.iter(tag('path')) if n.get('pathLength')=='1000')
        motion=activity.find('.//'+tag('animateMotion'))
        self.assertEqual(line.get('d'),motion.get('path'))

if __name__=='__main__': unittest.main()
