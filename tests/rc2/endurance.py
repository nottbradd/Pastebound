"""Run only against a previously frozen console Lab. No UI or live account."""
import sys,os,datetime as dt,time,ctypes,pathlib,hashlib,json,shutil,uuid,math
from ctypes import wintypes
P=pathlib.Path
project=P(__file__).resolve().parents[2]
run=sys.argv[1]
if run not in ('rc1','pilot','rc2'):raise ValueError()
root=project/'.work/rc2'/('rc1' if run=='pilot' else run)
sys.path.insert(0,str(root/'tests/headless'))
output=project/'docs/rc2/evidence'/run
output.mkdir(parents=True,exist_ok=False)
os.environ['PASTEBOUND_LAB_EVIDENCE']=str(output)
import lab
assert lab.ROOT==root
check=lab.check
def digest(p):return lab.sha(p.read_bytes())
def wall():return dt.datetime.now().astimezone()
def awake():
    ticks=ctypes.c_ulonglong()
    if not ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):raise OSError()
    return ticks.value/10_000_000
def created(proc):
    parts=[wintypes.FILETIME() for _ in range(4)]
    ok=ctypes.windll.kernel32.GetProcessTimes(wintypes.HANDLE(int(proc._handle)),*[ctypes.byref(p) for p in parts])
    if not ok:raise OSError()
    return ((parts[0].dwHighDateTime<<32)+parts[0].dwLowDateTime)/10_000_000-11644473600
def source():
    files={}
    for base in ['src/Pastebound','tests/headless','.work/engineering/lab-after']:
        for p in (root/base).rglob('*'):
            if p.is_file() and not {'bin','obj','__pycache__'}.intersection(p.relative_to(root).parts):
                files[p.relative_to(root).as_posix()]=digest(p)
    return files
