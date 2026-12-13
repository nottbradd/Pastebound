"""Synthetic fault injection for ONLY the disposable Windows console host."""
from __future__ import annotations
import argparse
import sys
import json
import socket
import ssl
import time
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import win32con
import win32file
import pywintypes

root=Path(__file__).resolve().parents[2]
args=argparse.ArgumentParser()
args.add_argument('--root',type=Path,default=root)
args.add_argument('--output',type=Path,required=True)
params=args.parse_args()
import os
os.environ['PASTEBOUND_LAB_EVIDENCE']=str(params.output.resolve())
sys.path.insert(0,str(params.root.resolve()/'tests/headless'))
from lab import receiver, fixture, sha, headers, check, until, dump

def uid():
    return str(uuid.uuid4())

def damaged(r,body,mode='sameLength'):
    ident=uid()
    r.send(body,ident)
    rec=next(x for x in r.items() if x['id']==ident)
    file=r.path(rec)
    if mode=='missing':
        file.unlink()
    elif mode=='truncated':
        file.write_bytes(body[:117])
    else:
        with file.open('r+b') as f:
            f.seek(len(body)//2)
            f.write(bytes([body[len(body)//2]^1]))
    return rec

def repair(r,rec,body,*,client=None,flag='1',suffix='/repair',digest=None):
    h=headers(body,'Recovery.jpg',digest)
    if flag is not None:
        h['X-Pastebound-Repair']=flag
    res=(client or r.session).post(r.origin+'/api/photos/'+rec['id']+suffix,data=body,headers=h,timeout=20)
    if res.status_code==200:
        ack=res.json()
        check(ack['status']=='received' and ack['id']==rec['id'] and ack['bytes']==len(body) and
              ack['sha256']==sha(body),'Repaired acknowledgement mismatch')
    return res.status_code

def snapshot(r,rec):
    return {p.name:sha(p.read_bytes()) for p in r.path(rec).parent.iterdir() if p.is_file()}

def confirmed(r,rec,body,old,claims):
    until(lambda:not any(r.incoming.iterdir()))
    check(sha(r.path(rec).read_bytes())==sha(body),'Different original')
    files=snapshot(r,rec)
    check(all(old[name]==files[name] for name in ('notified','receipt.json','thumbnail.png')),'Changed metadata or marker')
    saved=[v for k,v in files.items() if k.startswith('preserved-')]
    name=r.path(rec).name
    check(saved==([old[name]] if name in old else []),'Lost or duplicated preserved bytes')
    check(len([row for row in r.items() if row['id']==rec['id']])==1,'Receipt duplication')
    check(len(r.cmd('alerts'))==claims,'Unexpected arrival claim')
    check(r.cmd('pixels '+rec['key']) is True,'Copy-ready decode failed')
    fname=r.cmd('save '+rec['key'])
    check((r.pictures/fname).read_bytes()==body,'Saved wrong bytes')
    return len(saved)

def matrix(r,out):
    rows=[]
    for mode,body in [('missing',fixture()),('truncated',fixture(800,480,'JPEG')),('sameLength',fixture(4032,3024,'JPEG',6))]:
        rec=damaged(r,body,mode)
        old=snapshot(r,rec)
        replay=[]
        for _ in range(3):
            response=r.post(body,rec['id'])
            check(response.status_code==409 and response.json()['code']=='original_damaged','Missing recovery condition')
            replay.append(response.status_code)
            check(snapshot(r,rec)==old,'Ordinary retry wrote to receipt folder')
        check(repair(r,rec,body)==200,'Could not restore original')
        current=snapshot(r,rec)
        check(repair(r,rec,body)==200 and snapshot(r,rec)==current,'Second repair changed good item')
        r.send(body,rec['id'])
        preserved=confirmed(r,rec,body,old,len(rows)+1)
        rows.append(dict(damage=mode,refusals=replay,repair=200,preserved=preserved,
                         originalSHA256=sha(body),bytes=len(body),id=rec['id']))
    r.restart()
    for row in rows:
        rec=next(x for x in r.items() if x['id']==row['id'])
        check(sha(r.path(rec).read_bytes())==row['originalSHA256'],'Restart lost repair')
        check(r.cmd('claim '+rec['key']) is False,'Marker claimed twice')
    check(r.cmd('recent')['count']==3 and not r.cmd('alerts'),'Changed history')
    out.update(items=rows,commits=3,alerts=3,replayedAlerts=0)

def conflicts(r,out):
    image=fixture()
    item=damaged(r,image)
    old=snapshot(r,item)
    with r.client() as c:
        out['unpaired']=repair(r,item,image,client=c)
        r.pair(c)
        out['otherPeer']=repair(r,item,image,client=c)
    out['unknownId']=repair(r,dict(item,id=uid()),image)
    out['differentContents']=repair(r,item,fixture(seed=78))
    out['digestMismatch']=repair(r,item,fixture(seed=75),digest=item['sha256'])
    out['empty']=repair(r,item,b'')
    out['withoutConfirmation']=repair(r,item,image,flag=None)
    out['ambiguousRequest']=repair(r,item,image,suffix='')
    out['unknownFlag']=repair(r,item,image,flag='0')
    check(list(out.values())==[401,409,409,409,422,422,400,400,400],'Unexpected refusal')
    check(snapshot(r,item)==old and len(r.items())==len(r.cmd('alerts'))==1,'Refusal mutated stored data')

def ambiguous(r,out):
    image=fixture()
    item=damaged(r,image)
    folder=r.path(item).parent
    path=folder/'receipt.json'
    valid=path.read_bytes()
    cases=[('unreadable',b'{'),('null',b'null'),('duplicate',b'{"bytes":1,'+valid[1:])]
    for name,changes in [('width',{'width':44}),('bytes',{'bytes':1}),('sender',{'sender':'Different'}),
                         ('format',{'format':'jpg','fileName':'Sample.jpg'}),('id',{'id':uid()}),
                         ('hash',{'sha256':sha(b'other')}),('key',{'key':'wrong'}),('date',{'received':None})]:
        cases.append((name,json.dumps({**item,**changes}).encode()))
    for label,raw in cases:
        path.write_bytes(raw);old=snapshot(r,item)
        out[label]=repair(r,item,image)
        check(out[label]==409 and snapshot(r,item)==old,'Invalid record accepted or edited')
    path.write_bytes(valid)
    second=folder/'original.jpg';second.write_bytes(b'conflicting original')
    old=snapshot(r,item)
    out['multipleOriginals']=repair(r,item,image)
    check(out['multipleOriginals']==409 and snapshot(r,item)==old,'Ambiguous original changed')
    check(len(r.cmd('alerts'))==1 and len(r.items())==1,'Duplicated receipt or alert')

def stream(r,rec,body,n):
    sock=ssl.create_default_context(cafile=str(r.cert)).wrap_socket(
        socket.create_connection(('127.0.0.1',r.port),timeout=15),server_hostname='127.0.0.1')
    request=f"POST /api/photos/{rec['id']}/repair HTTP/1.1\r\nHost: 127.0.0.1:{r.port}\r\nConnection: close\r\n"
    h=headers(body,'Fixture.png')
    h.update({'Cookie':'__Host-pastebound='+r.session.cookies['__Host-pastebound'],
              'Content-Length':str(len(body)),'X-Pastebound-Repair':'1'})
    header=request+''.join(f'{k}: {v}\r\n' for k,v in h.items())+'\r\n'
    sock.sendall(header.encode()+body[:n])
    return sock

def interrupted(r,out):
    body=fixture(1280,960)
    rec=damaged(r,body)
    old=snapshot(r,rec)
    with stream(r,rec,body,512):
        until(lambda:any(r.incoming.iterdir()))
        r.stop(kill=True)
    r.start()
    check(snapshot(r,rec)==old and not any(r.incoming.iterdir()),'Mid-body crash affected original')
    with stream(r,rec,body,len(body)):
        until(lambda:r.path(rec).exists() and sha(r.path(rec).read_bytes())==sha(body))
        until(lambda:not any(r.incoming.iterdir()))
        # Discard the response from a completed repair and lose the process.
        r.stop(kill=True)
    r.start();r.send(body,rec['id'])
    check(repair(r,rec,body)==200,'Recovery after lost repair reply failed')
    out.update(crashes=2,commits=1,preserved=confirmed(r,rec,body,old,0),additionalAlerts=0)

def preservation_failure(r,out):
    # Hold the already flushed stage without delete sharing. This permits image
    # reads and the preservation move, then blocks final publication.
    import http.client
    body=fixture(4032,3024,'JPEG',6)
    rec=damaged(r,body)
    old=snapshot(r,rec)
    def acquire():
        try:
            return win32file.CreateFile(str(part),win32con.GENERIC_READ,win32con.FILE_SHARE_READ|win32con.FILE_SHARE_WRITE,
                                        None,win32con.OPEN_EXISTING,0,None)
        except pywintypes.error as err:
            if err.winerror not in (2,3,32):raise
    with stream(r,rec,body,512) as sock:
        part=until(lambda:next(r.incoming.glob('stage-*/upload.tmp'),None))
        sock.sendall(body[512:])
        hold=until(acquire)
        try:
            reply=http.client.HTTPResponse(sock)
            reply.begin();reply.read()
            out['blockedStatus']=reply.status
            check(reply.status==503,'Publication failure claimed success')
            check(not r.path(rec).exists(),'Expected second rename to be blocked')
            kept=list(r.path(rec).parent.glob('preserved-*'))
            check(len(kept)==1 and sha(kept[0].read_bytes())==old[r.path(rec).name],'Prior data not retained')
        finally:hold.Close()
    r.restart()
    check(r.post(body,rec['id']).status_code==409,'Retry acted as repair')
    check(repair(r,rec,body)==200,'Could not recover after blocked move')
    out.update(preserved=confirmed(r,rec,body,old,0),recovered=200,commits=1,additionalAlerts=0)

def repeated(r,out):
    body=fixture(1280,960,'JPEG')
    rec=damaged(r,body)
    old=snapshot(r,rec)
    def submit(_):
        with r.client() as client:
            client.cookies.update(r.session.cookies)
            return repair(r,rec,body,client=client)
    with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(submit,range(16)))
    check(codes==[200]*16,'Concurrent repairs did not converge')
    out.update(acknowledged=len(codes),commits=1,alerts=1,preserved=confirmed(r,rec,body,old,1))

def run():
    report={}
    for fn in (matrix,conflicts,ambiguous,interrupted,preservation_failure,repeated):
        result={}
        try:
            with receiver('after') as r:fn(r,result)
            result['result']='Passed'
        except Exception as exc:
            result.update(result='Failed',reason=str(exc) if isinstance(exc,AssertionError) else type(exc).__name__)
        report[fn.__name__]=result
        dump('repairs',report)
        print(fn.__name__,result,flush=True)
    return any(v['result']!='Passed' for v in report.values())

if __name__=='__main__':sys.exit(run())
