"""Concurrency, resource lifetimes and storage recovery without UI side effects."""
from regression import *
from collections import Counter

def retire(r,out):
    r.send(fixture(1600,1200,'JPEG'))
    out.update(r.cmd('retire'))
    check(out['total']==10==out['completed']+out['cancelled'] and out['completed']>=2,'Preparation did not settle')
    check(out['closed']==2*out['completed'] and out['faulted']==0,'Leaked prepared formats')
    check(out['cancelled']>0,'No abandoned work was cancelled')
def competition(r,out):
    data=fixture(1280,960,'JPEG')
    barrier=threading.Barrier(8)
    def submit(index):
        with r.client() as c:
            c.cookies.update(r.session.cookies)
            id=uid()
            barrier.wait(5)
            for retries in range(100):
                reply=r.post(data,id,client=c)
                if reply.status_code==200:return retries
                check(reply.status_code==429,'Unexpected HTTP response')
                time.sleep(.02+(index%4)*.005)
            raise AssertionError('Transfer starved')
    with ThreadPoolExecutor(8) as pool:
        counts=list(pool.map(submit,range(24)))
    committed(r,24)
    out.update(senders=8,receipts=24,busyResponses=sum(counts),maxRetries=max(counts))
    check(sum(counts)>0,'Back pressure not exercised')
def saves(r,out):
    data=fixture()
    r.send(data,name='Identical.png')
    r.pictures.mkdir()
    keep=r.pictures/'Identical.png';keep.write_bytes(b'precious')
    names=r.cmd('saveBurst')
    check(set(names)=={f'Identical ({i}).png' for i in range(2,10)},'Concurrent suffix error')
    check(keep.read_bytes()==b'precious' and all((r.pictures/x).read_bytes()==data for x in names),'Save lost bytes')
    check(len(list(r.pictures.iterdir()))==9,'Save temp leaked')
    out.update(saved=len(names),originalPreserved=True,temporaryFiles=0)
def corrupt(r,out):
    data=fixture();id=uid();r.send(data,id)
    item=r.items()[0]
    p=r.path(item).with_name('receipt.json');correct=p.read_bytes()
    cases=[dict(key='invalid'),dict(width=0),dict(height=19000),dict(sender=None),
           dict(fileName='..\\Bad.png'),dict(fileName='NUL.png'),dict(format='unknown'),
           dict(id=uid()),dict(sha256='bad'),dict(bytes=-1),dict(fileName='A'*9000)]
    for edits in cases:
        p.write_text(json.dumps({**item,**edits}))
        check(r.cmd('recent')['count']==0,'Invalid receipt visible')
        check(r.post(data,id).status_code==409,'Malformed receipt acknowledged')
    p.write_bytes(correct)
    r.send(data,id);committed(r,1)
    check(r.path(item).read_bytes()==data,'Original lost')
    out.update(rejected=len(cases),sameIdAfterRestore=200,signals=1)
def locked_original(r,out):
    data=fixture();id=uid();r.send(data,id);item=r.items()[0]
    lock=win32file.CreateFile(str(r.path(item)),win32con.GENERIC_READ,0,None,win32con.OPEN_EXISTING,0,None)
    try:
        out['replayDuringLock']=r.post(data,id).status_code
        check(out['replayDuringLock'] in (409,503),'Busy original acknowledged')
        check(not r.cmd('saveAction '+item['key'])['success'],'Locked export succeeded')
    finally:lock.Close()
    r.send(data,id)
    check(r.cmd('saveAction '+item['key'])['success'],'Export after lock failed')
    committed(r,1);out.update(afterRelease=200,saved=True)
def blocked_pairing(r,out):
    p=r.profile/'devices.json';old=p.read_bytes()
    invitation=r.cmd('pair')['invite']
    lock=win32file.CreateFile(str(p),win32con.GENERIC_READ,win32con.FILE_SHARE_READ,None,win32con.OPEN_EXISTING,0,None)
    with r.client() as second:
        def redeem():
            return second.post(r.origin+'/api/pair',headers={'X-Pastebound':'1'},
                json={'invite':invitation,'name':'second'},timeout=8)
        try:
            res=redeem()
            check(res.status_code==503 and 'Set-Cookie' not in res.headers and p.read_bytes()==old,'Pairing changed on write error')
        finally:lock.Close()
        check(redeem().status_code==200,'Retry invitation failed')
        r.restart()
        for c in [r.session,second]:check(c.get(r.origin+'/api/device',timeout=5).ok,'Peer lost')
    out.update(blocked=503,retry=200,peersAfterRestart=2)
def logs(r,out):
    log=r.profile/'receiver.log'
    log.write_bytes(b'x'*(256*1024))
    r.incoming.rmdir();r.incoming.touch()
    check(r.post(fixture()).status_code==503,'Fault not injected')
    check(log.stat().st_size==256*1024,'Limit ignored')
    out.update(unchangedBytes=log.stat().st_size)
def stalling(r,out):
    data=fixture();id=uid()
    with r.partial(data,id,1000):
        until(lambda:any(r.incoming.iterdir()))
        t=time.monotonic()
        r.stop()
        out['shutdownSeconds']=round(time.monotonic()-t,3)
    r.start()
    check(count(r)==0,'Partial committed')
    r.send(data,id);committed(r,1)
    out.update(partialReceipts=0,completedAfterRestart=1)
def run():
    report={}
    for case in [retire,competition,saves,corrupt,locked_original,blocked_pairing,logs,stalling]:
        result={};report[case.__name__]=result
        try:
            with receiver('after') as r:case(r,result)
            result['result']='Passed'
        except Exception as err:result.update(result='Failed',reason=str(err) if type(err)==AssertionError else type(err).__name__)
        print(case.__name__,result,flush=True)
        dump('stress',report)
    return any(v['result']!='Passed' for v in report.values())
if __name__=='__main__':sys.exit(run())
