"""Self-contained integration tests. No real photos, desktop automation or notification APIs."""
from lab import *
import sys, http.client, win32file,win32con
def uid():return str(uuid.uuid4())
def count(r):return len(list(r.inbox.glob('*/receipt.json')))
def committed(r,n,alerts=None):
    until(lambda:not any(r.incoming.iterdir()))
    signals=r.cmd('alerts')
    check(count(r)==n,'Wrong count of committed folders')
    check(len(signals)==len(set(signals))==(n if alerts is None else alerts),'Wrong number of arrival signals')
def finish(sock):
    with sock:
        resp=http.client.HTTPResponse(sock);resp.begin();resp.read()
        return resp.status
def pairing(r,out):
    data=fixture()
    check(r.post(data).status_code==401,'Unauthenticated request accepted')
    p=r.cmd('pair')
    trust=f"http://127.0.0.1:{r.port+1}/trust/{p['cert']}.cer"
    check(sha(r.session.get(trust,timeout=5).content)==r.root_hash,'Root mismatch')
    args={'json':{'invite':p['invite'],'name':'Unit'},'headers':{'X-Pastebound':'1'},'timeout':8}
    res=r.session.post(r.origin+'/api/pair',**args);check(res.ok,'First invite failed')
    cookie=res.headers['Set-Cookie'].lower()
    check(all(v in cookie for v in ['secure','httponly','samesite=strict']),'Missing cookie attributes')
    check(r.session.post(r.origin+'/api/pair',**args).status_code==403,'Invite reuse')
    check(r.session.get(trust,timeout=5).status_code==404,'Ticket still usable')
    check(r.session.get(r.origin+'/api/device',headers={'Origin':'https://example.invalid'},timeout=5).status_code==403,'Wrong origin')
    before=r.root_hash;r.restart()
    check(r.root_hash==before and r.session.get(r.origin+'/api/device',timeout=5).ok,'Trust or cookie lost')
    with r.client() as shortcut:
        token=r.pair(shortcut,shortcut=True)['token']
        shortcut.cookies.clear();shortcut.headers['Authorization']='Bearer '+token
        id=uid();r.send(data,id,client=shortcut);r.send(data,id)
        check(token not in (r.profile/'devices.json').read_text(),'Plaintext peer token')
    committed(r,2)
    out.update(unpaired=401,usedInvite=403,oldTicket=404,otherOrigin=403,sameIdTwoPeers=2,cookieAfterRestart=True)
def duplicate(r,out):
    r.pair();data=fixture();id=uid()
    def send(i):
        with r.client() as c:
            c.cookies.update(r.session.cookies);return r.send(data,id,client=c)
    with ThreadPoolExecutor(2) as pool:answers=list(pool.map(send,range(32)))
    check(all(x==answers[0] for x in answers),'Changed acknowledgement')
    committed(r,1)
    check(r.post(fixture(seed=7),id).status_code==409,'Different bytes accepted')
    check(r.post(data,digest='0'*64).status_code==422,'Bad checksum')
    check(r.post(data[:200]).status_code==415,'Incomplete image accepted')
    check(r.post(b'').status_code==422,'Empty upload accepted')
    r.restart();r.send(data,id);committed(r,1,0)
    check(r.cmd('claim '+r.items()[0]['key']) is False,'Reclaimed alert')
    out.update(attempts=33,commits=1,conflict=409,badHash=422,incomplete=415,replayedAlerts=0)
def parallel(r,out):
    r.pair();a,b=fixture(),fixture(seed=2)
    with ThreadPoolExecutor(2) as pool:
        def post(i):
            with r.client() as c:
                c.cookies.update(r.session.cookies);return r.send(a if i%2 else b,client=c)
        list(pool.map(post,range(40)))
    committed(r,40)
    for item in r.items():
        check(sha(r.path(item).read_bytes())==item['sha256'],'Commit mismatch')
    id=uid()
    def contest(body):
        with r.client() as c:
            c.cookies.update(r.session.cookies)
            return r.post(body,id,client=c).status_code
    with ThreadPoolExecutor(2) as pool:codes=sorted(pool.map(contest,[a,b]))
    check(codes==[200,409],'Concurrent conflict mishandled');committed(r,41)
    out.update(unique=40,conflict=codes,commits=41)
