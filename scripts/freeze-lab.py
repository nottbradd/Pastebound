"""Create a fresh, independently built and hashed source snapshot for a long run."""
from pathlib import Path
import os,json,hashlib,zipfile,subprocess,argparse,shutil
root=Path(__file__).resolve().parents[1]
dist=root/'dist'
parser=argparse.ArgumentParser()
parser.add_argument('name',choices=['rc1','rc2','trial'])
parser.add_argument('--sdk',required=True,type=Path)
args=parser.parse_args()
if os.name!='nt':raise RuntimeError('Windows lab only')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(ok,why):
    if not ok:raise ValueError(why)
location=root/'.work/rc2'/args.name
check(not location.exists(),'Choose a clean workspace. Existing frozen labs are never replaced.')
evidence=root/'docs/rc2/evidence'
evidence.mkdir(parents=True,exist_ok=True)
frozen=location.parent/(args.name+'-source.zip')
if args.name=='rc1':
    frozen=dist/'Pastebound-RC1-source.zip'
    check(sha(frozen)=='281ad836b350a44b233797267df7ee0c948e56dd0ed33b826ecbd7eac67b1fbc','Wrong RC1 source archive')
else:
    location.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(frozen,'x',zipfile.ZIP_DEFLATED) as z:
        for folder in ['src/Pastebound','tests/headless','tests/rc2','scripts']:
            for p in sorted((root/folder).rglob('*')):
                rel=p.relative_to(root)
                if not p.is_file() or set(rel.parts)&{'obj','bin','__pycache__'}:continue
                check(p.suffix in {'.cs','.csproj','.xaml','.js','.css','.svg','.png','.webmanifest','.ico',
                                   '.html','.ps1','.py','.txt'},'Unexpected file in snapshot '+p.name)
                z.write(p,rel.as_posix())
location.mkdir(parents=True)
with zipfile.ZipFile(frozen) as z:
    check(z.testzip() is None,'Source archive CRC')
    z.extractall(location)
    sources={n:sha(location/n) for n in z.namelist()}
    for n,h in sources.items():
        check(hashlib.sha256(z.read(n)).hexdigest()==h,'Snapshot differs')
        if args.name!='rc1':check(sha(root/n)==h,'Workspace changed while copying')
sdk=args.sdk.resolve(strict=True)
destination=location/'.work/engineering/lab-after'
subprocess.run([str(sdk),'build',str(location/'tests/headless/Lab.csproj'),'-c','Release','--nologo',
                '-o',str(destination)],cwd=root,check=True)
artifacts={p.name:sha(p) for p in destination.iterdir() if p.is_file()}
report={'name':args.name,'sourceZip':sha(frozen),'files':sources,'build':artifacts}
with (location.parent/(args.name+'-source.json')).open('x',encoding='utf8') as f:
    json.dump(report,f,indent=2)
print('Archive',report['sourceZip'],'Lab.dll',artifacts['Lab.dll'])
