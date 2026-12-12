"""Headless Edge, synthetic camera, disposable browser storage and loopback HTTPS."""
from lab import *
import sys,base64
from playwright.sync_api import sync_playwright,expect
from cryptography import x509
from cryptography.hazmat.primitives import serialization
def pin(r):
    with ssl.create_default_context(cafile=str(r.cert)).wrap_socket(
            socket.create_connection(('127.0.0.1',r.port),timeout=8),server_hostname='127.0.0.1') as tls:
        leaf=x509.load_der_x509_certificate(tls.getpeercert(True))
        obj=leaf.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
        return base64.b64encode(hashlib.sha256(obj).digest()).decode()
def run(version):
    report={};filename='sender-'+version
    def record(name,condition):
        report[name]='Passed' if condition else 'Failed';dump(filename,report)
    with receiver(version,False) as r,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,channel='msedge',args=[
            '--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--disable-background-networking','--ignore-certificate-errors-spki-list='+pin(r)])
        ctx=browser.new_context(permissions=['camera'],viewport={'width':375,'height':812},reduced_motion='reduce')
        report.update(engine='Headless Microsoft Edge '+browser.version,physicalPhone=False)
        page=ctx.new_page();page.set_default_timeout(8000)
        b=page.locator('#shutter')
        def mode(m):expect(b).to_have_attribute('data-mode',m,timeout=8000)
        page.goto(r.origin+'/#pair='+r.cmd('pair')['invite'])
        page.locator('#pair').click();expect(b).to_be_visible();expect(b).to_be_enabled()
        page.evaluate('navigator.serviceWorker.ready.then(()=>true)')
        b.click();mode('send');photo=page.evaluate('draft.id')
        r.stop();b.click();mode('retry');page.reload(wait_until='domcontentloaded');mode('send')
        record('offline reload retains transfer',page.evaluate('draft.id')==photo)
        r.start()
        def tamper(route):
            info={'receiver':os.environ.get('COMPUTERNAME'),'status':'received','bytes':1,'id':photo,'sha256':'0'*64}
            route.fulfill(status=200,json=info)
        page.route('**/api/photos/*',tamper,times=1)
        b.click();mode('retry');record('mismatched receipt refused',not r.items() and page.evaluate('draft.id')==photo)
        cookies={d['name']:d['value'] for d in ctx.cookies()}
        def submit(route):
            req=route.request
            resp=r.session.post(req.url,headers={k:v for k,v in req.headers.items() if k.startswith('x-') or k=='content-type'},
                data=req.post_data_buffer,cookies=cookies,timeout=10)
            check(resp.ok,'Test transfer failed')
            return resp.json()
        def lost(route):
            submit(route);route.abort('failed')
        page.route('**/api/photos/*',lost,times=1)
        b.click();mode('retry')
        record('lost reply retains ID after commit',len(r.items())==1 and page.evaluate('draft.id')==photo)
        b.click();mode('done')
        record('single acknowledgement after retry',len(r.items())==len(r.cmd('alerts'))==1)
        files=page.evaluate("async()=>Promise.all((await caches.keys()).map(async k=>(await (await caches.open(k)).keys()).map(q=>new URL(q.url).pathname)))")
        record('only static assets cached',bool(files) and all(set(group)<=set(['/','/style.css','/manifest.webmanifest','/mark.svg','/icon.png','/sender.js']) for group in files))
        def take():
            if page.evaluate("mode==='done'"):b.click()
            else:page.locator('#retake').click()
            expect(b).to_be_enabled();b.click();mode('send')
        take()
        # Another tab replaces the draft between commit and delivery of the response.
        replacement=str(uuid.uuid4())
        def race(route):
            ack=submit(route)
            page.evaluate("async id=>{const d=await read('draft');await write('draft',{...d,id},d.id)}",replacement)
            route.fulfill(status=200,json=ack)
        page.route('**/api/photos/*',race,times=1)
        b.click();expect(b).not_to_have_attribute('data-mode','sending')
        record('newer local draft survives acknowledgement',page.evaluate("read('draft').then(d=>d.id)") == replacement)
        record('no stale retry after acknowledged ID changes',page.evaluate('id=>mode==="send" && draft.id===id',replacement))
        page.reload();mode('send')
        page.evaluate("async()=>{const d=await read('draft');await write('draft',null,d.id)}")
        before=len(r.items());b.click();expect(b).not_to_have_attribute('data-mode','sending')
        record('already removed draft not resent',before==len(r.items()))
        page.evaluate("async()=>await write('device',{receiver:'Old PC name'})")
        page.reload();expect(b).to_be_enabled()
        page.evaluate('checkPC()')
        record('authenticated name refreshed',page.evaluate('device.receiver')==os.environ['COMPUTERNAME'])
        browser.close()
    print(report);return 'Failed' in report.values()
if __name__=='__main__':sys.exit(run(sys.argv[1]))
