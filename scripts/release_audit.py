"""Read-only release inventory, secret scan and optional public-link HTTP checks."""
import argparse,hashlib,importlib.metadata,json,re,subprocess,urllib.request,urllib.error
from pathlib import Path
import generate as g
from motion import validate
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--links',action='store_true');parser.add_argument('--credential-scan',action='store_true');args=parser.parse_args()
    names=sorted(set(subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard'],cwd=ROOT,text=True,encoding='utf-8').splitlines()))
    findings=[];credential=g.credential().encode('utf-8') if args.credential_scan else None
    signatures=[rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{40,}',rb'AKIA[0-9A-Z]{16}',rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----']
    for name in names:
        path=ROOT/name
        if not path.is_file():continue
        data=path.read_bytes()
        if any(re.search(pattern,data) for pattern in signatures) or (credential and credential in data):findings.append(name)
        if any(part in {'.git','.aws','.codex','.venv','__pycache__'} or part.startswith('.preview-') for part in path.relative_to(ROOT).parts):findings.append(name)
    if findings:raise RuntimeError('Sensitive/development file detected; review file paths: '+', '.join(findings))
    sizes={}
    for path in sorted((ROOT/'assets').glob('*.svg')):
        validate(path.read_text(encoding='utf-8'));sizes[path.name]=path.stat().st_size
    readme=(ROOT/'README.md').read_text(encoding='utf-8')
    for name in re.findall(r'assets/[\w-]+\.svg',readme):
        if not (ROOT/name).is_file():raise ValueError('Missing image: '+name)
    links=sorted(set(re.findall(r'href="(https://[^"]+)"',readme)));status={}
    if args.links:
        from concurrent.futures import ThreadPoolExecutor
        def check(url):
            try:
                req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; profile-release-check)'})
                with urllib.request.urlopen(req,timeout=30) as response:return url,{'status':response.status,'final_url':response.url}
            except urllib.error.HTTPError as exc:return url,{'status':exc.code,'classification':'automated-access restricted' if exc.code in (403,429,999) else 'HTTP failure'}
            except (urllib.error.URLError,TimeoutError):return url,{'status':'network failure'}
        with ThreadPoolExecutor(max_workers=4) as pool:status=dict(pool.map(check,links))
    report={'security_scan':'PASS','candidate_files':names,'svg_bytes':sizes,'fonttools_version':importlib.metadata.version('fonttools'),'links':status,'link_count':len(links)}
    target=ROOT/'.preview-check/release-audit.json';target.parent.mkdir(exist_ok=True);target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
