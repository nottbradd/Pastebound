"""Use the installed shell, foreground windows, real pointer and keyboard. Run serially."""
from opal_support import *
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import sys
from PIL import ImageOps,ImageStat,ImageChops
def report(name,**data):
    print(name,data,flush=True)
    (EVIDENCE/(name+'.json')).write_text(json.dumps(data,indent=2)+'\n')
def close(r,h):
    click(h,'Close');eventually(lambda:not win32gui.IsWindowVisible(h),3)
def escape(r,h):
    eventually(lambda:fg()==h,3);key(h,win32con.VK_ESCAPE);eventually(lambda:not r.main(),3)
def open_popup(r):
    h=eventually(r.pop,5);time.sleep(.35);return h
def none(r,item):
    time.sleep(.65);assert not r.pop() and not r.notices(item['key'])
def queue(r):
    with backdrop() as bg:
        first=r.send('Cove.png');h=open_popup(r);assert label(h)=='Cove.png'
        before=fg();move(h,'Save')
        t=time.monotonic();second=r.send('Reef.png')
        assert r.pop()==h and label(h)=='Cove.png'
        time.sleep(8.35);assert r.pop()==h and label(h)=='Cove.png'
        held=time.monotonic()-t
        r.pictures.parent.mkdir(parents=True,exist_ok=True);r.pictures.write_bytes(b'blocked')
        click(h,'Save');eventually(lambda:'Couldn’t save' in label(h),3)
        assert label(h,'SaveLabel')=='Save to Pictures'
        grab(h,'save-retry')
        r.pictures.unlink()
        for name in ('Cove.png','Cove (2).png'):
            click(h,'Save');file=r.pictures/name
            eventually(lambda:label(h)=='Saved to '+str(file),4);assert file.read_bytes()==PNG
            assert fg()==before and label(h,'SaveLabel')=='Saved'
        assert len(list(r.pictures.iterdir()))==2
        away();t=time.monotonic();eventually(lambda:r.pop() and r.pop()!=h,4);feedback=time.monotonic()-t
        h=open_popup(r);assert label(h)=='Reef.png';close(r,h)
        assert before==fg() and not r.notices(first['key']) and not r.notices(second['key'])
        dup=r.send('Reef.png',id=second['id']);none(r,dup);assert len(r.items())==2
        third=r.send('Headland.png');h=open_popup(r);t=time.monotonic();away()
        eventually(lambda:not r.pop(),11);elapsed=time.monotonic()-t
        assert 7<elapsed<9.3 and before==fg()
        report('dismissal',mode='custom',heldSeconds=round(held,2),ordered=['Cove.png','Reef.png'],feedbackSeconds=round(feedback,2),
             collisionNames=['Cove.png','Cove (2).png'],originalSha256=first['sha256'],bothByteIdentical=True,fullPathsShown=True,
             blockedPicturesRetry=True,foregroundStable=True,replayedReceiptAlertCount=0,timeoutAfterSettlingSeconds=round(elapsed,2))
        h=tray(r);eventually(lambda:fg()==h,4)
        assert label(h).startswith('Headland.png')
        assert control(h,'Copy').has_keyboard_focus();key(h,win32con.VK_TAB);assert control(h,'Save').has_keyboard_focus()
        key(h,win32con.VK_RIGHT);assert label(h).startswith('Reef.png')
        key(h,win32con.VK_RIGHT);assert label(h).startswith('Cove.png')
        key(h,win32con.VK_LEFT);assert label(h).startswith('Reef.png')
        escape(r,h);r.send('Sand.png');h=open_popup(r);r.send('Tide.png')
        click(h,'PrintButton');h=eventually(r.main)
        assert label(h).startswith('Sand.png')
        key(h,win32con.VK_LEFT);assert label(h).startswith('Tide.png')
        move(h,'Save');r.send('Morning.png');time.sleep(.42)
        assert label(h).startswith('Tide.png') and not r.pop() and label(h,'When')=='1 newer photo'
        key(h,win32con.VK_LEFT);assert label(h).startswith('Morning.png')
        shortcut(win32con.VK_CONTROL,ord('S'));eventually((r.pictures/'Morning.png').exists)
        assert (r.pictures/'Morning.png').read_bytes()==PNG
        escape(r,h);assert not r.pop()
        report('recovery',tray='actual icon, latest on open',timeoutRecovered='Headland.png',closeRecovered='Reef.png',
               clickedPrint='Sand.png',newerWhileOpen='Tide.png',pinnedWhileBrowsing=True,
               keyboard=['Copy focus','Tab to Save','Right','Left','Ctrl+S','Escape'])
