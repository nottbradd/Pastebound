"""Concurrent duplicate deliveries of the same PNG to an isolated published receiver."""
from concurrent.futures import ThreadPoolExecutor
import uuid
from windows_support import *

with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp:
    home=pathlib.Path(temp);r=Receiver(home)
    try:
        r.start();url,_=r.qr();invite=parse_qs(urlsplit(url).fragment)['pair'][0]
        session=requests.Session();session.verify=str(r.cert)
        pair=session.post(r.origin+'/api/pair',json={'invite':invite,'name':'Retry QA'},headers={'X-Pastebound':'1'},timeout=5);pair.raise_for_status()
        body=(ROOT/'tests/fixtures/astronaut.png').read_bytes();digest=hashlib.sha256(body).hexdigest();id=str(uuid.uuid4())
        headers={'X-Pastebound':'1','X-Photo-SHA256':digest,'X-Photo-Name':'Repeated.png','Content-Type':'image/png'}
        def send(_):
            res=requests.post(r.origin+'/api/photos/'+id,data=body,headers=headers,cookies=session.cookies.get_dict(),verify=str(r.cert),timeout=12)
            assert res.status_code==200,(res.status_code,(r.profile/'receiver.log').read_text() if (r.profile/'receiver.log').exists() else res.text)
            assert res.json()['id']==id and res.json()['sha256']==digest
            return res.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(send,range(16)))
        assert len(r.items())==1
        bad=session.post(r.origin+'/api/photos/'+str(uuid.uuid4()),data=body,headers={**headers,'X-Photo-SHA256':'0'*64},timeout=8)
        assert bad.status_code==422 and len(r.items())==1 and not list((r.profile/'incoming').iterdir())
        result={'concurrentClients':2,'matchingPNGRequests':len(responses),'successfulReceipts':len(responses),'distinctItems':1,'badDigest':422,'stagingEmpty':True}
        (EVIDENCE/'concurrent-retry.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    finally:r.stop();clear_test_notices(home)