def interruption(r,out):
    r.pair();data=fixture()
    with r.partial(data,uid()) as x,r.partial(data,uid()) as y:
        until(lambda:len(list(r.incoming.iterdir()))==2)
        check(r.post(data).status_code==429,'Third transfer not deferred')
    committed(r,0)
    id=uid()
    with r.partial(data,id,4096):
        until(lambda:any(r.incoming.iterdir()));r.stop(True)
    check(count(r)==0 and any(r.incoming.iterdir()),'Interrupted stage missing')
    r.start();committed(r,0)
    with r.partial(data,id,len(data)) as sock:
        until(lambda:count(r)==1) # intentionally discard response
    r.restart(True);r.send(data,id);r.send(data,id);committed(r,1,0)
    out.update(busy=429,partialKeptBeforeRestart=True,stagesAfterRestart=0,dropReply=True,commits=1,replays=0)
def contention(r,out):
    r.pair();data=fixture();seen=[]
    for ms in [30,120,240,460,1300]:
        id=uid()
        with r.partial(data,id) as sock:
            d=until(lambda:next(r.incoming.glob('stage-*'),None))
            handle=win32file.CreateFile(str(d),1,win32con.FILE_SHARE_READ|win32con.FILE_SHARE_WRITE,None,
                                        win32con.OPEN_EXISTING,win32con.FILE_FLAG_BACKUP_SEMANTICS,None)
            try:
                sock.sendall(data[256:]);until(lambda:(d/'receipt.json').exists())
                time.sleep(ms/1000);check(count(r)==len(seen),'Early commit during hold')
            finally:handle.Close()
            status=finish(sock)
        seen.append([ms,status]);out.update(holdMsAndHttp=seen)
        check((status==200 if ms<1000 else status in [500,503]),'Incorrect contention status')
        if ms>1000:r.restart()
        r.send(data,id);check(count(r)==len(seen),'Retry duplication')
        until(lambda:not any(r.incoming.iterdir()))
    out.update(finalItems=count(r))
def storage(r,out):
    r.pair();data=fixture();id=uid()
    r.incoming.rmdir();r.incoming.touch()
    status=r.post(data,id).status_code
    check(status in (500,503) and count(r)==0,'Storage failure accepted')
    r.incoming.unlink();r.incoming.mkdir()
    r.send(data,id,name='Sample.png');rec=r.items()[0];cmd='save '+rec['key']
    r.pictures.touch()
    check('error' in r.cmd(cmd),'Blocked export succeeded')
    r.pictures.unlink();r.pictures.mkdir()
    first=r.pictures/'Sample.png';first.write_bytes(b'kept')
    for i in [2,3]:
        name=r.cmd(cmd);check(name==f'Sample ({i}).png' and (r.pictures/name).read_bytes()==data,'Save collision or byte loss')
    check(first.read_bytes()==b'kept','Overwrite')
    out.update(blockedStatus=status,retried=True,saves=2,collision='preserved')
    log=(r.profile/'receiver.log').read_text()
    out['logIncludesPath']=r.home.name in log
    check(not out['logIncludesPath'],'Exception logs contain local paths')
def thumbnail_failure(r,out):
    r.pair();data=fixture();id=uid()
    with r.partial(data,id) as sock:
        stage=until(lambda:next(r.incoming.glob('stage-*'),None))
        (stage/'thumbnail.png').mkdir();sock.sendall(data[256:]);status=finish(sock)
    out['storageStatus']=status
    committed(r,0);r.send(data,id);committed(r,1)
    check(status in [500,503],'Storage problem mistaken for invalid image')
def image_types(r,out):
    r.pair();out['orientations']=[]
    for orientation in range(1,9):
        data=fixture(432,288,'JPEG',orientation,progressive=orientation%2==0)
        id=uid();r.send(data,id,'Landscape.jpg')
        item=next(x for x in r.items() if x['id']==id)
        ref=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
        check((item['width'],item['height'])==ref.size,'Orientation dimensions')
        with Image.open(r.path(item).with_name('thumbnail.png')) as t:
            check(max(t.size)==240,'Thumbnail not bounded')
            err=ImageStat.Stat(ImageChops.difference(t.convert('RGB'),ref.resize(t.size))).mean
            check(max(err)<9,'Orientation mismatch')
            out['orientations'].append({'exif':orientation,'worstChannelMeanAbsoluteError':round(max(err),3)})
        check(r.path(item).read_bytes()==data,'Original changed')
    for w,h in [(1,1),(1,16384),(16384,1),(127,55)]:
        r.send(fixture(w,h,alpha=True),name='CON.png')
    committed(r,12)
    check(all(x['fileName']=='Photo.png' for x in r.items() if x['format']=='png'),'Reserved name')
    out['rgba']=4
