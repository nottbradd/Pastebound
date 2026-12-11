"""Launch the ZIP, pair via the native Shortcut contract and save to the actual Pictures known folder."""
import ipaddress,json,tempfile,uuid,zipfile
from win32com.shell import shell,shellcon
from windows_support import *

with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp:
    home=pathlib.Path(temp);release=ROOT/'dist/Pastebound-M1-win-x64.zip';exe=home/'Pastebound.exe'
    with zipfile.ZipFile(release) as z:
        assert z.testzip() is None
        assert {'Pastebound.exe','README.md','iPhone.md','native-shortcuts.md','THIRD-PARTY-NOTICES.txt'}<=set(z.namelist())
        with z.open('Pastebound.exe') as source,exe.open('wb') as out:
            import shutil
            shutil.copyfileobj(source,out)
    def sha(path):return hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
    assert sha(exe)==sha(EXE)
    r=Receiver(home);r.discover_lan=True
    r.args=[str(exe),'--profile',str(r.profile),'--port',str(r.port)]
    pictures=pathlib.Path(shell.SHGetFolderPath(0,shellcon.CSIDL_MYPICTURES,None,0))/'Pastebound'
    folder_existed=pictures.exists()
    name='Pastebound-QA-'+uuid.uuid4().hex+'.png';files=[pictures/name,pictures/(pathlib.Path(name).stem+' (2).png')]
    assert not any(p.exists() for p in files)
    data=(ROOT/'tests/fixtures/astronaut.png').read_bytes();digest=hashlib.sha256(data).hexdigest()
    try:
        r.start();url,_=r.qr();origin=r.origin;verify=str(r.cert)
        invite=parse_qs(urlsplit(url).fragment)['pair'][0]
        # No session cookie. These are the exact header, ID and file-body conventions in the iPhone recipe.
        pair=requests.post(origin+'/api/pair',verify=verify,timeout=5,headers={'X-Pastebound':'1','X-Pastebound-Client':'shortcut'},json={'name':'Shortcut QA','invite':invite})
        pair.raise_for_status();record=pair.json();token=record['token'];assert len(token)==64 and token not in (r.profile/'devices.json').read_text()
        id=str(uuid.UUID(digest[:32]));headers={'Authorization':'Bearer '+token,'Content-Type':'image/png','X-Pastebound':'1','X-Photo-SHA256':digest,'X-Photo-Name':name}
        for _ in range(2):
            resp=requests.post(origin+'/api/photos/'+id,verify=verify,timeout=8,headers=headers,data=data);resp.raise_for_status()
            assert resp.json()=={'status':'received','id':id,'sha256':digest,'bytes':len(data),'receiver':record['receiver']}
        assert len(r.items())==1 and not any(p.exists() for p in files)
        r.open_recent();hw=app_window(r.proc.pid,'Pastebound')
        for dest in files:
            press(hw,'Save to Pictures');eventually(dest.exists)
            assert sha(dest)==digest
            assert any(pathlib.Path(s[9:]).samefile(dest) for h in children(hw) if (s:=win32gui.GetWindowText(h)).startswith('Saved to '))
        result={'zipSha256':sha(release),'exeSha256':sha(exe),'zipCrcCheck':'passed','extractedExeLaunched':True,
                'privateLanInterfaceSelected':True,'clientAndReceiver':'same Windows host, actual LAN address, no physical phone',
                'shortcutBearerContract':'paired and retried a file-derived ID twice, one receipt','actualWindowsPicturesKnownFolder':True,
                'arrivalCreatedNoPicture':True,'twoSeparateSaves':True,'originalAndBothSavesSha256':digest}
        (EVIDENCE/'packaged-run.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    finally:
        # Remove only this run's files, and only if they still match the public test image.
        for p in files:
            if p.parent==pictures and p.is_file() and sha(p)==digest:p.unlink()
        if not folder_existed and pictures.exists():
            try:pictures.rmdir()
            except OSError:pass
        from winrt.windows.ui.notifications import ToastNotificationManager
        for item in r.items() if (r.profile/'received').is_dir() else []:
            tag=hashlib.sha256(item['key'].encode()).hexdigest()[:16]
            ToastNotificationManager.history.remove(tag,'photos',str(exe).replace('\\','/'))
        r.stop();dismiss_disposable_firewall_prompts()
