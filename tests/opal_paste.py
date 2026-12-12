"""Actual fresh capture to Paint, without any refocus after the document opens."""
from opal_support import *
from playwright.sync_api import sync_playwright,expect
from PIL import ImageStat,ImageChops
import threading, win32clipboard

def run():
    with trial() as r, sync_playwright() as pw, ClipboardGuard() as clip:
        code,_=r.qr()
        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--use-file-for-fake-video-capture='+str(create_camera(r.home)),'--ignore-certificate-errors-spki-list='+r.spki()])
        ctx=browser.new_context(viewport={'width':375,'height':812},permissions=['camera'])
        p=ctx.new_page();p.goto(code);p.locator('#device-name').fill('iPhone 11');p.locator('#pair').click()
        shutter=p.locator('#shutter');expect(shutter).to_be_enabled(timeout=16000)
        h=eventually(r.main);click(h,'Close');eventually(lambda:not r.main())
        paint=Paint(r.home);done=threading.Event();samples=[]
        def observe():
            while not done.wait(.006):samples.append(fg())
        watcher=threading.Thread(target=observe);watcher.start()
        try:
            assert fg()==paint.hwnd
            seq=USER.GetClipboardSequenceNumber()
            shutter.click();expect(shutter).to_have_attribute('data-mode','send')
            before=fg();shutter.click();expect(p.locator('#status')).to_have_attribute('data-kind','success')
            h=eventually(r.pop);time.sleep(.38);arrival=fg()
            rec,=r.items();assert not r.main() and not r.pictures.exists()
            assert USER.GetClipboardSequenceNumber()==seq and not r.notices(rec['key'])
            assert win32gui.GetWindowLong(h,win32con.GWL_EXSTYLE)&0x08000000
            assert label(h,'Copy')=='Copy image' and label(h,'Save')=='Save to Pictures'
            click(h,'Copy');start=time.perf_counter()
            after=fg()
            while (USER.GetClipboardSequenceNumber()==seq or USER.GetOpenClipboardWindow() or not USER.IsClipboardFormatAvailable(8)) and time.perf_counter()-start<1.5:time.sleep(.002)
            assert USER.GetClipboardSequenceNumber()!=seq
            clip.mark();elapsed=round(1000*(time.perf_counter()-start))
            print('Paint',paint.hwnd,'before',before,'arrival',arrival,'after click',after,'paste target',fg(),'elapsed',elapsed)
            paint.paste();clip.mark();paint.save();done.set();watcher.join()
            img=ImageGrab.grabclipboard();assert img.size==(512,576)
            win32clipboard.OpenClipboard()
            try:
                png=win32clipboard.GetClipboardData(win32clipboard.RegisterClipboardFormat('PNG'))
                assert Image.open(io.BytesIO(png)).size==img.size
            finally:win32clipboard.CloseClipboard()
            assert label(h)=='Press Ctrl+V to paste' and label(h,'CopyLabel')=='Copied'
            with Image.open(paint.file) as saved,Image.open(r.profile/'received'/rec['key']/'original.jpg') as orig:
                assert saved.size==img.size==orig.size
                err=ImageStat.Stat(ImageChops.difference(saved.convert('RGB'),orig.convert('RGB'))).mean
                assert max(err)<2
                saved.save(EVIDENCE/'paint-document.png')
            assert not r.notices(rec['key']) and len(set(samples+[before,arrival,after,paint.hwnd]))==1
            assert not r.pictures.exists()
            away();eventually(lambda:not r.pop(),4);assert fg()==paint.hwnd
            report={'mode':'custom','camera':'virtual 512 x 576 via Edge','paintHwnd':paint.hwnd,
                    'beforeSend':before,'afterArrival':arrival,'afterClick':after,'afterDismiss':fg(),
                    'foregroundSamples':len(samples),'uniqueForegroundWindows':len(set(samples)),'refocusCallsAfterStart':0,
                    'popupCount':1,'windowsToastRecords':0,'beforeClickClipboardUnchanged':True,'picturesCreated':False,
                    'clipboardChangeAfterClickMs':elapsed,'actualCtrlVAndCtrlS':True,'paintPixels':img.size,'meanAbsoluteRGBError':err}
            print(report)
            enabled=ct.c_int()
            assert USER.SystemParametersInfoW(0x1042,0,ct.byref(enabled),0)
            report.update(windowsAnimations=bool(enabled.value),clipboardFormats=['PNG','CF_DIB'])
            (EVIDENCE/('paint.json' if enabled.value else 'paint-reduced.json')).write_text(json.dumps(report,indent=2)+'\n')
        finally:
            done.set();watcher.join();paint.close();browser.close()

if __name__=='__main__':run()
