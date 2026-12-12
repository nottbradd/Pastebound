"""Windows desktop test support. Only act on this run's receiver, Paint document and toast."""
import base64, ctypes as ct, hashlib, io, json, os, pathlib, platform, socket, sqlite3, ssl, subprocess, tempfile, time
from ctypes import wintypes as wt
from urllib.parse import urlsplit, parse_qs
import requests, zxingcpp
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from PIL import Image, ImageDraw, ImageFont
from pywinauto import Desktop
from pywinauto.keyboard import send_keys
import win32gui, win32con, win32process, win32ui

ROOT=pathlib.Path(__file__).resolve().parents[1]
EXE=ROOT/'dist/win-x64/Pastebound.exe'
EVIDENCE=ROOT/'docs/specs/local-photo-transfer/evidence'
UI=Desktop(backend='uia')
USER=ct.windll.user32
USER.GetClipboardSequenceNumber.restype=wt.DWORD
def app_window(pid,title):
    handles=[];win32gui.EnumWindows(lambda h,_:handles.append(h) if win32process.GetWindowThreadProcessId(h)[1]==pid and win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h)==title else None,None)
    return handles[0] if handles else 0
def children(hwnd):
    handles=[];win32gui.EnumChildWindows(hwnd,lambda h,_:handles.append(h),None);return handles
def press(hwnd,label):
    if win32gui.GetClassName(hwnd).startswith('HwndWrapper'):
        UI.window(handle=hwnd).child_window(title=label,control_type='Button').invoke()
        return
    btn=next(h for h in children(hwnd) if '.BUTTON.' in win32gui.GetClassName(h).upper() and win32gui.GetWindowText(h).replace('&','')==label)
    win32gui.SendMessage(btn,0xF5,0,0)
def painted(hwnd):
    rect=win32gui.GetWindowRect(hwnd);w,h=rect[2]-rect[0],rect[3]-rect[1]
    dc=win32gui.GetWindowDC(hwnd);src=win32ui.CreateDCFromHandle(dc);dst=src.CreateCompatibleDC();bmp=win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src,w,h);dst.SelectObject(bmp)
    try:
        assert USER.PrintWindow(hwnd,dst.GetSafeHdc(),2)
        return Image.frombytes('RGB',(w,h),bmp.GetBitmapBits(True),'raw','BGRX')
    finally:dst.DeleteDC();src.DeleteDC();win32gui.ReleaseDC(hwnd,dc);win32gui.DeleteObject(bmp.GetHandle())
def eventually(f,t=10):
    end=time.monotonic()+t
    while True:
        try:
            value=f()
            if value:return value
        except (OSError,RuntimeError,LookupError,sqlite3.OperationalError):pass
        if time.monotonic()>end:raise AssertionError('Timed out waiting for '+getattr(f,'__name__','desktop state'))
        time.sleep(.12)

class ClipboardGuard:
    """Duplicate native handles without serializing or logging clipboard contents."""
    def __enter__(self):
        self.handles=[];self.ole=ct.windll.ole32
        self.ole.OleDuplicateData.argtypes=[wt.HANDLE,wt.WORD,wt.UINT];self.ole.OleDuplicateData.restype=wt.HANDLE
        USER.GetClipboardData.argtypes=[wt.UINT];USER.GetClipboardData.restype=wt.HANDLE
        USER.SetClipboardData.argtypes=[wt.UINT,wt.HANDLE];USER.SetClipboardData.restype=wt.HANDLE
        # An invisible owned HWND is required for EmptyClipboard + SetClipboardData.
        self.window=win32gui.CreateWindow('STATIC','Pastebound QA Clipboard',0,0,0,0,0,0,0,0,None)
        eventually(lambda:USER.OpenClipboard(self.window),2)
        try:
            fmt=0
            while (fmt:=USER.EnumClipboardFormats(fmt)):
                h=USER.GetClipboardData(fmt)
                dup=self.ole.OleDuplicateData(h,fmt,0) if h else None
                if not dup:raise RuntimeError('Cannot preserve this clipboard format. No clipboard change made.')
                self.handles.append((fmt,dup))
        finally:USER.CloseClipboard()
        self.before=USER.GetClipboardSequenceNumber();self.owned=set();return self
    def mark(self):self.owned.add(USER.GetClipboardSequenceNumber())
    def __exit__(self,*_):
        # If another app or the user copied something new, leave their new clipboard alone.
        restore=USER.GetClipboardSequenceNumber() in self.owned
        if restore:
            eventually(lambda:USER.OpenClipboard(self.window),2)
            try:
                assert USER.EmptyClipboard()
                for fmt,h in self.handles:assert USER.SetClipboardData(fmt,h)
            finally:USER.CloseClipboard()
        else:
            for fmt,h in self.handles:
                if fmt in (2,9,0x82):ct.windll.gdi32.DeleteObject(wt.HANDLE(h))
                elif fmt==14:ct.windll.gdi32.DeleteEnhMetaFile(wt.HANDLE(h))
                else:ct.windll.kernel32.GlobalFree(wt.HGLOBAL(h))
        win32gui.DestroyWindow(self.window)

