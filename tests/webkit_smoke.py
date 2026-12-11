"""Desktop WebKit compatibility. Never request a physical camera or install a root into Windows."""
import uuid
from playwright.sync_api import sync_playwright,expect
from windows_support import *

with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp,sync_playwright() as pw:
    home=pathlib.Path(temp);r=Receiver(home);browser=None
    try:
        r.start();url,_=r.qr();r.spki()  # Validate the real chain against this run's root separately.
        browser=pw.webkit.launch();ctx=browser.new_context(ignore_https_errors=True,viewport={'width':414,'height':896},reduced_motion='reduce')
        ctx.add_init_script("""Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:()=>Promise.reject(new DOMException('Camera denied in test','NotAllowedError'))}})""")
        page=ctx.new_page();page.goto(url);expect(page.get_by_label('This phone’s name')).to_be_visible();page.keyboard.press('Tab')
        expect(page.get_by_label('This phone’s name')).to_be_focused();page.keyboard.type('WebKit QA')
        page.keyboard.press('Tab');expect(page.get_by_role('button',name='Pair with',exact=False)).to_be_focused();page.keyboard.press('Enter')
        expect(page.get_by_role('button',name='Try camera again')).to_be_visible()
        assert 'Allow Camera' in page.locator('#camera-message').inner_text()
        raw=io.BytesIO();Image.open(ROOT/'tests/fixtures/astronaut.png').convert('RGB').save(raw,'JPEG')
        data=raw.getvalue();digest=hashlib.sha256(data).hexdigest();id=str(uuid.uuid4())
        page.evaluate("""async ([b64,sha256,id])=>{const bytes=Uint8Array.from(atob(b64),ch=>ch.charCodeAt(0)).buffer;
            await new Promise((resolve,reject)=>{const op=indexedDB.open('pastebound',1);op.onsuccess=()=>{const tx=op.result.transaction('state','readwrite');
            tx.objectStore('state').put({bytes,type:'image/jpeg',id,sha256,name:'WebKit-QA.jpg'},'draft');tx.oncomplete=()=>resolve();tx.onerror=()=>reject(Error(tx.error?.message||'WebKit draft write failed'));tx.onabort=()=>reject(Error(tx.error?.message||'WebKit draft write aborted'));};});}""",[base64.b64encode(data).decode(),digest,id])
        page.reload();expect(page.get_by_role('button',name='Send photo',exact=True)).to_be_visible()
        for w in [375,414,649,650,1440]:
            page.set_viewport_size({'width':w,'height':896});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.set_viewport_size({'width':375,'height':812});page.evaluate("document.documentElement.style.fontSize='200%'")
        assert page.evaluate("document.querySelector('#retake').getBoundingClientRect().right<=document.querySelector('#shutter').getBoundingClientRect().left")
        page.get_by_role('button',name='Send photo',exact=True).focus();page.keyboard.press('Enter')
        expect(page.locator('#status')).to_have_attribute('data-kind','success',timeout=12000)
        assert len(r.items())==1 and r.items()[0]['sha256']==digest
        result={'engine':'Playwright desktop WebKit '+browser.version,'physicalIOS':False,'input':'seeded JPEG in IndexedDB, camera denial simulated',
                'certificate':'scoped browser test exception, separate Python TLS chain check passed','keyboardPairAndSend':True,'cameraDeniedRecoveryShown':True,
                'draftRestoredAndAcknowledged':True,'widthsWithoutHorizontalOverflow':[375,414,649,650,1440],'retakeAndSendSeparateAt200Percent':True}
        (EVIDENCE/'webkit-run.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    finally:
        if browser:browser.close()
        r.stop();clear_test_notices(home)
