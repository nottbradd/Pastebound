"""Browser capture, layout and recovery against the published M1 and M1.5 executables."""
from opal_support import *
from playwright.sync_api import sync_playwright,expect
from PIL import ImageOps
import sys

def camera(home):
    source=os.environ.get('PASTEBOUND_COFFEE')
    if not source:return create_camera(home)
    # CC0 scikit-image coffee. Frame the virtual camera vertically, as in the design study.
    frame=ImageOps.fit(Image.open(source).convert('RGB'),(408,520),centering=(.46,.5))
    y,u,v=frame.convert('YCbCr').split()
    payload=y.tobytes()+u.resize((204,260)).tobytes()+v.resize((204,260)).tobytes()
    path=home/'coffee.y4m';path.write_bytes(b'YUV4MPEG2 W408 H520 F25:1 Ip A1:1 C420jpeg\nFRAME\n'+payload);return path

def edge(pw,r,record=False):
    code,_=r.qr()
    browser=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
        '--use-file-for-fake-video-capture='+str(camera(r.home)),'--ignore-certificate-errors-spki-list='+r.spki()])
    size={'width':414,'height':896}
    opts={'record_video_dir':r.home,'record_video_size':size} if record else {}
    ctx=browser.new_context(viewport=size,permissions=['camera'],is_mobile=True,has_touch=True,**opts)
    p=ctx.new_page();p.set_default_timeout(12000);p.goto(code)
    p.locator('#device-name').fill('iPhone 11');p.locator('#pair').click()
    expect(p.locator('#shutter')).to_be_visible(timeout=16000)
    expect(p.locator('#shutter')).to_be_enabled(timeout=16000)
    p.evaluate('navigator.serviceWorker.ready.then(()=>true)')
    r.s=requests.Session();r.s.verify=str(r.cert);r.s.trust_env=False
    r.s.cookies.update({c['name']:c['value'] for c in ctx.cookies()})
    assert '__Host-pastebound' in r.s.cookies
    r.wait()
    return browser,ctx,p
def mode(page,value):expect(page.locator('#shutter')).to_have_attribute('data-mode',value,timeout=12000)
def snap(p,name,full=False):p.screenshot(path=EVIDENCE/(name+'.png'),full_page=full)
def screen(p):
    return p.evaluate("""()=>({width:innerWidth,doc:document.documentElement.scrollWidth,
        touch:[...document.querySelectorAll('button:not([hidden])')].filter(b=>b.getClientRects().length).every(b=>b.offsetHeight>=44&&b.offsetWidth>=44),
        separate:document.querySelector('#retake').getBoundingClientRect().right<=document.querySelector('#shutter').getBoundingClientRect().left})""")
def layouts():
    with trial() as r, sync_playwright() as pw:
        browser,ctx,p=edge(pw,r)
        h=eventually(r.main);close_button=control(h,'Close');close_button.invoke();eventually(lambda:not r.main())
        shutter=p.locator('#shutter');expect(p.locator('#link-state')).to_have_text('Connected')
        p.wait_for_timeout(420);snap(p,'viewfinder')
        assert p.locator('#guides').evaluate('g=>g.offsetWidth>300&&g.offsetHeight>350')
        p.evaluate("""()=>document.querySelector('#video').srcObject.getVideoTracks()[0].dispatchEvent(new Event('ended'))""")
        expect(shutter).to_be_disabled();assert not r.items()
        p.locator('#start').click();expect(shutter).to_be_enabled()
        shutter.click();mode(p,'send');p.wait_for_timeout(350);snap(p,'review')
        sizes=[]
        for width,height in [(320,568),(350,640),(375,812),(414,896),(844,390),(1440,900)]:
            p.set_viewport_size({'width':width,'height':height})
            s=screen(p);sizes.append(s);print(s)
            if width in (375,1440):snap(p,'review-'+str(width))
            assert s['width']==s['doc'] and s['touch'] and s['separate']
        p.set_viewport_size({'width':375,'height':812});p.evaluate("document.documentElement.style.fontSize='200%'")
        large=screen(p);snap(p,'review-200',True);assert large['width']==large['doc'] and large['separate']
        p.emulate_media(reduced_motion='reduce');p.locator('#retake').click()
        expect(shutter).to_be_enabled();p.locator('#undo').click();mode(p,'send');expect(shutter).to_be_focused()
        p.evaluate("document.documentElement.style.fontSize='100%'")
        p.keyboard.press('Shift+Tab');expect(p.locator('#retake')).to_be_focused()
        p.keyboard.press('Tab');expect(shutter).to_be_focused()
        p.evaluate("()=>{window.moves=[];const original=Element.prototype.animate;Element.prototype.animate=function(...args){window.moves.push(this.id);return original.apply(this,args)}}")
        p.keyboard.press('Enter');mode(p,'done');assert p.evaluate('window.moves.length')==0
        assert len(r.items())==1;browser.close()
        results={'camera':'virtual Edge','endedDisabledShutter':True,'reacquired':True,'noAutomaticReceipt':True,'keyboardRetakeUndoSend':True,
                'viewports':sizes,'text200':large,'reducedMotionAnimationCalls':0}
        (EVIDENCE/'layout.json').write_text(json.dumps(results,indent=2)+'\n')