def free_port():
    for port in range(49120,49500,2):
        with socket.socket() as a,socket.socket() as b:
            try:a.bind(('127.0.0.1',port));b.bind(('127.0.0.1',port+1));return port
            except OSError:pass
    raise RuntimeError('No local test port')

class Receiver:
    def __init__(self,home):
        self.home=home;self.profile=home/'Profile';self.pictures=home/'Pictures'/'Pastebound';self.port=free_port()
        self.origin=f'https://127.0.0.1:{self.port}';self.cert=home/'receiver.pem';self.proc=None
        self.args=[str(EXE),'--address','127.0.0.1','--port',str(self.port),'--profile',str(self.profile),'--pictures',str(self.pictures)]
    def start(self):
        self.proc=subprocess.Popen(self.args)  # The first-run and pairing windows are the surfaces under test.
        eventually(lambda:self.profile.exists() and (self.profile/'identity.dat').exists(),20)
    def stop(self):
        if self.proc and self.proc.poll() is None:self.proc.terminate();self.proc.wait(10)
    def window(self):return UI.window(title='Pastebound',process=self.proc.pid)
    def open_recent(self):
        subprocess.run(self.args,timeout=6,check=True);eventually(lambda:app_window(self.proc.pid,'Pastebound'),8);return self.window()
    def qr(self):
        main=eventually(lambda:app_window(self.proc.pid,'Pastebound'),15);press(main,'Pair iPhone…')
        hwnd=eventually(lambda:app_window(self.proc.pid,'Pair iPhone · Pastebound'))
        dlg=UI.window(handle=hwnd)
        def scan():
            image=painted(hwnd)
            result=zxingcpp.read_barcode(image);return result.text if result else None
        trust=eventually(scan)
        if getattr(self,'discover_lan',False):
            import ipaddress
            address=ipaddress.ip_address(urlsplit(trust).hostname)
            assert address.is_private and not address.is_loopback
            self.origin=f'https://{address}:{self.port}'
        assert trust.startswith(f'http://{urlsplit(self.origin).hostname}:{self.port+1}/trust/')
        der=requests.get(trust,timeout=5).content;root=x509.load_der_x509_certificate(der)
        fingerprint=hashlib.sha256(der).hexdigest().upper()
        fields=[win32gui.GetWindowText(h).replace(' ','') for h in children(hwnd)]
        assert fingerprint in fields,'Fingerprint on PC must match downloaded certificate'
        self.cert.write_bytes(root.public_bytes(serialization.Encoding.PEM))
        Desktop(backend='win32').window(handle=hwnd).child_window(class_name_re='.*SysTabControl32.*').select(1)
        code=eventually(lambda:(s:=scan()) and s.startswith(self.origin+'/#pair=') and s)
        return code,trust
    def spki(self):
        context=ssl.create_default_context(cafile=str(self.cert))
        with socket.create_connection(('127.0.0.1',self.port),timeout=4) as sock,context.wrap_socket(sock,server_hostname='127.0.0.1') as tls:
            cert=x509.load_der_x509_certificate(tls.getpeercert(True));self.tls=tls.version()
            spki=cert.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
            return base64.b64encode(hashlib.sha256(spki).digest()).decode()
    def items(self):return [json.loads(p.read_text()) for p in (self.profile/'received').glob('*/receipt.json')]
    def notices(self,key):
        db=pathlib.Path(os.environ['LOCALAPPDATA'])/'Microsoft/Windows/Notifications/wpndatabase.db'
        with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as con:
            return [str(x[0]) for x in con.execute('SELECT CAST(Payload AS TEXT) FROM Notification WHERE instr(CAST(Payload AS TEXT),?)>0',(key,))]

