"""Candidate-only state and storage checks plus repeatable synthetic stress runs."""
from regression import *
from collections import Counter
import struct,zlib

def isolated(r,out):
    code=r.cmd('lock')
    check(code.get('error')=='IOException','Alias was able to acquire profile twice')
    r.pair();data=fixture();r.send(data)
    old=(r.profile/'devices.json').read_bytes()
    manual=r.incoming/'stage-not-ours';manual.mkdir()
    (manual/'keep').write_bytes(b'keep')
    for damage in (b'null',b'[null]',b'[{',b'[{"id":"bad"}]'):
        r.stop()
        (r.profile/'devices.json').write_bytes(damage)
        r.start()
        check(r.cmd('pair').get('error')=='InvalidDataException','Issued new pairing on damaged profile')
        check(r.post(data).status_code==401,'Damaged credentials accepted')
        check((r.profile/'devices.json').read_bytes()==damage,'Credential file overwritten')
        check(r.cmd('recent')['count']==1,'History unavailable')
    r.stop();(r.profile/'devices.json').write_bytes(old);r.start()
    check(r.session.get(r.origin+'/api/device',timeout=5).ok,'Restored credential rejected')
    check((manual/'keep').read_bytes()==b'keep','Unowned files removed')
    out.update(aliasRejected=True,credentialDamageCases=4,restored=True,unrelatedStageUntouched=True)
def move(r,out):
    folder=r.home/'hold';folder.mkdir()
    handle=win32file.CreateFile(str(folder),1,win32con.FILE_SHARE_READ|win32con.FILE_SHARE_WRITE,None,
                                win32con.OPEN_EXISTING,win32con.FILE_FLAG_BACKUP_SEMANTICS,None)
    try:
        fail=r.cmd('move')
        check('hr' in fail,'Hold ineffective')
        out.update(systemError=f"0x{fail['hr']&0xffffffff:08X}",exception=fail['error'])
    finally:handle.Close()
    check(r.cmd('move') is True,'Release ineffective')
    out['afterRelease']='renamed'
def bad_save(r,out):
    r.pair();data=fixture();r.send(data)
    original=r.items()[0];cmd='saveAction '+original['key']
    before=r.path(original).read_bytes()
    r.path(original).write_bytes(b'a'*len(before))
    check(not r.cmd(cmd)['success'] and not list(r.pictures.iterdir()),'Damaged export or leftover temp')
    r.path(original).write_bytes(before)
    check(r.cmd(cmd)['success'] and (r.pictures/original['fileName']).read_bytes()==data,'Recovery failed')
    out.update(refusedDamaged=True,publishedOnlyGood=True)
def formats(r,out):
    r.pair()
    im=Image.open(io.BytesIO(fixture(320,240)))
    for mode,fmt in [('L','JPEG'),('CMYK','JPEG'),('P','PNG'),('1','PNG'),('L','PNG'),('LA','PNG'),('RGBA','PNG')]:
        s=io.BytesIO();im.convert(mode).save(s,fmt)
        data=s.getvalue();id=uid();response=r.post(data,id)
        out[mode+'-'+fmt]=response.status_code
        check(response.ok,'Unsupported decoder variant '+mode)
        rec=next(x for x in r.items() if x['id']==id)
        check(r.path(rec).read_bytes()==data and Image.open(r.path(rec).with_name('thumbnail.png')).size==(240,180),'Output mismatch')
    data=fixture(160,120,alpha=True)
    id=uid();r.send(data,id);rec=next(x for x in r.items() if x['id']==id)
    with Image.open(r.path(rec).with_name('thumbnail.png')) as thumb:
        alpha=thumb.convert('RGBA').getchannel('A').getextrema()
        check(alpha[0]<5 and alpha[1]>250,'Alpha lost in preview')
        out.update(alphaRange=alpha)
def pixels(r,item,ref):
    if r.cmd('pixels '+item['key']) is not True:return False
    with Image.open(r.home/'decoded.png') as img:
        return img.size==ref.size and max(ImageStat.Stat(ImageChops.difference(img.convert('RGB'),ref)).mean)<2
def png_metadata(r,out):
    r.pair()
    for n in range(1,9):
        data=fixture(432,288,'PNG',orientation=n)
        id=uid();r.send(data,id)
        item=next(x for x in r.items() if x['id']==id)
        ref=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
        with Image.open(r.path(item).with_name('thumbnail.png')) as t:
            err=ImageStat.Stat(ImageChops.difference(t.convert('RGB'),ref.resize(t.size))).mean
            out[str(n)]=(item['width'],item['height'])==ref.size and max(err)<9 and pixels(r,item,ref) and r.path(item).read_bytes()==data
    check(all(out.values()),'PNG eXIf orientation differs from EXIF-aware reference')