def limits(r,out):
    r.pair()
    def solid(w,h):
        f=io.BytesIO(); im=Image.new('RGB',(w,h),'#681f2c');im.save(f,'JPEG');im.close();return f.getvalue()
    out['sizes']=[]
    for w,h,want in [(8000,4000,200),(8001,4000,415),(16385,3,415)]:
        status=r.post(solid(w,h)).status_code;out['sizes'].append([w,h,status]);check(status==want,'Pixel boundary')
    import zlib,struct
    png=fixture(32,32);n=24*1024*1024-len(png)-12
    chunk=b'npAd'+b'\0'*n
    exact=png[:-12]+struct.pack('>I',n)+chunk+struct.pack('>I',zlib.crc32(chunk))+png[-12:]
    check(len(exact)==24*1024*1024,'Bad fixture size')
    out['maxBytes']=r.post(exact).status_code
    check(out['maxBytes']==200,'At-limit valid PNG')
    # Inspect the HTTP response before sending a body the receiver will refuse.
    # A client streaming all 24 MiB immediately can see a TLS reset instead of 413.
    with ssl.create_default_context(cafile=str(r.cert)).wrap_socket(
            socket.create_connection(('127.0.0.1',r.port),timeout=8),server_hostname='127.0.0.1') as sock:
        request=f'POST /api/photos/{uid()} HTTP/1.1\r\nHost: 127.0.0.1:{r.port}\r\nConnection: close\r\nExpect: 100-continue\r\nContent-Length: {len(exact)+1}\r\nCookie: __Host-pastebound={r.session.cookies["__Host-pastebound"]}\r\n'
        sock.sendall((request+''.join(f'{k}: {v}\r\n' for k,v in headers(exact,'Large.png').items())+'\r\n').encode())
        out['overBytes']=finish(sock)
    check(out['overBytes']==413,'Oversize request')
    committed(r,2)
def bad_history(r,out):
    r.pair();data=fixture()
    for i in range(3):r.send(data)
    bad,wrong,good=r.items()
    r.path(bad).with_name('receipt.json').write_bytes(b'{')
    r.path(wrong).with_name('receipt.json').write_text(json.dumps({**wrong,'key':'unrelated'}))
    r.restart()
    recent=r.cmd('recent')
    out['visibleCount']=recent.get('count');out['error']=recent.get('error')
    check(recent.get('keys')==[good['key']],'Invalid rows break or contaminate history')
    check(r.post(data,bad['id']).status_code==409,'Invalid record accepted')
    check(r.path(bad).read_bytes()==data,'Recovery deleted damaged item')
def lost_original(r,out):
    r.pair();data=fixture()
    for i in range(3):r.send(data)
    for item,damage in zip(r.items(),['missing','truncated','sameSize']):
        file=r.path(item)
        if damage=='missing':file.unlink()
        elif damage=='truncated':file.write_bytes(data[:130])
        else:file.write_bytes(b'x'+data[1:])
        prior=file.read_bytes() if file.exists() else None
        code=r.post(data,item['id']).status_code
        saved=r.cmd('saveAction '+item['key'])
        out[damage]={'status':code,'unchanged':prior==(file.read_bytes() if file.exists() else None),'exported':saved['success']}
    check(all(x['status']==409 and x['unchanged'] and not x['exported'] for x in out.values()),'Damaged file accepted or exported')
    check(len(r.cmd('alerts'))==3,'Duplicate alerts after integrity failure')
def observer(r,out):
    r.pair();data=fixture();id=uid();r.cmd('badObserver')
    out['http']=r.post(data,id).status_code;out['committed']=count(r)
    check(r.post(data,id).ok,'Retry failed');committed(r,1)
    check(out['http']==200,'Notification observer invalidated receipt')
def address(r,out):
    r.pair();before=(r.profile/'identity.dat').read_bytes()
    alternate=r.cmd('address')
    out.update(alternate=alternate,preserved=before==(r.profile/'identity.dat').read_bytes())
    check(alternate=={'changed':True,'reused':True},'Alternate identity unavailable')
    check(out['preserved'],'Alternate address replaced paired identity')
    r.restart();check(r.session.get(r.origin+'/api/device',timeout=5).ok,'Original address trust lost')
def run(version,chosen):
    results={};tests=[pairing,duplicate,parallel,interruption,contention,storage,thumbnail_failure,image_types,limits,bad_history,lost_original,observer,address]
    check(version in ('before','after') and set(chosen)<={test.__name__ for test in tests},'Unknown fixture or case')
    for test in tests:
        name=test.__name__
        if chosen and name not in chosen:continue
        data={};results[name]=data
        try:
            with receiver(version,False) as r:test(r,data)
            data['result']='Passed'
        except Exception as e:
            data.update(result='Failed',reason=str(e) if type(e)==AssertionError else type(e).__name__)
        print(name,data,flush=True);dump(('subset-' if chosen else 'regression-')+version,results)
    return any(x['result']!='Passed' for x in results.values())
if __name__=='__main__':sys.exit(run(sys.argv[1],sys.argv[2:]))
