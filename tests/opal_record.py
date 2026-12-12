"""Record the live browser viewport and Windows work-area corner during the same transfers."""
from opal_camera import *
import imageio_ffmpeg as ffmpeg
import mss
from bisect import bisect_right

size=(430,458)
def record(stop,ready,frames):
    w,h=size
    rect={'left':WORK[2]-w,'top':WORK[3]-h,'width':w,'height':h}
    with mss.MSS() as screen:
        while not stop.is_set():
            t=time.perf_counter();raw=screen.grab(rect)
            frames.append((t,raw.bgra));ready.set()
            stop.wait(max(0,t+.022-time.perf_counter()))
def encode(home,phone,frames,start):
    desktop=home/'desktop.mp4';fps=40
    out=ffmpeg.write_frames(str(desktop),size,pix_fmt_in='bgra',fps=fps,quality=9,macro_block_size=2)
    out.send(None)
    times=[t-start for t,frame in frames]
    try:
        for i in range(round(times[-1]*fps)):
            out.send(frames[max(0,bisect_right(times,i/fps)-1)][1])
    finally:out.close()
    # Only crop to the app, scale and place side by side. Keep original playback speed.
    video=EVIDENCE/('Pastebound-M1.5.mp4' if client_animation() else 'Windows-reduced.mp4')
    filters=('[0:v]fps=40,scale=414:896,setsar=1[left];'
             '[1:v]scale=688:732:flags=lanczos,setsar=1,pad=720:896:(ow-iw)/2:(oh-ih)/2:color=0x443341[right];'
             '[left][right]hstack=inputs=2:shortest=1[out]')
    subprocess.run([ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-i',str(phone),'-i',str(desktop),
        '-filter_complex',filters,'-map','[out]','-an','-c:v','libx264','-crf','15','-pix_fmt','yuv420p',
        '-movflags','+faststart',str(video)],check=True)
    print('captured',len(frames),'frames',round(times[-1],2),'s',video.stat().st_size,'bytes')
def client_animation():
    flag=ct.c_int()
    if not USER.SystemParametersInfoW(0x1042,0,ct.byref(flag),0):raise ct.WinError()
    return bool(flag.value)
def run():
    with trial() as r,sync_playwright() as pw,ClipboardGuard() as guard:
        browser,ctx,setup=edge(pw,r,True)
        setup.close();control(eventually(r.main),'Close').invoke();eventually(lambda:not r.main())
        with backdrop() as bg:
            # Record a new page only after pairing. Keep the setup page out of every export.
            frames=[];stop=threading.Event();ready=threading.Event()
            thread=threading.Thread(target=record,args=(stop,ready,frames),daemon=True);thread.start()
            assert ready.wait(3)
            try:
                start=time.perf_counter()
                p=ctx.new_page();video=p.video;p.goto(r.origin)
                b=p.locator('#shutter');expect(b).to_be_enabled()
                expect(p.locator('#link-state')).to_have_text('Connected')
                p.wait_for_timeout(820);b.tap();mode(p,'send');p.wait_for_timeout(950)
                b.tap();mode(p,'done');h=eventually(r.pop);grab(h,'popup')
                print('arrival',round(time.perf_counter()-start,2));snap(p,'received')
                assert fg()==bg;time.sleep(.38)
                click(h,'Copy');eventually(lambda:label(h)=='Press Ctrl+V to paste');guard.mark()
                assert fg()==bg
                away();grab(h,'copied')
                p.wait_for_timeout(600);b.tap();expect(b).to_be_enabled()
                eventually(lambda:not r.pop(),4);b.tap();mode(p,'send');p.wait_for_timeout(600)
                b.tap();mode(p,'done');h=eventually(r.pop);time.sleep(.8);click(h,'PrintButton')
                h=eventually(r.main);away();grab(h,'recent')
                print('expanded',round(time.perf_counter()-start,2))
                time.sleep(.54);click(h,'Save')
                eventually(lambda:label(h).startswith('Saved to '));away();time.sleep(1.28)
                click(h,'Close');eventually(lambda:not r.main());p.wait_for_timeout(380)
                assert len(r.items())==2 and len(list(r.pictures.iterdir()))==1
            finally:
                stop.set();thread.join(5)
            p.close();ctx.close();phone=video.path();browser.close()
        encode(r.home,phone,frames,start)
if __name__=='__main__':run()