def access(r):
    r.restart(textPercent=200,reduceMotion=True,hideThumbnails=True)
    with backdrop():
        long='a-very-long-file-name-which-should-keep-the-last-four-digits-1234.png'
        rec=r.send(long);h=open_popup(r);move(h,'Save')
        bounds=win32gui.GetWindowRect(h);dpi=USER.GetDpiForWindow(h)
        assert bounds[3]==WORK[3] and bounds[2]==WORK[2] and bounds[0]>=0
        assert bounds[2]-bounds[0]>=740 and label(h)==long
        assert control(h,'Save').rectangle().height()>=88
        grab(h,'private-200')
        click(h,'PrintButton');h=eventually(r.main);grab(h,'recent-200')
        assert control(h,'Copy').has_keyboard_focus()
        escape(r,h)
        report('accessibility',mode='custom',textPercent=200,reduceMotion=True,hideThumbnails=True,window=bounds,workArea=WORK,
               fullNameExposed=True,dpi=dpi,monitors=len(win32api.EnumDisplayMonitors()),keyboardFocus='Copy image')
def session(r):
    with backdrop():
        first=r.send('BeforeLock.png');open_popup(r)
        target=next(h for h in own_handles(r.proc.pid) if win32gui.GetClassName(h).startswith('.NET-BroadcastEventWindow'))
        def switch(value):win32gui.SendMessage(target,0x02B1,value,0);time.sleep(.6)
        switch(7)
        assert not r.pop()
        item=r.send('WhileLocked.png');none(r,item)
        switch(8);none(r,item)
        r.send('Unlocked.png');h=open_popup(r);close(r,h)
    width,height=win32api.GetSystemMetrics(0),win32api.GetSystemMetrics(1)
    with backdrop(width,height) as bg:
        win32gui.SetWindowPos(bg,win32con.HWND_TOP,0,0,width,height,win32con.SWP_SHOWWINDOW)
        eventually(lambda:fg()==bg);item=r.send('Presentation.png');none(r,item)
    r.restart(quiet=True)
    item=r.send('Quiet.png');none(r,item)
    report('privacy',lock='simulated WM_WTSSESSION_CHANGE delivered to disposable receiver only',openAlertHidden=True,
         duringLock='Recent only',replayOnUnlock=False,nextReceipt='popup',fullScreen='Recent only',quiet='Recent only')
def dnd(r):
    clock=next(e for e in UI.window(handle=win32gui.FindWindow('Shell_TrayWnd',None)).descendants(control_type='Button') if e.element_info.name.startswith('Clock'))
    def button():
        h=win32gui.FindWindow('Windows.UI.Core.CoreWindow','Notification Center')
        return next(e for e in UI.window(handle=h).descendants(control_type='Button') if e.element_info.automation_id=='DoNotDisturbButton')
    with backdrop():
        clock.invoke();time.sleep(.6)
        try:
            original=button().get_toggle_state();print('DND original',original)
            try:
                if original==0:button().toggle()
                eventually(lambda:button().get_toggle_state()==1,3)
                time.sleep(1);item=r.send('DoNotDisturb.png');none(r,item)
            finally:
                if original==0 and button().get_toggle_state()==1:button().toggle()
                eventually(lambda:button().get_toggle_state()==original,3)
        finally:
            center=win32gui.FindWindow('Windows.UI.Core.CoreWindow','Notification Center')
            if fg()==center:key(center,win32con.VK_ESCAPE)
            time.sleep(.55)
        none(r,item)
        if original==0:
            r.send('AfterQuiet.png');close(r,open_popup(r))
        report('dnd',windowsDoNotDisturb=True,bannerCount=0,receiptKept=True,previousStateRestored=True,
            nextReceipt='popup' if original==0 else 'not tested')
def menu_option(r,name):
    button=tray_button(r)
    box=button.rectangle();pt=((box.left+box.right)//2,(box.top+box.bottom)//2)
    top=win32gui.GetAncestor(win32gui.WindowFromPoint(pt),win32con.GA_ROOT)
    assert win32gui.GetClassName(top) in ('Shell_TrayWnd','TopLevelWindowForOverflowXamlIsland'),win32gui.GetClassName(top)
    button.click_input(button='right')
    def option(label):
        for h in own_handles(r.proc.pid):
            if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h).startswith('WindowsForms10.Window'):
                for b in UI.window(handle=h).descendants(control_type='MenuItem'):
                    if b.element_info.name==label:return b
    eventually(lambda:option('Notifications'),4).click_input()
    eventually(lambda:option(name),4).click_input()
    time.sleep(.32)
