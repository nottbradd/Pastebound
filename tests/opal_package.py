"""Verify both downloads and launch the exact EXE from the candidate archive."""
from opal_support import *
from zipfile import ZipFile
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
    dist=ROOT/'dist'
    m1=dist/'Pastebound-M1-win-x64.zip';rollback=dist/'Pastebound-M1-win-x64/Pastebound.exe'
    assert sha(m1)=='686430a4b8cec15ff2475f5aa5333db0531577d7e8e078563d5ea4a36233a646'
    assert sha(M1)==sha(rollback)=='7369f3a95f48756d87d6c0a2b4e2705a9fbf502ab9f85ac98d4879d67f1bc919'
    package=dist/'Pastebound-M1.5-win-x64.zip'
    hashes={name:digest for digest,name in (line.split() for line in (dist/'M1.5-SHA256SUMS.txt').read_text().splitlines())}
    assert sha(package)==hashes[package.name] and sha(EXE)==hashes[EXE.name]
    with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp, ZipFile(package) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist())==sorted(['Pastebound.exe','README.md','iPhone.md','native-shortcuts.md','THIRD-PARTY-NOTICES.txt'])
        exe=pathlib.Path(archive.extract('Pastebound.exe',temp))
        assert sha(exe)==sha(EXE)
        with trial(exe) as r:
            h=eventually(r.main);assert control(h,'PairButton').element_info.name=='Pair iPhone…'
            r.pair();r.restart(exe)
            with backdrop():
                item=r.send('FromPackage.png')
                h=eventually(r.pop,6);time.sleep(.38);click(h,'Save')
                file=r.pictures/item['fileName'];eventually(file.exists)
                assert file.read_bytes()==PNG and not r.notices(item['key'])
            report={'candidate':hashes,'archiveCRC':'ok','files':archive.namelist(),'extractedExecutable':'paired, restarted, received and saved original',
               'rollbackZip':sha(m1),'rollbackExe':sha(rollback)}
            print(report);(EVIDENCE/'package.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':run()