def upgrade():
    with trial(M1) as r,sync_playwright() as pw:
        browser,ctx,p=edge(pw,r);pin=r.spki()
        first=r.send('PasteboundQA-Original.png')
        eventually(lambda:r.notices(first['key']),8)
        try:
            original=r.profile/'received'/first['key']/'original.png'
            assert original.read_bytes()==PNG
            p.locator('#shutter').click();p.get_by_role('button',name='Send photo',exact=True).wait_for()
            old=p.evaluate("draft.id")
            r.restart(quiet=True);assert r.spki()==pin and original.read_bytes()==PNG
            p.reload();p.evaluate('navigator.serviceWorker.ready.then(r=>r.update()).then(()=>true)')
            p.wait_for_timeout(950);p.reload();mode(p,'send')
            assert p.evaluate("draft.id")==old and p.locator('#ring').count()==1
            r.stop();p.locator('#shutter').click();mode(p,'retry')
            assert p.evaluate("draft.id")==old and len(r.items())==1
            p.reload(wait_until='domcontentloaded');mode(p,'send');assert p.evaluate("draft.id")==old
            snap(p,'offline')
            r.start();r.wait();assert r.spki()==pin
            def lose_ack(route):
                request=route.request
                response=r.s.post(request.url,headers={k:v for k,v in request.headers.items() if k.startswith('x-') or k=='content-type'},
                                    data=request.post_data_buffer,timeout=9)
                assert response.ok
                route.abort('failed')
            p.route('**/api/photos/*',lose_ack,times=1)
            p.locator('#shutter').click();mode(p,'retry');assert len(r.items())==2 and p.evaluate("draft.id")==old
            p.locator('#shutter').click();mode(p,'done');assert len(r.items())==2 and not r.pop()
            r.restart(M1);assert r.spki()==pin and original.read_bytes()==PNG
            assert len(r.items())==2 and r.send(first['fileName'],id=first['id'])['key']==first['key']
            r.restart();assert r.spki()==pin and len(r.items())==2
            assert not r.pop()
            data={'sequence':['M1','M1.5','M1','M1.5'],'testProfile':True,'cookieAcceptedEveryBoot':True,
                'sameTLSKey':True,'m1OriginalIntact':True,'oldDraftIdPreserved':True,'offlineReload':True,'droppedAcknowledgmentAfterCommit':True,
                'newReceiptsAfterRetry':1,'replayedBanners':0}
            print(data);(EVIDENCE/'upgrade.json').write_text(json.dumps(data,indent=2)+'\n')
        finally:
            browser.close()
            oldexe=w.EXE
            try:w.EXE=M1;clear_test_notices(r.home)
            finally:w.EXE=oldexe
if __name__=='__main__':
    for task in sys.argv[1:] or ['layouts','upgrade']:globals()[task]()
