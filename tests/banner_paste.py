"""Strict live-banner focus test. Never refocus Paint between the Copy click and Ctrl+V."""
from playwright.sync_api import sync_playwright,expect
from PIL import ImageGrab,ImageChops,ImageStat
from windows_support import *
from desktop_actions import Paint,toast_button
import zipfile,uuid

with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp,sync_playwright() as pw,ClipboardGuard() as clip:
    home=pathlib.Path(temp);r=Receiver(home);browser=paint=None
    try:
        with zipfile.ZipFile(ROOT/'dist/Pastebound-M1-win-x64.zip') as z:assert z.read('Pastebound.exe')==EXE.read_bytes()
        dismiss_disposable_firewall_prompts();clear_test_notices(home);r.start();code,_=r.qr();pin=r.spki()
        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--use-file-for-fake-video-capture='+str(create_camera(home)),'--ignore-certificate-errors-spki-list='+pin])
        page=browser.new_page(viewport={'width':414,'height':896});page.goto(code)
        sender='Test camera '+uuid.uuid4().hex[:5]
        page.get_by_label('This phone’s name').fill(sender);page.get_by_role('button',name='Pair with',exact=False).click()
        expect(page.get_by_role('button',name='Take photo',exact=True)).to_be_enabled(timeout=15000)
        page.get_by_role('button',name='Take photo',exact=True).click();expect(page.get_by_role('button',name='Send photo')).to_be_enabled()
        main=app_window(r.proc.pid,'Pastebound');win32gui.SendMessage(main,win32con.WM_SYSCOMMAND,win32con.SC_CLOSE,0)
        paint=Paint(home);before=USER.GetClipboardSequenceNumber();assert win32gui.GetForegroundWindow()==paint.hwnd
        # Connect UI Automation to the transient shell surface before its short display interval.
        h=win32gui.FindWindow('Windows.UI.Core.CoreWindow','New notification')
        if h:UI.window(handle=h).descendants()
        page.get_by_role('button',name='Send photo',exact=True).click()
        item=eventually(lambda:(r.items() or [None])[0])
        found=toast_button('Photo from '+sender,'Copy image','New notification',25)
        assert found,'Windows did not present a live banner in this run'
        button,_=found;tile=button.parent()
        while tile.element_info.automation_id!='NormalToastView':tile=tile.parent()
        rect=tile.rectangle();ImageGrab.grab((rect.left,rect.top,rect.right,rect.bottom)).save(EVIDENCE/'windows-banner.png')
        assert win32gui.GetForegroundWindow()==paint.hwnd
        button.click_input();eventually(lambda:USER.GetClipboardSequenceNumber()!=before,4);clip.mark()
        eventually(lambda:win32gui.GetForegroundWindow()==paint.hwnd,2)
        paint.paste();paint.save();render=painted(paint.hwnd);render.save(EVIDENCE/'paint-banner-paste.png')
        original=r.profile/'received'/item['key']/('original.'+item['format'])
        with Image.open(original) as expected,Image.open(paint.file) as saved:
            assert saved.size==expected.size
            err=ImageStat.Stat(ImageChops.difference(saved.convert('RGB'),expected.convert('RGB'))).mean
            assert max(err)<2
        with EXE.open('rb') as f:exe_sha=hashlib.file_digest(f,'sha256').hexdigest()
        result={'exeSha256':exe_sha,'actionSurface':'live native Windows banner','samePaintDocumentBeforeClickAndBeforeCtrlV':True,
                'testRefocusedPaintAfterClick':False,'receiverWindowStayedHidden':not win32gui.IsWindowVisible(main),'source':'fresh virtual camera capture',
                'photoSha256':item['sha256'],'pixels':[item['width'],item['height']],'savedPaintVsOriginalMeanAbsoluteRGBError':err,'screenshot':'paint-banner-paste.png'}
        (EVIDENCE/'banner-run.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
    finally:
        if paint:paint.close()
        if browser:browser.close()
        r.stop();clear_test_notices(home)
