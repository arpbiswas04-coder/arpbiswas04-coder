"""Acquire OFL fonts from a pinned Google Fonts snapshot; verify hashes on reuse."""
import hashlib,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'vendor/fonts'
FAMILIES={'SpaceGrotesk':('spacegrotesk','SpaceGrotesk[wght].ttf'),'JetBrainsMono':('jetbrainsmono','JetBrainsMono[wght].ttf'),'Manrope':('manrope','Manrope[wght].ttf')}
def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'obsidian-volt-font-setup'}),timeout=60) as r:return r.read()
def main():
    DEST.mkdir(parents=True,exist_ok=True)
    manifest=DEST/'manifest.json'
    if manifest.exists():
        records=json.loads(manifest.read_text(encoding='utf-8'))
    else:
        commit=json.loads(fetch('https://api.github.com/repos/google/fonts/commits/main'))['sha']
        records=[]
        for family,(folder,filename) in FAMILIES.items():
            for remote,local in [(filename,family+'.ttf'),('OFL.txt',family+'-OFL.txt')]:
                from urllib.parse import quote
                url=f'https://raw.githubusercontent.com/google/fonts/{commit}/ofl/{folder}/{quote(remote)}'
                data=fetch(url);(DEST/local).write_bytes(data)
                records.append({'file':local,'url':url,'sha256':hashlib.sha256(data).hexdigest()})
        manifest.write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    for item in records:
        path=DEST/item['file']
        if not path.exists():path.write_bytes(fetch(item['url']))
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Font checksum mismatch: '+item['file'])
    print('Verified three OFL fonts and their licenses.')
if __name__=='__main__':main()
