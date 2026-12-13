"""Real sender update and rollback on one disposable profile and TLS origin."""
from sender import *

def run():
    result={}
    candidate=6
    rc1="--rc1" in sys.argv
    baseline=5 if rc1 else 3
    priorSource=".work/engineering/rc1-source/src/Pastebound" if rc1 else ".work/engineering/before"
    def verify(name,ok):
        result[name]='Passed' if ok else 'Failed'
        print(name,result[name],flush=True)
        dump('migration-rc1' if rc1 else 'migration',result)
        check(ok,name)
    with receiver('rc1' if rc1 else 'before',False) as r,sync_playwright() as pw:
        before=r.dll
        after=before.parent.parent/'lab-after'/'Lab.dll'
        root=r.root_hash
        browser=pw.chromium.launch(headless=True,channel='msedge',args=[
            '--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--disable-background-networking','--ignore-certificate-errors-spki-list='+pin(r)])
        ctx=browser.new_context(permissions=['camera'],viewport={'width':375,'height':812},reduced_motion='reduce')
        page=ctx.new_page();page.set_default_timeout(10000)
        page.goto(r.origin+'/#pair='+r.cmd('pair')['invite'])
        page.locator('#pair').click()
        b=page.locator('#shutter')
        def mode(m):
            expect(b).to_have_attribute('data-mode',m)
            expect(b).to_be_enabled()
        mode('capture')
        page.evaluate('navigator.serviceWorker.ready.then(()=>true)')
        def cache(n):
            until(lambda:page.evaluate("""async n=>{
              const k=(await caches.keys()).filter(x=>x.startsWith('pastebound-shell-'));
              return k.length===1 && k[0]==='pastebound-shell-opal-'+n &&
                navigator.serviceWorker.controller?.state==='activated' &&
                !!(await (await caches.open(k[0])).match('/sender.js'));
            }""",n),15)
        cache(baseline)
        def shoot():
            if page.evaluate("mode==='done'"):b.press('Enter')
            mode('capture');b.press('Space');mode('send')
            return page.evaluate("({id:draft.id,hash:draft.sha256})")
        def send():
            b.press('Enter');mode('done')
            return page.evaluate("read('draft').then(v=>!v)")
        def state():
            return [(r.profile/f).read_bytes() for f in ('identity.dat','devices.json')]
        def switch(dll,n):
            r.stop();r.dll=dll;r.start()
            page.evaluate("navigator.serviceWorker.ready.then(reg=>reg.update()).then(()=>true)")
            cache(n)
            page.reload(wait_until='domcontentloaded',timeout=15000);mode('send')
            expected=(ROOT/('src/Pastebound' if n==candidate else priorSource)/'Sender/sender.js').read_bytes()
            got=page.evaluate("async()=>hex(await crypto.subtle.digest('SHA-256',await (await fetch('/sender.js')).arrayBuffer()))")
            check(page.evaluate("typeof recoveryControls==='function'")==(n==candidate),'Previous JS still running')
            if not rc1:check(page.evaluate("typeof savedShot==='function'")==(n==candidate),'Previous script still loaded')
            check(got==sha(expected),'Stale sender after worker activation')
            page.wait_for_function('connected===true')
        first=shoot();check(send(),'First send failed')
        keys=state()
        old=r.items()[0]
        oldBytes=r.path(old).read_bytes()
        second=shoot();switch(after,candidate)
        verify('upgrade retains credentials, TLS and pending shot',root==r.root_hash and keys==state() and
            page.evaluate("x=>draft.id===x.id&&draft.sha256===x.hash",second))
        verify('previous receipt still browsable',r.cmd('recent')['keys']==[old['key']] and sha(oldBytes)==first['hash'])
        # Reduced motion should bypass all Web Animations. Exercise real controls with key events.
        page.evaluate("()=>{window.starts=0;const a=Element.prototype.animate;Element.prototype.animate=function(...args){window.starts++;return a.apply(this,args)}}")
        page.keyboard.press('Tab')
        if not page.evaluate("document.activeElement.id==='retake'"):page.keyboard.press('Tab')
        expect(page.locator('#retake')).to_be_focused()
        focus=page.evaluate("getComputedStyle(document.activeElement).outlineStyle!=='none'")
        page.keyboard.press('Enter');mode('capture')
        page.locator('#undo').press('Enter');mode('send')
        verify('keyboard, focus indicator and undo preserve shot',focus and b.get_attribute('aria-label')=='Send photo' and
               page.evaluate("id=>draft.id===id&&document.activeElement.id==='shutter'",second['id']))
        verify('candidate sends RC1 draft' if rc1 else 'candidate sends M1.5 draft',send() and len(r.items())==2 and len(r.cmd('alerts'))==1)
        verify('reduced motion retains status without travel',page.evaluate("starts===0 && !document.querySelector('.flight') && document.getElementById('status').textContent.includes('Received')"))
        third=shoot()
        switch(before,baseline)
        verify('rollback retains credentials, TLS and candidate draft',root==r.root_hash and keys==state() and
            page.evaluate("x=>draft.id===x.id&&draft.sha256===x.hash",third))
        verify('rollback reads both receipts and completes send',r.cmd('recent')['count']==2 and send() and len(r.cmd('alerts'))==1)
        verify('unchanged originals, exactly three records',len(r.items())==3 and all(
            any(shot['id']==x['id'] and shot['hash']==sha(r.path(x).read_bytes()) for x in r.items()) for shot in (first,second,third)))
        browser.close()
if __name__=='__main__':run()
