"""Read-only verification of both rollback packages and the unsigned release candidate."""
from lab import ROOT,ART,sha,check,dump
import zipfile

def verify():
    verified=[]
    for row in (ROOT/'docs/engineering/evidence/rollback-before.txt').read_text(encoding='utf-8-sig').splitlines():
        digest,path=row.split('  ',1)
        check(sha((ROOT/path).read_bytes())==digest,'Rollback hash changed '+path)
        verified.append({'path':path,'sha256':digest})
    dist=ROOT/'dist'
    name='Pastebound-M1.5.1-rc1-win-x64'
    hashes={f:h for h,f in [line.split('  ') for line in (dist/'M1.5.1-rc1-SHA256SUMS.txt').read_text().splitlines()]}
    archive=dist/(name+'.zip')
    check(sha(archive.read_bytes())==hashes[archive.name],'ZIP manifest mismatch')
    content={'Pastebound.exe':dist/name/'Pastebound.exe','README.md':ROOT/'docs/engineering/candidate-start.md',
             'iPhone.md':ROOT/'docs/iPhone.md','native-shortcuts.md':ROOT/'docs/native-shortcuts.md',
             'THIRD-PARTY-NOTICES.txt':ROOT/'THIRD-PARTY-NOTICES.txt'}
    entries={}
    with zipfile.ZipFile(archive) as z:
        check(sorted(z.namelist())==sorted(content),'Unexpected or duplicate ZIP entries')
        check(z.testzip() is None,'ZIP CRC error')
        for entry,src in content.items():
            data=z.read(entry)
            check(data==src.read_bytes(),'Archived contents mismatch')
            entries[entry]={'sha256':sha(data),'size':len(data)}
        exe=z.read('Pastebound.exe')
        p=int.from_bytes(exe[60:64],'little')
        check(exe[:2]==b'MZ' and exe[p:p+6]==b'PE\0\0d\x86','Not a Windows x64 PE')
        check(hashes['Pastebound.exe']==sha(exe),'EXE manifest mismatch')
    snapshot=dist/'Pastebound-M1.5-source-before.zip'
    check(sha(snapshot.read_bytes())=='29e22c71cb5f53548992769cd3db35bb887be6a82d1fcc6bdeb58d4516445514','Bad snapshot')
    source=ROOT/'src/Pastebound'
    files={str(f.relative_to(source)).replace('\\','/'):sha(f.read_bytes())
           for f in source.rglob('*') if f.is_file() and f.relative_to(source).parts[0] not in ('obj','bin')}
    with zipfile.ZipFile(snapshot) as z:
        old={f:sha(z.read(f)) for f in z.namelist()}
    delta=sorted(k for k in set(files)|set(old) if old.get(k)!=files.get(k))
    dump('package',{'result':'Passed','desktopLaunched':False,'rollbackChecks':verified,
        'archive':archive.name,'zipBytes':archive.stat().st_size,'zipSHA256':hashes[archive.name],
        'crc':'Passed','machine':'Windows x64','entries':entries,
        'baselineSourceSHA256':sha(snapshot.read_bytes()),'changedProductFiles':delta,'productSource':files})
    print('Verified rollback hashes',len(verified),'ZIP entries',len(entries),'changed sources',len(delta))
if __name__=='__main__':verify()