def measure(r,images,minutes):
    worker=r.proc;startProc=created(worker)
    snap=source()
    if run!='rc2':
        expected=json.loads((output.parent/'frozen.json').read_bytes())
        check(all(expected[k]==v for k,v in snap.items() if not k.startswith('.work/')),'Frozen source changed')
    pid=worker.pid
    d=dict(run=run,pid=pid,processStartUTC=dt.datetime.fromtimestamp(startProc,dt.timezone.utc).isoformat(),
           started=None,requestedMinutes=minutes,sourceSHA256=snap,harnessSHA256=digest(P(__file__)),
           maxItems=128,maxProfileMiB=256,reserveGiB=8,samples=[],requests=[],gaps=[],errors=[],status='Running')
    expectedFiles={};deadline=minutes*60
    start=wall();t=time.perf_counter();base=awake()
    d.update(started=start.isoformat(),intendedFinish=(start+dt.timedelta(seconds=deadline)).isoformat(),startAwake=base,startPerf=t)
    print(run,pid,d['started'],d['intendedFinish'],flush=True)
    def elapsed():return awake()-base
    def persist():
        d.update(lastWrite=wall().isoformat(),awakeSeconds=elapsed(),monotonicSeconds=time.perf_counter()-t)
        for _ in range(5):
            try:lab.dump('observations',d);return
            except OSError:time.sleep(.7)
        raise RuntimeError('Checkpoint failure')
    def limits():
        free=shutil.disk_usage(r.home).free
        check(free>=8*2**30+256*2**20,'Free-space reserve')
        check(len(expectedFiles)<=128 and sum(a[1]+512*1024 for a in expectedFiles.values())<=256*2**20,'Storage budget')
        return free
    def sample(phase):
        check(worker is r.proc and worker.poll() is None and startProc==created(worker),'Process changed')
        row=r.cmd('sample');check('privateBytes' in row,'Missing sample')
        row.update(pid=worker.pid,wall=wall().isoformat(),phase=phase,uptime=time.time()-startProc,
            awake=elapsed(),monotonic=time.perf_counter()-t,free=limits(),commits=len(expectedFiles))
        if d['samples']:
            last=d['samples'][-1]
            a=row['awake']-last['awake'];m=row['monotonic']-last['monotonic'];w=row['uptime']-last['uptime']
            if max(a,m,w)>75 or abs(m-a)>1 or abs(w-a)>2:
                d['gaps'].append(dict(at=row['wall'],awake=a,monotonic=m,wall=w))
        d['samples'].append(row)
        persist()
    def send(kind,action,id=None):
        id=id or str(uuid.uuid4())
        data=images[kind]
        expectedFiles[id]=(lab.sha(data),len(data))
        limits()
        event=dict(id=id,kind=kind,action=action,sha256=expectedFiles[id][0],bytes=len(data),
                   wall=wall().isoformat(),awake=elapsed())
        d['requests'].append(event);before=time.perf_counter()
        try:
            if action=='discardReply':
                with r.partial(data,id,len(data)):
                    lab.until(lambda:any(r.inbox.glob('*-'+id.replace('-','')+'/notified')),seconds=20)
                event['outcome']='unread'
            else:
                resp=r.post(data,id,name='Synthetic.'+('png' if kind=='png' else 'jpg'))
                event['outcome']=resp.status_code
                check(resp.status_code==200,'Unexpected response')
        finally:event['ms']=round(1000*(time.perf_counter()-before),3)
        return id
    def verify(full=False):
        lab.until(lambda:not any(r.incoming.iterdir()))
        items=r.items();keys=r.cmd('alerts')
        check(set(keys)=={x['key'] for x in items} and len(keys)==len(set(keys))==len(items)==len(expectedFiles),'Count mismatch')
        check({x['id'] for x in items}==set(expectedFiles),'ID mismatch')
        for item in items:
            h,n=expectedFiles[item['id']]
            check(item['sha256']==h and item['bytes']==n,'Receipt mismatch')
            if full:
                check(digest(r.path(item))==h,'Byte mismatch')
                check(r.path(item).with_name('notified').is_file() and r.path(item).with_name('thumbnail.png').is_file(),'Missing artifacts')
        d.update(receipts=len(items),uniqueAlerts=len(set(keys)),stages=0)
        if full:
            size=sum(p.stat().st_size for p in r.home.rglob('*') if p.is_file())
            check(size<256*2**20,'Profile size')
            d.update(verifiedOriginals=len(items),profileBytes=size)
        persist()
    def perform(action,index):
        try:
            if action=='paced':
                send('portrait' if index==7 else 'png' if index%3==2 else 'jpeg',action)
            elif action=='burst':
                for kind in ('jpeg','png','jpeg'):send(kind,action)
            elif action=='retry':
                lost=send('png','discardReply')
                time.sleep(.25);send('png','sameIdRetry',lost)
            else:send('jpeg',action)
            verify()
        except Exception as e:
            d['errors'].append(dict(awake=elapsed(),action=action,error=type(e).__name__))
            persist()
            if worker.poll()!=None:raise
    def wait_for(offset):
        while (left:=offset-elapsed())>0:
            try:worker.wait(timeout=min(60,max(left,.025)))
            except lab.subprocess.TimeoutExpired:continue
            raise RuntimeError('Receiver stopped')
    try:
        sample('initial-idle')
        if run=='pilot':
            for act in ['first','burst','retry','paced']:perform(act,7)
        else:
            for minute in range(minutes):
                wait_for(minute*60)
                cycle=(minute-15)//50
                part=(minute-15)%50
                within=0<=cycle<4
                phase=('initial-idle' if minute<15 else 'final-idle' if not within else
                       f'cycle-{cycle+1}-'+('paced' if part<15 else 'idle' if part<45 else 'resume'))
                if minute:sample(phase)
                if within:
                    if part<15:perform('initialSend' if minute==15 else 'paced',part)
                    if part==45:perform('firstAfterIdle',cycle)
                    if part==46:perform('burst',cycle)
                    if part==48:perform('retry',cycle)
                if minute%5==0:print(run,minute,phase,len(expectedFiles),len(d['errors']),flush=True)
        wait_for(deadline)
        sample('end-of-idle')
        perform('finalSend',0);verify(True);sample('final')
        d.update(ended=wall().isoformat(),frozenUnchanged=source()==snap)
        check(d['frozenUnchanged'],'Frozen lab changed')
        if run=='rc1':
            check(len(expectedFiles)==81 and len(d['requests'])==85,'Schedule mismatch')
            check(elapsed()>=14400 and time.perf_counter()-t>=14399.9,'Short coverage')
        d['status']='Failed' if d['errors'] else 'Incomplete' if d['gaps'] else ('Passed' if run=='rc1' else 'Completed')
    except BaseException as e:
        d.update(status='Incomplete',ended=wall().isoformat(),failure=type(e).__name__)
        raise
    finally:
        persist()
        print(d['status'],d['awakeSeconds'],d.get('receipts'),d.get('uniqueAlerts'),flush=True)

if __name__=='__main__':
    imgs={'jpeg':lab.fixture(1280,960,'JPEG'),'png':lab.fixture(640,480,'PNG',alpha=True),
          'portrait':lab.fixture(4032,3024,'JPEG',6)}
    minutes=240 if run=='rc1' else 0 if run=='pilot' else int(sys.argv[2])
    with lab.receiver('after') as receiver:
        measure(receiver,imgs,minutes)
    lab.dump('shutdown',{'pidExited':receiver.proc is None,'profileRemoved':not receiver.home.exists(),'at':wall().isoformat()})