def native(r):
    with backdrop():
        menu_option(r,'Windows notification')
        settings=r.profile/'notifications.json';assert json.loads(settings.read_text())['native']
        r.restart()
        i=r.send('PasteboundQA-Native.png')
        try:
            payload,=eventually(lambda:r.notices(i['key']),8)
            xml=ET.fromstring(payload);actions=[a.get('content') for a in xml.iter('action')]
            assert actions==['Copy image','Save to Pictures'] and xml.find('.//image') is not None
            r.send('PasteboundQA-Native.png',id=i['id']);time.sleep(.5)
            assert not r.pop() and len(r.notices(i['key']))==1
            # Clear this test notification before using the tray beneath it.
            clear_test_notices(r.home);away();time.sleep(.7)
            menu_option(r,'Pastebound popup')
            assert not json.loads(settings.read_text())['native']
            r.send('PasteboundQA-Native.png',id=i['id']);none(r,i)
            report('native',mode='Windows',traySelectionPersisted=True,custom=0,nativeRecords=1,buttons=actions,
                retry='same single notification',switchToPopup='no replay')
        finally:clear_test_notices(r.home)
def pixels(r):
    with backdrop(),ClipboardGuard() as guard:
        source=Image.open(io.BytesIO(PNG)).convert('RGB').crop((0,0,440,320));exif=Image.Exif();exif[274]=6
        stream=io.BytesIO();source.save(stream,'JPEG',quality=92,exif=exif);data=stream.getvalue()
        r.send('Upright.jpg',data);h=open_popup(r)
        assert USER.OpenClipboard(guard.window)
        try:
            click(h,'Copy');time.sleep(.75)
        finally:USER.CloseClipboard()
        eventually(lambda:'Couldn’t copy' in label(h),3)
        click(h,'Copy');eventually(lambda:label(h)=='Press Ctrl+V to paste');guard.mark()
        img=ImageGrab.grabclipboard();assert img.size==(320,440)
        err=ImageStat.Stat(ImageChops.difference(img.convert('RGB'),ImageOps.exif_transpose(Image.open(io.BytesIO(data))))).mean
        assert max(err)<2
        click(h,'Save');eventually((r.pictures/'Upright.jpg').exists)
        assert (r.pictures/'Upright.jpg').read_bytes()==data
        report('upright',blockedClipboardRetry=True,encoded=[440,320],exif=6,copied=img.size,meanRGBError=err,savedBytesMatch=True)
def retry(r):
    r.restart(quiet=True)
    id=str(uuid.uuid4())
    def post(_):return r.send('Burst.png',id=id)['key']
    with ThreadPoolExecutor(max_workers=2) as pool:values=list(pool.map(post,range(16)))
    assert len(set(values))==1 and len(r.items())==1
    res=r.s.post(r.origin+'/api/photos/'+str(uuid.uuid4()),data=PNG,headers={'X-Pastebound':'1','X-Photo-SHA256':'0'*64,'X-Photo-Name':'Bad.png'},timeout=8)
    assert res.status_code==422 and not list((r.profile/'incoming').iterdir())
    report('retry',clients=2,pngRequests=16,receipts=1,badDigest=422,incomingEmpty=True)
def interrupt(r):
    r.restart(quiet=True)
    id=str(uuid.uuid4());path='/api/photos/'+id;digest=hashlib.sha256(PNG).hexdigest()
    headers={'X-Pastebound':'1','X-Photo-SHA256':digest,'X-Photo-Name':'Resume.png'}
    assert requests.post(r.origin+path,headers=headers,verify=str(r.cert),data=PNG,timeout=6).status_code==401
    context=ssl.create_default_context(cafile=str(r.cert))
    with context.wrap_socket(socket.create_connection(('127.0.0.1',r.port)),server_hostname='127.0.0.1') as sock:
        req=f'POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{r.port}\r\nContent-Length: {len(PNG)}\r\nCookie: __Host-pastebound={r.s.cookies["__Host-pastebound"]}\r\n'
        req+=''.join(f'{k}: {v}\r\n' for k,v in headers.items())+'\r\n'
        sock.sendall(req.encode()+PNG[:4096]);eventually(lambda:list((r.profile/'incoming').glob('stage-*')))
        r.stop()
    r.start();r.wait();assert not r.items() and not list((r.profile/'incoming').iterdir())
    item=r.send('Resume.png',id=id);assert r.send('Resume.png',id=id)==item and len(r.items())==1
    assert (r.profile/'received'/item['key']/'original.png').read_bytes()==PNG
    bad=PNG+b'x';headers['X-Photo-SHA256']=hashlib.sha256(bad).hexdigest()
    assert r.s.post(r.origin+path,headers=headers,data=bad,timeout=8).status_code==409
    report('interruption',unpaired=401,bytesBeforeKill=4096,partialItemsAfterRestart=0,stagingEmpty=True,retries=2,receipts=1,conflict=409)
if __name__=='__main__':
    for task in sys.argv[1:] or ['queue','access','session','dnd','native','pixels','retry','interrupt']:
        print('Testing',task)
        with trial() as r:
            r.pair();r.restart();globals()[task](r)
