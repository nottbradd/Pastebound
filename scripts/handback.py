"""Prepare a local review bundle from approved source and synthetic evidence only."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,difflib,re,posixpath

root=Path(__file__).resolve().parents[1]
dist=root/'dist'
bundle=dist/'Pastebound-engineering-handback.zip'
engineering=root/'docs/engineering'
manifest=json.loads((engineering/'evidence/package.json').read_bytes())
def digest(data):return hashlib.sha256(data).hexdigest()
def ensure(value):
    if not value:raise ValueError('Review bundle validation failed')
files={}
def add(p):
    ensure(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()))
    files[p.relative_to(root).as_posix()]=p.read_bytes()
for filename in ('THIRD-PARTY-NOTICES.txt','docs/iPhone.md','docs/native-shortcuts.md',
                 'docs/windows-start.md','docs/specs/local-photo-transfer/plan.md',
                 'docs/specs/local-photo-transfer/spec.md','scripts/build.ps1','scripts/headless.ps1',
                 'dist/Pastebound-M1.5-source-before.zip','dist/M1.5.1-rc1-SHA256SUMS.txt'):
    add(root/filename)
for directory,ext in [(root/'tests/headless',{'.py','.txt','.cs','.csproj'}),(root/'docs/design',{'.png','.svg','.gif','.md'}),
                      (engineering,{'.md','.json','.svg','.txt'})]:
    for p in directory.rglob('*'):
        if p.is_file() and not {'bin','obj','__pycache__','development'}.intersection(p.relative_to(directory).parts) and p.suffix in ext:
            add(p)
for name,h in manifest['productSource'].items():
    p=root/'src/Pastebound'/name
    add(p);ensure(digest(p.read_bytes())==h)
snap='dist/Pastebound-M1.5-source-before.zip'
ensure(digest(files[snap])==manifest['baselineSourceSHA256'])
with ZipFile(root/snap) as z:
    patches=[]
    for entry in manifest['changedProductFiles']:
        path='src/Pastebound/'+entry
        exists=entry in z.namelist()
        txt=z.read(entry).decode('utf-8-sig') if exists else ''
        new=files[path].decode('utf-8-sig')
        patches.extend(difflib.unified_diff(txt.splitlines(keepends=True),new.splitlines(keepends=True),
                        fromfile='a/'+path if exists else '/dev/null',tofile='b/'+path))
files['product-changes.diff']=''.join(patches).encode()
files['START-HERE.md']="""# Pastebound engineering review

Open the [engineering handback](docs/engineering/report.md) first. The review contains the candidate source, an [illustrative product diff](product-changes.diff), the complete pre-change product source ZIP, approved design references, headless tests, raw final measurements and [M2 research](docs/engineering/m2-feasibility.md).

The unsigned Windows candidate and both rollback releases remain separate. Their hashes are in the [package verification](docs/engineering/evidence/package.json). The review excludes prior desktop recordings and historic test folders. References to these materials are labelled as workspace references in the bundled copies of the notes.

Run checks in a separate working folder. Use the [reproduction guide](docs/engineering/tests.md). No GitHub operations or desktop setup are necessary to read this bundle.
""".encode()
# Keep local links usable when the documentation travels without archived personal desktop evidence.
def offline(md,match):
    label,link=match.groups()
    if link.startswith(('https://','http://','#','mailto:')):return match.group()
    target=posixpath.normpath(posixpath.join(posixpath.dirname(md),link.split('#')[0]))
    if target in files:return match.group()
    return label+' (workspace file '+chr(96)+target+chr(96)+')'
for path,data in list(files.items()):
    if path.startswith('docs/engineering/') and path.endswith('.md'):
        s=re.sub(r'!?\[([^\]]+)\]\(([^)]+)\)',lambda m:offline(path,m),data.decode('utf8'))
        files[path]=s.encode()
    if path.endswith(('.py','.json','.cs','.md','.txt','.js','.diff')):
        ensure(not re.search(rb'(?i)(?:[a-z]:[\\/]+users[\\/]+|#pair=[a-f0-9]{48,}|__host-pastebound=[a-f0-9]{48,}|BEGIN PRIVATE KEY|bearer [a-f0-9]{48,})',data))
files['CONTENTS-SHA256.txt']=''.join(f'{digest(files[key])}  {key}\n' for key in sorted(files)).encode()
with ZipFile(bundle,'w',compression=ZIP_DEFLATED,compresslevel=7) as z:
    for name,content in sorted(files.items()):z.writestr(name,content)
with ZipFile(bundle) as z:
    ensure(z.testzip() is None and sorted(z.namelist())==sorted(files))
    ensure(all(z.read(k)==v for k,v in files.items()))
print('Review files',len(files),'bytes',bundle.stat().st_size,'sha256',digest(bundle.read_bytes()))
