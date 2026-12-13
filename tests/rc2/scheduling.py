"""Controller-only timings, intentionally no UI or window creation."""
import argparse,json,sys,threading
from contextlib import ExitStack
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b

class ControllerReceiver(b.Receiver):
    def read(self):
        # These scans run over newly created files, which can take more than 45s.
        timer=threading.Timer(180,self.proc.kill)
        timer.start()
        try:
            line=self.proc.stdout.readline()
            b.require(line,'Missing probe response')
            return json.loads(line)
        finally:
            timer.cancel()

def run(dll,output):
    rows=[]
    evidence={'clock':'C# Stopwatch with a console queue, excludes rendering, WPF and physical input',
              'started':b.utc(),'labSha256':b.digest(dll),'scriptSha256':b.digest(Path(__file__)),
              'disk':b.disk(),'cases':rows,'complete':False}
    def save():
        tmp=output.with_suffix('.tmp')
        tmp.write_text(json.dumps(evidence,indent=2)+'\n')
        tmp.replace(output)
    for size in (0,1,1000,5000,'mixed'):
        with b.isolated(dll,ControllerReceiver) as r,ExitStack() as stack:
            expected,metadata=b.mixed(r,stack) if size=='mixed' else b.metadata(r,size)
            case={'size':size,**metadata,'attempts':[]}
            rows.append(case)
            for action in (('browse','open','hint','popup') if expected else ('open',)):
                # A known target comes from a real record already in memory as in
                # popup expansion. Resolving that input is outside the stopwatch.
                key=expected[-1] if action=='popup' else expected[0] if action=='hint' else None
                cmd='historyProbe '+action+(' '+key if key else '')
                row=r.cmd(cmd);case['attempts'].append(row);save()
                b.require(row.get('failed')==False and row.get('count')==len(expected),'Read error')
                if expected:
                    b.require(row['firstKey']==row['finalKey'] and row['finalKey'] in expected,'Selection changed')
                    b.require(row['newestKey']==expected[0] and row['index']==expected.index(row['finalKey']),'Ordering changed')
                    if key:b.require(row['firstKey']==key,'Wrong target')
                    if action=='open':b.require(row['firstKey']==expected[0],'Wrong newest')
                else:b.require(row['index']==-1,'Unexpected selection')
                print(size,action,'returned',row['returnedMs'],'available',row['availableMs'],'complete',row['completedMs'],flush=True)
    evidence.update(complete=True,ended=b.utc());save()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--lab',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    dll=args.lab.resolve(strict=True)
    b.require(dll.is_relative_to(b.ROOT/'.work/rc2') and dll.name=='Lab.dll' and b.digest(dll)!=b.RC1_HASH,'Choose RC2 lab')
    b.require(not args.output.exists(),'Choose fresh output')
    args.output.parent.mkdir(exist_ok=True,parents=True)
    run(dll,args.output)