def png_variants(r,out):
    r.pair()
    original=fixture(432,288,'PNG')
    im=Image.open(io.BytesIO(original))
    rotated=im.transpose(Image.Transpose.ROTATE_270)
    def tag(o,offset=8,count=1):
        return b'II'+struct.pack('<HIHHHIHHi',42,offset,1,274,3,count,o,0,0)
    for label,exif,turn in [('little-endian',tag(6),True),('offset',tag(6,0xffffffff),False),
                            ('count',tag(6,count=17),False),('invalid',tag(9),False),('empty',b'',False),
                            ('oversize',tag(6)+bytes(65536),False),('after-IDAT',tag(6),True)]:
        chunk=b'eXIf'+exif
        pos=-12 if label=='after-IDAT' else 33
        data=original[:pos]+struct.pack('>I',len(exif))+chunk+struct.pack('>I',zlib.crc32(chunk))+original[pos:]
        id=uid();r.send(data,id)
        item=next(x for x in r.items() if x['id']==id)
        out[label]=pixels(r,item,rotated if turn else im) and r.path(item).read_bytes()==data
    crc_bad=original[:33]+struct.pack('>I',len(exif))+chunk+struct.pack('>I',zlib.crc32(chunk)^1)+original[33:]
    (r.home/'metadata.png').write_bytes(crc_bad)
    out['bad-crc-forces-upright']=r.cmd('orientation')==1
    check(all(out.values()),'Metadata affected output incorrectly')
def jpeg_pixels(r,out):
    r.pair()
    for n in range(1,9):
        data=fixture(432,288,'JPEG',orientation=n)
        id=uid();r.send(data,id)
        item=next(x for x in r.items() if x['id']==id)
        ref=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
        out[str(n)]=pixels(r,item,ref)
    check(all(out.values()),'JPEG pixels differ from EXIF-aware reference')
def quick(version='after'):
    results={}
    cases=(formats,png_metadata,jpeg_pixels) if version=='before' else (isolated,move,bad_save,formats,png_metadata,jpeg_pixels,png_variants)
    for case in cases:
        out={};results[case.__name__]=out
        try:
            with receiver(version,False) as r:case(r,out)
            out['result']='Passed'
        except Exception as err:out.update(result='Failed',reason=str(err) if type(err)==AssertionError else type(err).__name__)
        print(case.__name__,out,flush=True);dump('additional-'+version,results)
    return any(x['result']=='Failed' for x in results.values())
def warm(version):
    data=fixture(1600,1200,'JPEG')
    with receiver(version) as r:
        r.send(data)
        start=r.cmd('collected')
        check(r.cmd('warm') is True,'Warm command failed')
        time.sleep(4);end=r.cmd('collected')
        row={'queued':12,'delayMs':25,'inputBytes':len(data),'cpuMs':end['cpuMs']-start['cpuMs'],'peakWorkingSet':end['peak'],'gdiEnd':end['gdi'],'handlesEnd':end['handles']}
        print(version,row);dump('warm-'+version,row)

def soak(version,n=1000):
    imgs=[fixture(1024,768,'PNG' if i%3==0 else 'JPEG',seed=i+20) for i in range(6)]
    out={'target':n,'inputs':[len(img) for img in imgs],'snapshots':[]}
    with receiver(version) as r:
        for i in range(12):r.send(imgs[i%6])
        out['start']=r.cmd('collected');rows=Counter()
        for i in range(n):
            img=imgs[i%6]
            result=r.post(img)
            rows[('png' if i%3==0 else 'jpeg')+str(result.status_code)]+=1
            if (i+1)%100==0:
                sample=r.cmd('sample')
                sample.update(n=i+1)
                out['snapshots'].append(sample)
                out['responses']=dict(rows);dump('soak-'+version,out)
                print(i+1,round(sample['privateBytes']/1048576,2),dict(rows),flush=True)
                time.sleep(.12)
        time.sleep(4);out['rest']=r.cmd('sample')
        out['collected']=r.cmd('collected')
        out['recentMs']=r.cmd('recent')['ms']
        check(all(k.endswith('200') for k in rows),'Transfer failure in soak')
        committed(r,n+12);out.update(complete=True,stages=0,events=n+12)
        dump('soak-'+version,out)
if __name__=='__main__':
    if sys.argv[1]=='quick':sys.exit(quick(sys.argv[2] if len(sys.argv)>2 else 'after'))
    if sys.argv[1]=='warm':warm(sys.argv[2])
    if sys.argv[1]=='soak':soak(sys.argv[2])
