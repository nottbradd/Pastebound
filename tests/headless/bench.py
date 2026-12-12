"""Release receiver-core measurements. All timings are real elapsed milliseconds."""
from lab import *
import platform, sys, statistics
from math import ceil

def timed(f):
    t=time.perf_counter_ns();f();return (time.perf_counter_ns()-t)/1e6
def stats(samples):
    return {'n':len(samples),'median':round(statistics.median(samples),3),'p95':round(sorted(samples)[ceil(.95*len(samples))-1],3)}
def diff(a,b):
    return {k:b[k]-a[k] for k in ['cpuMs','allocated','gen2','handles','gdi','working','privateBytes','managed']}
def run(version,tag):
    results={'version':version,'trial':tag,'windows':platform.version(),'workers':os.cpu_count()}
    def save():
        dump('bench-'+version+'-'+tag,results)
    samples={'png':fixture(1280,960,alpha=True),'jpg':fixture(1920,1080,'JPEG'),'camera':fixture(4032,3024,'JPEG',6)}
    results['inputs']={k:{'bytes':len(v),'sha256':sha(v)} for k,v in samples.items()}
    r=Receiver(version)
    try:
        results['firstStartMs']=timed(r.start);r.pair()
        def ping():
            check(r.session.get(r.origin+'/api/device',timeout=6).ok,'connection failed')
        warm=[]
        for _ in range(5):
            r.stop();warm.append(timed(r.start));ping()
        results['warmStartMs']=warm;save()
        a=r.cmd('sample');t=time.monotonic();time.sleep(20)
        b=r.cmd('sample');secs=time.monotonic()-t
        results['idle']={'seconds':secs,'oneCorePercent':100*diff(a,b)['cpuMs']/1000/secs,'start':a,'end':b};save()
        print(version,tag,'startup',stats(warm),'idle cpu',results['idle']['oneCorePercent'])
        for key,data in samples.items():
            (r.home/'sample').write_bytes(data)
            cmd='bench '+sha(data)
            r.cmd(cmd)
            micro=[r.cmd(cmd) for _ in range(9 if key!='camera' else 6)]
            check('decode' in micro[-1],'Microbench failed')
            r.send(data)
            r.cmd('collected')
            a=r.cmd('sample')
            timings=[timed(lambda:r.send(data)) for _ in range(16 if key!='camera' else 9)]
            b=r.cmd('sample')
            results[key]={'microMs':micro,'postMs':timings,'delta':diff(a,b),'peak':b['peak']}
            print(key,stats(timings),'allocation/transfer',diff(a,b)['allocated']//len(timings))
            save()
        # Separate steady-state series, without forced GC between batches.
        r.restart();ping()
        data=samples['jpg']
        for _ in range(10):r.send(data)
        history=[r.cmd('collected')]
        times=[]
        for batch in range(8):
            times.extend(timed(lambda:r.send(data)) for i in range(20))
            history.append(r.cmd('sample'))
            results['series']={'postMs':times,'snapshots':history};save()
        time.sleep(3);results['afterRest']=r.cmd('sample');results['afterGC']=r.cmd('collected')
        total=len(r.items());check(total==16*2+9+3+10+160,'Wrong durable receipt count')
        r.cmd('recent')
        recent=[r.cmd('recent') for _ in range(18)]
        check(all(x['count']==total for x in recent),'Recent lost receipts')
        results['recent']={'nItems':total,'ms':[x['ms'] for x in recent]}
        results['complete']=True;save()
        print('series',stats(times),'recent',stats(results['recent']['ms']))
    finally:r.close()
if __name__=='__main__':
    for key in sys.argv[1:]:
        run(*key.split(':'))
