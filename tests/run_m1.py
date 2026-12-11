"""Run against the published Windows executable in an interactive Windows desktop session."""
import io,json,sys,time,traceback,uuid
from urllib.parse import parse_qs,urlsplit,unquote
from xml.etree import ElementTree
from PIL import ImageGrab,ImageOps,ImageChops,ImageStat
from playwright.sync_api import sync_playwright,expect
from windows_support import *
from desktop_actions import Paint,click_notice,open_from_tray

def main():
    EVIDENCE.mkdir(parents=True,exist_ok=True);report={'windows':platform.platform(),'iPhone':None,'checks':{},'errors':{}}
    def record(name,data):
        report['checks'][name]=data;print('Verified',name,flush=True)
    def attempt(name,fn):
        try:fn()
        except Exception as ex:
            report['errors'][name]=type(ex).__name__+' '+str(ex);traceback.print_exc()
    def save():
        (EVIDENCE/'windows-run.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp,sync_playwright() as pw,ClipboardGuard() as clip:
        home=pathlib.Path(temp);r=Receiver(home);paint=None;browser=None
        try:
            clear_test_notices(home)
            r.start();code,trust=r.qr();pin=r.spki();report['tls']=r.tls
            origin=r.origin;verify=str(r.cert);fixture=(ROOT/'tests/fixtures/astronaut.png').read_bytes()
            def head(data,name):return {'X-Pastebound':'1','X-Photo-Name':name,'X-Photo-SHA256':hashlib.sha256(data).hexdigest(),'Content-Type':'application/octet-stream'}
            api=origin+'/api/photos/'
            unauthorized=requests.post(api+str(uuid.uuid4()),data=fixture,headers=head(fixture,'sample.png'),verify=verify,timeout=5)
            assert unauthorized.status_code==401 and not r.items()
            flags=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--use-file-for-fake-video-capture='+str(create_camera(home)),'--ignore-certificate-errors-spki-list='+pin]
            browser=pw.chromium.launch(channel='msedge',headless=True,args=flags);report['browser']='Microsoft Edge '+browser.version
            ctx=browser.new_context(viewport={'width':375,'height':812},reduced_motion='reduce',permissions=['camera'],device_scale_factor=1)
            page=ctx.new_page();page.goto(code);page.get_by_label('This phone’s name').fill('Test camera')
            page.get_by_role('button',name='Pair with',exact=False).click()
            expect(page.get_by_role('button',name='Take photo',exact=True)).to_be_enabled(timeout=15000)
            page.evaluate('navigator.serviceWorker.ready.then(()=>true)')
            cookies={c['name']:c['value'] for c in ctx.cookies()};assert '__Host-pastebound' in cookies
            invite=parse_qs(urlsplit(code).fragment)['pair'][0]
            replay=requests.post(origin+'/api/pair',json={'invite':invite,'name':'replay'},headers={'X-Pastebound':'1'},verify=verify,timeout=5)
            assert replay.status_code==403
            assert requests.get(trust,timeout=4).status_code==404
            r.stop();r.start()
            eventually(lambda:requests.get(origin+'/api/device',cookies=cookies,verify=verify,timeout=1).ok,15)
            assert r.spki()==pin and page.evaluate("fetch('/api/device').then(r=>r.status)")==200
            record('Pair',{'renderedQRsDecoded':2,'rootFingerprintMatched':True,'unpairedUpload':401,'usedInvite':403,'sameTlsKeyAfterProcessRestart':True,'samePhoneCookieAfterProcessRestart':200})
            r.open_recent();main_hwnd=app_window(r.proc.pid,'Pastebound');win32gui.SendMessage(main_hwnd,win32con.WM_CLOSE,0,0)
            assert not win32gui.IsWindowVisible(main_hwnd)
            page.get_by_role('button',name='Take photo',exact=True).click();page.get_by_role('button',name='Send photo',exact=True).wait_for()
            page.screenshot(path=EVIDENCE/'sender-375.png')
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            page.get_by_role('button',name='Retake',exact=True).click();page.get_by_role('button',name='Undo retake').click()
            assert page.get_by_role('button',name='Send photo',exact=True).evaluate('e=>document.activeElement===e')
            page.set_viewport_size({'width':1440,'height':900});page.screenshot(path=EVIDENCE/'sender-1440.png')
            page.evaluate("document.documentElement.style.fontSize='200%'");page.set_viewport_size({'width':375,'height':812})
            assert page.evaluate("getComputedStyle(document.documentElement).fontSize")== '32px'
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.reload();page.get_by_role('button',name='Send photo',exact=True).wait_for()
            try:paint=Paint(home)
            except Exception as ex:report['errors']['Paint launch']=str(ex)
            assert not r.pictures.exists()
            seq=USER.GetClipboardSequenceNumber();page.get_by_role('button',name='Send photo',exact=True).click()
            expect(page.locator('#status')).to_have_attribute('data-kind','success',timeout=15000)
            items=r.items();assert len(items)==1;item=items[0];name=item['fileName']
            assert USER.GetClipboardSequenceNumber()==seq and not r.pictures.exists() and not win32gui.IsWindowVisible(main_hwnd)
            payloads=eventually(lambda:r.notices(item['key']),7);assert len(payloads)==1
            xml=ElementTree.fromstring(payloads[0]);buttons=[n.get('content') for n in xml.iter('action')]
            assert buttons==['Copy image','Save to Pictures']
            thumb=xml.find('.//image');assert thumb is not None and 'thumbnail.png' in thumb.get('src','')
            with Image.open(r.profile/'received'/item['key']/'thumbnail.png') as t:thumbsize=t.size
            record('Receive',{'windowsNotificationRecords':len(payloads),'buttons':buttons,'thumbnailPixels':thumbsize,'receivedImagePixels':[item['width'],item['height']],'clipboardSequenceUnchanged':True,'picturesAbsentAfterArrival':True,'mainWindowHidden':True,'sha256':item['sha256']})
            record('Sender layout',{'widths':[375,1440],'textEnlargement':'200% at 375 px, no horizontal overflow','retakeUndoRestoredFocus':True,'reducedMotion':page.evaluate("matchMedia('(prefers-reduced-motion:reduce)').matches")})
            def paste_check():
                assert paint,'Could not launch a fresh Paint document'
                assert win32gui.GetForegroundWindow()==paint.hwnd
                via=click_notice(name,'Copy image');eventually(lambda:USER.GetClipboardSequenceNumber()!=seq,5);clip.mark()
                fg=win32gui.GetForegroundWindow()
                report['copyObservation']={'surface':via,'paintForeground':fg==paint.hwnd,'receiverForeground':bool(fg and win32process.GetWindowThreadProcessId(fg)[1]==r.proc.pid),'foregroundClass':win32gui.GetClassName(fg) if fg else None}
                print('Copy observation',report['copyObservation'],flush=True)
                time.sleep(.45)
                returned=win32gui.GetForegroundWindow()==paint.hwnd
                if not returned and via=='Notification Center':
                    # Keep an independent, honestly labelled paste record if the flyout had focus.
                    paint.focus()
                else:assert returned,'The live banner did not return to Paint'
                image=ImageGrab.grabclipboard();assert isinstance(image,Image.Image)
                assert image.size==(item['width'],item['height'])
                paint.paste();paint.save();time.sleep(.25);painted(paint.hwnd).save(EVIDENCE/'paint-paste.png')
                with Image.open(paint.file) as saved:
                    assert saved.size==image.size
                    error=ImageStat.Stat(ImageChops.difference(saved.convert('RGB'),image.convert('RGB'))).mean
                    print('Paint saved vs clipboard mean absolute RGB error',error,flush=True)
                    assert max(error)<2,'Pasted document differs materially from clipboard pixels'
                record('Copy',{'actionSurface':via,'clipboardPixels':list(image.size),'paintKeptFocus':returned,'receiverTookFocus':report['copyObservation']['receiverForeground'],'paste':'real Ctrl+V and Ctrl+S','meanAbsoluteChannelError':error,'screenshot':'paint-paste.png','camera':'virtual test camera'})
            attempt('Copy action in Windows',paste_check)
            def upload(data,id,name):
                return requests.post(api+id,headers=head(data,name),data=data,verify=verify,cookies=cookies,timeout=8)
            def save_check():
                save_name='Collision-'+str(uuid.uuid4())[:8]+'.jpg'
                r.pictures.mkdir(parents=True,exist_ok=True);old=r.pictures/save_name;old.write_bytes(b'Pastebound QA collision sentinel')
                # Use a second receipt for a new notification. Same original name and bytes exercise the collision.
                received=(r.profile/'received'/item['key']/('original.'+item['format'])).read_bytes()
                result=upload(received,str(uuid.uuid4()),save_name);assert result.ok,result.text
                via=click_notice(save_name,'Save to Pictures')
                dest=old.with_name(old.stem+' (2)'+old.suffix);eventually(dest.exists,5)
                assert old.read_bytes()==b'Pastebound QA collision sentinel' and dest.read_bytes()==received
                record('Save notification',{'actionSurface':via,'originalUnchanged':True,'existingFilePreserved':True,'savedAs':dest.name,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
            attempt('Save action in Windows',save_check)
            def recover_check():
                path=ROOT/'tests/fixtures/astronaut.png';data=path.read_bytes();idh=str(uuid.uuid4());name='Recovered-'+idh[:8]+'.png'
                response=upload(data,idh,name);assert response.ok,(response.status_code,response.text)
                tile=next(x for x in r.items() if x['id']==idh);eventually(lambda:r.notices(tile['key']))
                open_from_tray(r.proc.pid);hw=eventually(lambda:app_window(r.proc.pid,'Pastebound'))
                assert any(name in x.window_text() for x in UI.window(handle=hw).descendants(control_type='ListItem'))
                press(hw,'Save to Pictures');saved=r.pictures/name;eventually(saved.exists)
                assert saved.read_bytes()==data
                labels=[win32gui.GetWindowText(h) for h in children(hw)]
                assert any(pathlib.Path(s[9:]).samefile(saved) for s in labels if s.startswith('Saved to '))
                before=USER.GetClipboardSequenceNumber();press(hw,'Copy image');eventually(lambda:USER.GetClipboardSequenceNumber()!=before);clip.mark()
                image=ImageGrab.grabclipboard();assert isinstance(image,Image.Image) and image.size==(512,512)
                with Image.open(path) as expected:assert max(ImageStat.Stat(ImageChops.difference(image.convert('RGB'),expected.convert('RGB'))).mean)<1
                painted(hw).save(EVIDENCE/'recent-photos.png');win32gui.SendMessage(hw,win32con.WM_CLOSE,0,0)
                record('Recover',{'surface':'system tray > Recent photos','item':'PNG from missed notification','copyPixels':image.size,'savedBytesMatch':True,'fullSavedPathShown':True})
            attempt('Recovery from tray',recover_check)
            def orientation():
                im=Image.open(ROOT/'tests/fixtures/astronaut.png').crop((0,0,440,320));exif=Image.Exif();exif[274]=6
                stream=io.BytesIO();im.save(stream,'JPEG',exif=exif,quality=92);data=stream.getvalue();identifier=str(uuid.uuid4())
                assert upload(data,identifier,'Turned.jpg').ok
                r.open_recent();hw=app_window(r.proc.pid,'Pastebound');UI.window(handle=hw).child_window(title='Turned.jpg',control_type='ListItem').select();press(hw,'Copy image');clip.mark()
                img=ImageGrab.grabclipboard().convert('RGB');expected=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
                assert img.size==expected.size==(320,440)
                diff=ImageStat.Stat(ImageChops.difference(img,expected)).mean;assert max(diff)<2
                press(hw,'Save to Pictures');file=r.pictures/'Turned.jpg';assert file.read_bytes()==data
                win32gui.SendMessage(hw,win32con.WM_CLOSE,0,0)
                record('EXIF orientation',{'tag':6,'encoded':[440,320],'clipboard':img.size,'meanAbsoluteChannelError':diff,'savedOriginalHashMatches':True})
            attempt('EXIF orientation',orientation)
            def retry():
                page.get_by_role('button',name='Take another').click();page.get_by_role('button',name='Take photo',exact=True).click()
                page.get_by_role('button',name='Send photo').wait_for();count=len(r.items())
                r.stop();page.get_by_role('button',name='Send photo').click();page.get_by_role('button',name='Retry send').wait_for()
                assert 'Received by' not in page.locator('#status').inner_text()
                page.reload();page.get_by_role('button',name='Send photo').wait_for()
                assert page.locator('#preview').is_visible();r.start()
                eventually(lambda:requests.get(origin+'/api/device',cookies=cookies,verify=verify,timeout=1).ok,12)
                # Let the real receiver commit. Drop only the reply so the sender cannot know the result.
                def lose_ack(route):
                    req=route.request
                    resp=requests.post(req.url,headers={k:v for k,v in req.headers.items() if k.startswith('x-') or k=='content-type'},data=req.post_data_buffer,verify=verify,cookies=cookies,timeout=8)
                    assert resp.ok;route.abort('failed')
                page.route('**/api/photos/*',lose_ack,times=1)
                page.get_by_role('button',name='Send photo').click();page.get_by_role('button',name='Retry send').wait_for()
                assert len(r.items())==count+1 and 'Received by' not in page.locator('#status').inner_text()
                page.get_by_role('button',name='Retry send').click();expect(page.locator('#status')).to_have_attribute('data-kind','success',timeout=12000)
                assert len(r.items())==count+1
                record('Retry sender',{'receiverOffline':'shot retained after page reload','ackDroppedAfterCommit':True,'earlySuccess':False,'newReceiptsAfterRetry':1})
            attempt('Retry sender',retry)
            def partial():
                id=str(uuid.uuid4());before=len(r.items());hdr=head(fixture,'Interrupted.png');context=ssl.create_default_context(cafile=verify)
                sock=context.wrap_socket(socket.create_connection(('127.0.0.1',r.port)),server_hostname='127.0.0.1')
                request=f'POST /api/photos/{id} HTTP/1.1\r\nHost: 127.0.0.1:{r.port}\r\nContent-Length: {len(fixture)}\r\nCookie: __Host-pastebound={cookies["__Host-pastebound"]}\r\n'+''.join(f'{k}: {v}\r\n' for k,v in hdr.items())+'\r\n'
                sock.sendall(request.encode()+fixture[:4096]);eventually(lambda:list((r.profile/'incoming').glob('stage-*')))
                r.stop();sock.close();r.start();eventually(lambda:requests.get(origin+'/api/device',cookies=cookies,verify=verify,timeout=1).ok,12)
                assert len(r.items())==before and not list((r.profile/'incoming').iterdir())
                assert upload(fixture,id,'Interrupted.png').ok and upload(fixture,id,'Interrupted.png').ok and len(r.items())==before+1
                conflicting=upload(fixture+b'x',id,'Changed.png');assert conflicting.status_code==409
                broken=upload(b'incomplete image',str(uuid.uuid4()),'broken.png');assert broken.status_code==415
                record('Interrupted body',{'bytesBeforeProcessKill':4096,'partialReceipts':0,'stagingCleanAfterRestart':True,'newReceiptsAfterTwoRetries':1,'conflictingID':409,'undecodableImage':415})
            attempt('Interrupted body',partial)
        finally:
            if browser:browser.close()
            if paint:paint.close()
            if (r.profile/'receiver.log').exists():print((r.profile/'receiver.log').read_text()[-2400:],flush=True)
            r.stop();save();clear_test_notices(home)
    return int(bool(report['errors']))
if __name__=='__main__':sys.exit(main())
