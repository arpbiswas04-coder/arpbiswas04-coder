"""Local Chromium regression: ordinary img embeds, desktop/mobile and reduced motion."""
from pathlib import Path
import json,time,hashlib,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.preview-check';OUT.mkdir(exist_ok=True)

def main():
    from playwright.sync_api import sync_playwright
    report={}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1000,'height':900},device_scale_factor=1)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((ROOT/'preview.html').as_uri());page.wait_for_function('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)')
        page.wait_for_timeout(3500)
        page.screenshot(path=str(OUT/'desktop.png'),full_page=True)
        report['loaded_images']=page.locator('img').count()
        report['desktop_overflow']=page.evaluate('document.documentElement.scrollWidth>innerWidth')
        # Each asset runs in its ordinary image context, no SVG document manipulation.
        motion={}
        for name in [path.stem for path in sorted((ROOT/'assets').glob('*.svg'))]:
            page.set_content(f'<body style="margin:0;background:#030014"><img src="{(ROOT/"assets"/(name+".svg")).as_uri()}"></body>')
            page.wait_for_function('document.images[0].complete && document.images[0].naturalWidth>0')
            page.wait_for_timeout(250)
            first=page.locator('img').screenshot(path=str(OUT/(name+'-early.png')))
            page.wait_for_timeout(3600)
            last=page.locator('img').screenshot(path=str(OUT/(name+'-late.png')))
            motion[name]=first!=last
        report['motion_pixel_changes']=motion
        browser.close()
        browser=p.chromium.launch(channel='msedge',headless=True,args=['--force-prefers-reduced-motion=reduce'])
        page=browser.new_page(viewport={'width':1000,'height':900},reduced_motion='reduce')
        page.goto((ROOT/'preview.html').as_uri());page.wait_for_function('Array.from(document.images).every(i=>i.complete)')
        a=page.screenshot(path=str(OUT/'reduced-motion.png'),full_page=True)
        page.wait_for_timeout(1600);b=page.screenshot(path=str(OUT/'reduced-motion-late.png'),full_page=True)
        report['reduced_motion_stable']=a==b
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(OUT/'mobile.png'),full_page=True)
        report['mobile_overflow']=page.evaluate('document.documentElement.scrollWidth>innerWidth')
        # Independent static fallback with styles and SMIL stripped.
        static=OUT/'static';static.mkdir(exist_ok=True)
        for path in (ROOT/'assets').glob('*.svg'):
            root=ET.parse(path).getroot()
            for parent in root.iter():
                for child in list(parent):
                    if child.tag.rsplit('}',1)[-1] in ('style','animate','animateMotion','animateTransform'):
                        parent.remove(child)
            ET.ElementTree(root).write(static/path.name,encoding='utf-8',xml_declaration=True)
        content=(ROOT/'preview.html').read_text(encoding='utf-8').replace('src="assets/','src="'+static.as_uri()+'/')
        page.set_viewport_size({'width':1000,'height':900});page.set_content(content)
        page.wait_for_function('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)')
        page.screenshot(path=str(OUT/'static.png'),full_page=True)
        report['page_errors']=errors;report['browser']=browser.version
        browser.close()
    (OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
    assert not report['mobile_overflow'] and not report['desktop_overflow']
    assert all(report['motion_pixel_changes'].values()) and report['reduced_motion_stable'] and not errors
if __name__=='__main__':main()
