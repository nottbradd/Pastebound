"""Sender-to-disk recovery. Run headless with a real HTTPS server and a fake camera."""
from sender import *

def run():
    result={}
    def report(label,passed,**details):
        result[label]={'result':'Passed' if passed else 'Failed',**details}
        dump('recovery',result)
        print(label,result[label],flush=True)
        check(passed,label)

    with receiver('after',False) as r,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,channel='msedge',args=[
            '--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--disable-background-networking','--ignore-certificate-errors-spki-list='+pin(r)])
        ctx=browser.new_context(permissions=['camera'],viewport={'width':375,'height':812},reduced_motion='reduce')
        page=ctx.new_page();page.set_default_timeout(12000)
        b=page.locator('#shutter')
        def mode(name):
            expect(b).to_have_attribute('data-mode',name)
            expect(b).to_be_enabled()
        def shot():
            return page.evaluate("read('draft').then(d=>d?[d.id,d.sha256,d.bytes.byteLength]:null)")
        def post():
            with page.expect_response(lambda response:'/api/photos/' in response.url) as res:b.click()
            return res.value.status
        page.goto(r.origin+'/#pair='+r.cmd('pair')['invite'])
        page.locator('#pair').click();mode('capture')
        b.click();mode('send');pending=shot()
        # Prevent creation of a stage via an ordinary filesystem error.
        r.incoming.rmdir();r.incoming.touch()
        status=post();mode('retry')
        report('storage refusal keeps exact draft',status==503 and pending==shot() and not r.items(),http=status)
        r.incoming.unlink();r.incoming.mkdir()

        # Accept the real request and intentionally drop its response to the sender.
        cookies={d['name']:d['value'] for d in ctx.cookies()}
        def drop(route):
            req=route.request
            reply=r.session.post(req.url,headers={k:v for k,v in req.headers.items() if k.startswith('x-') or k=='content-type'},
                data=req.post_data_buffer,cookies=cookies,timeout=10)
            route.abort('failed')
            check(reply.status_code==200,'Commit did not succeed')
        page.route('**/api/photos/*',drop,times=1)
        b.click();mode('retry')
        item=r.items()[0];file=r.path(item);original=file.read_bytes()
        report('missing reply after commit',pending==shot() and sha(original)==pending[1] and len(r.cmd('alerts'))==1)
        # A same-size damaged file must not trigger success in either endpoint.
        file.write_bytes(original[:-1]+bytes([original[-1]^1]))
        status=post();mode('retry')
        report('damaged replay never clears sender',status==409 and pending==shot() and len(r.cmd('alerts'))==1 and
               'damaged' in page.locator('#status').inner_text(),http=status)
        resp=r.cmd('pixels '+item['key'])
        report('copy decode refuses changed bytes',isinstance(resp,dict) and resp.get('error')=='InvalidDataException')
        page.reload(wait_until='domcontentloaded');mode('send')
        report('pending shot survives reload',pending==shot())
        file.write_bytes(original)
        status=post();mode('done')
        report('restored original acknowledged once',status==200 and not shot() and len(r.items())==len(r.cmd('alerts'))==1 and
               file.read_bytes()==original,http=status)
        b.click();mode('capture');b.click();mode('send')
        second=ctx.new_page();second.goto(r.origin);other=second.locator('#shutter')
        expect(other).to_have_attribute('data-mode','send')
        other.click();expect(other).to_have_attribute('data-mode','done')
        requestsSeen=[]
        page.on('request',lambda req:requestsSeen.append(True) if '/api/photos/' in req.url else None)
        b.click();mode('done')
        report('second tab already sent',not requestsSeen and len(r.items())==len(r.cmd('alerts'))==2 and not shot())
        second.close()
        b.click();mode('capture');b.click();mode('send')
        samples=[]
        for w,h,zoom in [(320,568,100),(350,580,100),(375,812,100),(414,896,100),(1440,900,100),(375,812,200)]:
            page.set_viewport_size({'width':w,'height':h})
            page.evaluate('p=>document.documentElement.style.fontSize=p+"%"',zoom)
            page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
            view=page.evaluate("""()=>{
              let e=document.documentElement;
              const nodes=['retake','shutter'].map(k=>document.getElementById(k).getBoundingClientRect());
              return {width:innerWidth,height:innerHeight,scrollWidth:e.scrollWidth,scrollHeight:e.scrollHeight,
                      minTarget:Math.floor(Math.min(...nodes.flatMap(n=>[n.width,n.height]))),
                      overlap:nodes[0].right>nodes[1].left+.5}
            }""")
            samples.append({**view,'textPercent':zoom})
        report('sender layout checks',all(m['scrollWidth']<=m['width'] and not m['overlap'] and m['minTarget']>=44 for m in samples),viewports=samples)
        browser.close()

if __name__=='__main__':run()