def create_camera(home):
    im=Image.open(ROOT/'tests/fixtures/astronaut.png').convert('RGB')
    frame=Image.new('RGB',(512,576),'#681f2c');frame.paste(im,(0,0));d=ImageDraw.Draw(frame)
    d.text((16,526),'Pastebound  /  virtual camera',font=ImageFont.truetype('segoeui.ttf',23),fill='white')
    y,cb,cr=frame.convert('YCbCr').split();payload=y.tobytes()+cb.resize((256,288)).tobytes()+cr.resize((256,288)).tobytes()
    path=home/'camera.y4m';path.write_bytes(b'YUV4MPEG2 W512 H576 F10:1 Ip A1:1 C420jpeg\nFRAME\n'+payload);return path

def clear_test_notices(home):
    db=pathlib.Path(os.environ['LOCALAPPDATA'])/'Microsoft/Windows/Notifications/wpndatabase.db'
    app=str(EXE).replace('\\','/')
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as con:
        rows=con.execute("""SELECT n.Tag,n.[Group],h.PrimaryId FROM Notification n JOIN NotificationHandler h ON h.RecordId=n.HandlerId
                 WHERE n.[Group]='photos' AND h.PrimaryId=? AND (replace(CAST(n.Payload AS TEXT),char(92),'/') LIKE '%/Temp/PasteboundQA-%' OR replace(CAST(n.Payload AS TEXT),char(92),'/') LIKE '%/Temp/PbDebug-%')""",(app,)).fetchall()
    from winrt.windows.ui.notifications import ToastNotificationManager
    for tag,group,app_id in rows:
        ToastNotificationManager.history.remove_grouped_tag_with_id(tag,group,app_id)
    for _ in range(24):
        h=win32gui.FindWindow('Windows.UI.Core.CoreWindow','New notification')
        if not h:break
        from comtypes import COMError
        try:es=UI.window(handle=h).descendants()
        except COMError:return
        import re
        own=any(e.element_info.automation_id=='SenderName' and e.element_info.name=='Pastebound' for e in es)
        qa=any('PasteboundQA-' in e.element_info.name or 'PbDebug-' in e.element_info.name or
               re.search(r'Pastebound-QA-[a-f0-9]{32}(?: \(2\))?\.png',e.element_info.name,re.I) for e in es)
        if not(own and qa):break
        dismiss=next((e for e in es if e.element_info.automation_id=='DismissButton'),None)
        if not dismiss:break
        dismiss.invoke();time.sleep(.35)

def dismiss_disposable_firewall_prompts():
    """Cancel only prompts for our temporary test copies. Never click Allow or touch the release's rule."""
    count=0
    for _ in range(16):
        h=win32gui.FindWindow('Shell_SystemDialog','Windows Security')
        if not h or not win32gui.IsWindowVisible(h):break
        dlg=UI.window(handle=h);els=dlg.descendants()
        if not any(e.element_info.automation_id=='DisplayName' and e.element_info.name=='Pastebound' for e in els):break
        more=next((e for e in els if e.element_info.control_type=='Button' and e.element_info.name=='Show more'),None)
        if more:more.invoke();time.sleep(.2);els=dlg.descendants()
        label=next((e for e in els if e.element_info.automation_id=='Path'),None)
        if not label:break
        path=pathlib.Path(label.element_info.name)
        if not(path.name.lower()=='pastebound.exe' and path.parent.name.lower().startswith('pasteboundqa-') and path.parent.parent.samefile(tempfile.gettempdir())):break
        cancel=next((e for e in els if e.element_info.control_type=='Button' and e.element_info.name=='Cancel' and e.element_info.automation_id=='Button0'),None)
        if not cancel:break
        cancel.invoke();count+=1;time.sleep(.65)
    return count
