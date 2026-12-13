"""Observe damaged-draft behavior across real loopback sender updates. No GUI launch."""
import sys,os,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/'tests/headless'))
os.environ['PASTEBOUND_LAB_EVIDENCE']=str(repo/'docs/rc2/evidence/final')
from lab import receiver,sha,check,dump,until
from sender import pin

def exercise(browser_engine,side):
    result={'destination':side}
    with receiver('after',False) as r:
        candidate=r.dll
        original=r.root_hash
        engine=browser_engine.launch(headless=True,channel='msedge',args=[
            '--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--disable-background-networking','--ignore-certificate-errors-spki-list='+pin(r)])
        ctx=engine.new_context(permissions=['camera'],viewport={'width':375,'height':812},reduced_motion='reduce')
        page=ctx.new_page()
        page.set_default_timeout(13000)
        button=page.locator('#shutter')
        def mode(value):
            expect(button).to_have_attribute('data-mode',value)
            expect(button).to_be_enabled()
        def body():
            return page.evaluate("""async()=>{
               const v=await read('draft');
               if(!v)return null;
               const hash=hex(await crypto.subtle.digest('SHA-256',v.bytes||await v.blob.arrayBuffer()));
               return [v.id,hash];
            }""")
        def switch(dll,cache):
            r.stop();r.dll=dll;r.start()
            check(r.root_hash==original,'TLS changed')
            page.evaluate('navigator.serviceWorker.ready.then(r=>r.update()).then(()=>true)')
            until(lambda:page.evaluate("""async version=>{
              const shells=(await caches.keys()).filter(x=>x.startsWith('pastebound-shell-'));
              return shells.length===1 && shells[0]==='pastebound-shell-opal-'+version
                && navigator.serviceWorker.controller?.state==='activated';
            }""",cache),15)
            page.reload(wait_until='domcontentloaded')
            mode('send')
            check(page.evaluate("typeof recoveryControls==='function'")==(cache==6),'Incorrect shell')
            page.wait_for_function('connected===true')
            check(body()==shot,'Switch lost pending draft')
        def drop(route):
            request=route.request
            check(request.url.startswith(r.origin+'/api/photos/'),'Expected loopback')
            headers={k:v for k,v in request.headers.items() if k.startswith('x-') or k=='content-type'}
            response=r.session.post(request.url,headers=headers,data=request.post_data_buffer,
                                    cookies={c['name']:c['value'] for c in ctx.cookies()},timeout=12)
            route.abort('failed')
            check(response.status_code==200,'No commit')
        def send(control):
            with page.expect_response(lambda res:'/api/photos/' in res.url) as res:
                control.press('Enter')
            return res.value.status
        page.goto(r.origin+'/#pair='+r.cmd('pair')['invite'])
        page.locator('#pair').click();mode('capture')
        page.evaluate('navigator.serviceWorker.ready.then(()=>true)')
        button.press('Space');mode('send')
        shot=body()
        page.route('**/api/photos/*',drop,times=1)
        button.press('Enter');mode('retry')
        rec,=r.items()
        file=r.path(rec)
        check(body()==shot and rec['id']==shot[0] and sha(file.read_bytes())==shot[1] and len(r.cmd('alerts'))==1,
              'Wrong initial commit')
        with file.open('r+b') as f:
            f.seek(52);value=f.read(1)[0];f.seek(52);f.write(bytes([value^1]))
        damaged=sha(file.read_bytes())
        check(send(button)==409,'Unsafe ordinary retry');mode('retry')
        expect(page.locator('#repair')).to_be_visible()
        older=repo/'.work/engineering'/('lab-'+side)/'Lab.dll'
        switch(older,5 if side=='rc1' else 3)
        response=send(button)
        mode('retry' if response==409 else 'done')
        retained=body()==shot
        result.update(rc2Lab=sha(candidate.read_bytes()),olderLab=sha(older.read_bytes()),original=shot[1],
                      damaged=damaged,oldRetryHttp=response,retained=retained,claimsAfterSwitch=len(r.cmd('alerts')))
        check(sha(file.read_bytes())==damaged and len(r.items())==1 and not r.cmd('alerts'),'Unexpected side effect')
        if side=='rc1':
            check(retained and response==409,'RC1 cleared the only good copy')
            switch(candidate,6)
            if not page.locator('#repair').is_visible():
                check(send(button)==409,'Unsafe replay');mode('retry')
            check(send(page.locator('#repair'))==200,'Repair refused')
            mode('done')
            preserved,=file.parent.glob('preserved-*')
            check(not body() and sha(file.read_bytes())==shot[1] and sha(preserved.read_bytes())==damaged
                  and len(r.items())==1 and not r.cmd('alerts'),'Recovery did not converge')
            result.update(result='Passed',repairAfterReturn=True)
        else:
            check(not retained and response==200,'Expected M1.5 negative control changed')
            result.update(result='Failed',expectedControl=True,
                          finding='M1.5 acknowledges damaged original on ordinary retry and clears the sole draft.')
        engine.close()
    return result

if __name__=='__main__':
    evidence={}
    with sync_playwright() as pw:
        for key,side in [('RC1','rc1'),('M1.5','before')]:
            evidence[key]=exercise(pw.chromium,side)
            dump('downgrade',evidence)
            print(key,evidence[key]['result'],evidence[key]['oldRetryHttp'],flush=True)
