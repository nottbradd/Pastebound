"""Independently audit observed elapsed time, process continuity and schedule from saved evidence."""
from collections import Counter
from pathlib import Path
from datetime import datetime
import hashlib,json,sys,statistics,uuid,zipfile

root=Path(__file__).resolve().parents[2]
e=root/'docs/rc2/evidence'
binary='.work/engineering/lab-after/Lab.dll'
builds={'rc1':(240,'7ad5024f1b62683d2e76474acc9fb3ee862a6d0522a494e089a19c4a49d42fd3'),
        'rc2':(222,'d5a7cdb1ac023fce4b8eca3d28b7e845d0bceebd86451ab45aa76fe65dfb243c')}
def sha(data):return hashlib.sha256(data).hexdigest()
def load(file):return json.loads(file.read_bytes())
def check(value,msg):
    if not value:raise ValueError(msg)
def delta(a,b):return (datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()
def save(path,value):
    tmp=path.with_suffix('.new')
    tmp.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8')
    tmp.replace(path)
def expected(minutes):
    for start in (15,65,115,165):
        for i in range(15):
            yield start+i,('initialSend' if start+i==15 else 'paced'),('portrait' if i==7 else 'png' if i%3==2 else 'jpeg')
        yield start+45,'firstAfterIdle','jpeg'
        for kind in ['jpeg','png','jpeg']:yield start+46,'burst',kind
        yield start+48,'discardReply','png'
        yield start+48,'sameIdRetry','png'
    yield minutes,'finalSend','jpeg'
def analyze(name,progress):
    minutes,dll=builds[name]
    path=e/name/'observations.json'
    raw=path.read_bytes()
    d=json.loads(raw)
    rows=d['samples'];req=d['requests']
    check(d['run']==name and d['requestedMinutes']==minutes,'Unexpected run')
    check(d['sourceSHA256'][binary]==dll and sha((root/'tests/rc2/endurance.py').read_bytes())==d['harnessSHA256'],'Run inputs')
    archive=root/'dist'/('Pastebound-'+name.upper()+'-source.zip')
    with zipfile.ZipFile(archive) as z:
        for key,val in d['sourceSHA256'].items():
            if not key.startswith('.work/'):check(sha(z.read(key))==val,'Frozen source mismatch '+key)
    check(not d['gaps'] and not d['errors'],'Review gaps or errors')
    check(all(row['pid']==d['pid'] for row in rows),'Different receiver')
    check(all(abs(delta(d['processStartUTC'],r['wall'])-r['uptime'])<1 for r in rows),'Unstable process birth')
    spans={}
    for key in ('awake','monotonic','uptime','elapsed','cpuMs','commits','gen2'):
        steps=[b[key]-a[key] for a,b in zip(rows,rows[1:])]
        check(all(s>=0 for s in steps),'Counter decreased '+key)
        if key in ('awake','monotonic','uptime'):
            spans[key]=round(max(steps,default=0),4)
            check(spans[key]<=75,'Blind interval '+key)
    drift=max(abs(r['monotonic']-r['awake']) for r in rows)
    check(drift<1,'Sleep or discontinuity')
    check(min(r['free'] for r in rows)>=8*2**30,'Reserve')
    for i,row in enumerate(rows):
        if i<=minutes:check(abs(row['awake']-60*i)<15,'Missed minute '+str(i))
    series=list(expected(minutes))
    seen=set();fixtures={};resume=[]
    check(len(req)<=len(series),'Too many requests')
    for i,(item,(minute,action,kind)) in enumerate(zip(req,series)):
        check((action,kind)==(item['action'],item['kind']),'Unexpected schedule')
        check(0<=item['awake']-minute*60<30 and item['ms']>0,'Request time outside slot')
        check(item['outcome']==('unread' if action=='discardReply' else 200),'Bad outcome')
        key=str(uuid.UUID(item['id']))
        check(len(bytes.fromhex(item['sha256']))==32 and item['bytes']>0,'Invalid image identity')
        val=(item['sha256'],item['bytes'])
        check(fixtures.setdefault(kind,val)==val,'Fixture changed')
        if action=='sameIdRetry':
            check(req[i-1]['action']=='discardReply' and req[i-1]['id']==key,'Retry changed identity')
        else:check(key not in seen,'Unexpected duplicate')
        seen.add(key)
        if action in ('initialSend','firstAfterIdle','finalSend'):
            prior=0 if not i else req[i-1]['awake']+req[i-1]['ms']/1000
            resume.append(dict(minute=minute,ms=item['ms'],quietSeconds=round(item['awake']-prior,3)))
    for i,row in enumerate(rows):
        scheduled={r['id'] for r in req if r['awake']<row['awake']}
        check(row['commits']==len(scheduled),'Sample commit count')
    print(name,d['status'],d['pid'],d['lastWrite'],round(d['awakeSeconds']/60,4),'awake minutes,',
          len(rows),'samples,',len(req),'attempts,',len(seen),'IDs, max interval',spans,'seconds')
    if progress:return
    check(d['status']==('Passed' if name=='rc1' else 'Completed') and d['frozenUnchanged'],'Unfinished run')
    check(len(rows)==minutes+2 and len(req)==len(series)==85 and
          rows[-1]['phase']=='final' and rows[-2]['phase']=='end-of-idle','Incomplete schedule')
    check(all(rows[-1][k]>=minutes*60 for k in ['monotonic','awake']) and
          req[-1]['awake']>=minutes*60 and rows[-1]['awake']>=req[-1]['awake'],'Insufficient real coverage')
    check(d['receipts']==d['verifiedOriginals']==d['uniqueAlerts']==len(seen)==81 and d['stages']==0,'Final counts')
    check(d['profileBytes']<256*2**20,'Storage cap')
    shutdown=load(e/name/'shutdown.json')
    check(shutdown['profileRemoved'] and shutdown['pidExited'] and delta(d['ended'],shutdown['at'])>=0,'Cleanup')
    def point(i):
        row=rows[i]
        obj={k:row[k] for k in ('handles','threads','cpuMs','gen2','gdi','commits')}
        obj.update({k+'MiB':round(row[k]/2**20,3) for k in ('working','privateBytes','managed','allocated')})
        return obj
    def timing(values):
        return dict(n=len(values),minimum=min(values),median=round(statistics.median(values),3),maximum=max(values))
    ticks=rows[-1]['awake']
    cpusec=(rows[-1]['cpuMs']-rows[0]['cpuMs'])/1000
    idle=[(0,15),(30,60),(80,110),(130,160),(180,210),(215,minutes)]
    idleMeasurements=[dict(start=a,end=b,cpuMs=round(rows[b]['cpuMs']-rows[a]['cpuMs'],4),
                        privateDeltaMiB=round((rows[b]['privateBytes']-rows[a]['privateBytes'])/2**20,3))
                        for a,b in idle]
    return dict(observationsSHA256=sha(raw),status=d['status'],dll=dll,pid=d['pid'],started=d['started'],
        ended=d['ended'],observedAwakeMinutes=round(ticks/60,6),observedMonotonicMinutes=round(rows[-1]['monotonic']/60,6),
        wallMinutes=round(delta(d['started'],d['ended'])/60,6),maxClockDivergenceSec=round(drift,6),maxSampleGapSec=spans,
        samples=len(rows),requests=len(req),actions=Counter(r['action'] for r in req),originalsByFormat=Counter(
            r['kind'] for r in req if r['action']!='sameIdRetry'),receipts=len(seen),verifiedOriginals=d['verifiedOriginals'],
        claims=d['uniqueAlerts'],stages=d['stages'],profileMiB=round(d['profileBytes']/2**20,2),
        minFreeGiB=round(min(r['free'] for r in rows)/2**30,3),shutdown=shutdown,
        cpuSeconds=round(cpusec,3),oneLogicalCpuPercent=round(100*cpusec/ticks,5),firstSendAfterIdle=resume,
        acknowledgedMs={k:timing([r['ms'] for r in req if r['outcome']==200 and r['kind']==k]) for k in fixtures},
        retryMs=[r['ms'] for r in req if r['action']=='sameIdRetry'],
        points={str(i):point(i) for i in (0,15,60,110,160,210,minutes)}|{'postSend':point(-1)},idle=idleMeasurements,
        peaks={k:max(r[k] for r in rows) for k in ['working','peak','privateBytes','managed','handles','gdi','threads']})
if __name__=='__main__':
    progress='--progress' in sys.argv
    result={name:analyze(name,progress) for name in builds}
    if not progress:save(e/'endurance-summary.json',result)
