"""Exercise temporary Windows directory contention at the atomic receipt rename."""
from opal_desktop import *
import win32file
def occupied(r):
    r.restart(quiet=True)
    id=str(uuid.uuid4());path='/api/photos/'+id;digest=hashlib.sha256(PNG).hexdigest()
    headers={'X-Pastebound':'1','X-Photo-SHA256':digest,'X-Photo-Name':'Rename.png'}
    context=ssl.create_default_context(cafile=str(r.cert))
    with context.wrap_socket(socket.create_connection(('127.0.0.1',r.port)),server_hostname='127.0.0.1') as sock:
        req=f'POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{r.port}\r\nConnection: close\r\nContent-Length: {len(PNG)}\r\nCookie: __Host-pastebound={r.s.cookies["__Host-pastebound"]}\r\n'
        req+=''.join(f'{k}: {v}\r\n' for k,v in headers.items())+'\r\n'
        sock.sendall(req.encode()+PNG[:4096])
        stage=eventually(lambda:next((r.profile/'incoming').glob('stage-*'),None))
        # A handle to this run's staging directory allows reads/writes but excludes renaming.
        handle=win32file.CreateFile(str(stage),1,win32con.FILE_SHARE_READ|win32con.FILE_SHARE_WRITE,
                        None,win32con.OPEN_EXISTING,win32con.FILE_FLAG_BACKUP_SEMANTICS,None)
        try:
            sock.sendall(PNG[4096:])
            eventually(lambda:(stage/'receipt.json').exists() or (r.profile/'receiver.log').exists() or r.items(),5)
            time.sleep(.24)
            assert not r.items()
        finally:handle.Close()
        buf=b''
        while chunk:=sock.recv(8192):buf+=chunk
        print(buf.splitlines()[0])
        assert b'200 OK' in buf and len(r.items())==1
    rec=r.send('Rename.png',id=id);assert rec['sha256']==digest
    assert len(r.items())==1 and not list((r.profile/'incoming').iterdir())
    report('rename',deniedRenameMs=240,publicReceiptsWhileHeld=0,afterRelease=200,receiptsAfterRetry=1,stagingEmpty=True)
if __name__=='__main__':
    with trial() as r:r.pair();occupied(r)
