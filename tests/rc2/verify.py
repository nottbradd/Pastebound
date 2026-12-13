"""Verify old archives, release inputs, named comparisons, faults and candidate package."""
from pathlib import Path
import hashlib,struct,sys,zipfile,json,zlib
from analyze import root,e,check,sha,save,load,builds,binary
dist=root/'dist'
final=e/'final'
def digest(p):
    with p.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()
def verified_inputs():
    original=load(e/'frozen.json')
    preserved={k:v for k,v in original.items() if k.startswith(('dist/','docs/engineering/'))}
    for k,v in preserved.items():check(digest(root/k)==v,'Changed protected input '+k)
    snaps={}
    report={}
    for run in builds:
        path=dist/('Pastebound-'+run.upper()+'-source.zip')
        with zipfile.ZipFile(path) as z:
            check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),'CRC or duplicate files')
            snaps[run]={k:sha(z.read(k)) for k in z.namelist()}
        h=digest(path)
        if run=='rc1':
            check(h=='281ad836b350a44b233797267df7ee0c948e56dd0ed33b826ecbd7eac67b1fbc','RC1 pin')
            check(snaps[run]=={k:v for k,v in original.items() if k not in preserved},'RC1 source preservation')
        else:
            snapshot=load(e/'rc2-source.json')
            check(h==snapshot['sourceZip'] and snapshot['files']==snaps[run],'RC2 input archive')
            for k,v in snaps[run].items():check(digest(root/k)==v,'Live tree differs '+k)
            current={p.relative_to(root).as_posix() for p in (root/'src/Pastebound').rglob('*')
                     if p.is_file() and not set(p.relative_to(root).parts)&{'bin','obj'}}
            check(current=={k for k in snaps[run] if k.startswith('src/')},'Additional product file')
        observations=load(e/run/'observations.json')
        for k,v in observations['sourceSHA256'].items():
            if k.startswith('.work/'):
                if run=='rc2':check(snapshot['build'][Path(k).name]==v,'Candidate lab assembly mismatch')
            else:check(snaps[run][k]==v,'Wrong run inputs')
            check(digest(root/'.work/rc2'/run/k)==v,'Frozen lab changed')
        check(observations['sourceSHA256'][binary]==builds[run][1],'Wrong lab')
        report[run]=dict(files=len(snaps[run]),archive=h,lab=builds[run][1])
    report.update(unchangedProtected=len(preserved),priorDocs=sum(k.startswith('docs/') for k in preserved),
        protected=preserved,changes=sorted(k for k in snaps['rc1'].keys()|snaps['rc2'].keys()
                                          if snaps['rc1'].get(k)!=snaps['rc2'].get(k)))
    return report

def verdicts(obj):
    return {k:v['result'] if type(v)==dict else v for k,v in obj.items() if k not in ('engine','physicalPhone')}
def verdict(path):return verdicts(load(path))
def run_checks():
    old=root/'docs/engineering/evidence'
    names={}
    for group,n in [('regression-after',13),('sender-after',9),('additional-after',7),('stress',8),('recovery',8),('migration',8)]:
        file=group+'.json'
        a,b=verdict(old/file),verdict(final/file)
        check(len(b)==n and a==b and set(b.values())=={'Passed'},'Named checks changed in '+group)
        names[group]=b
    check(sum(map(len,names.values()))==53,'Missing original checks')
    controls={}
    for group,n in [('regression-before',5),('sender-before',3),('additional-before',1)]:
        data=verdict(final/(group+'.json'))
        check(data==verdict(old/(group+'.json')) and list(data.values()).count('Failed')==n,'Control counts')
        controls[group]=[key for key,val in data.items() if val=='Failed']
    ui=load(final/'viewfinder/viewfinder-after.json')
    check(ui['labSha256']==builds['rc2'][1],'Viewfinder binary')
    for name,h in ui['sources'].items():
        path=root/'src/Pastebound'
        if not (path/name).exists():path=path/'Sender'
        check(digest(path/name)==h,'Viewfinder source mismatch')
    extras={}
    for group,n,data in [('viewfinder',24,verdicts(ui['checks'])),('repair',6,verdict(final/'repairs.json')),
                         ('rc1Migration',8,verdict(final/'migration-rc1.json')),
                         ('recent',13,verdicts(load(final/'history/run-1.json')['checks']))]:
        check(len(data)==n and set(data.values())=={'Passed'},group)
        extras[group]=data
    for i in (2,3):
        check(verdicts(load(final/'history'/('run-%d.json'%i))['checks'])==extras['recent'],'Repeat controller')
    downgrade=load(final/'downgrade.json')
    check(downgrade['RC1']['result']=='Passed' and downgrade['M1.5']['result']=='Failed'
          and downgrade['M1.5']['expectedControl'],'Downgrade control')
    return dict(original=names,new=extras,controls=controls,downgrade=downgrade)

def history():
    fixtures={}
    measurements={}
    for build in builds:
        for suffix in ['', '-repeat']:
            key=build+'-scans'+suffix
            d=load(e/'baseline'/(key+'.json'))
            check(d['complete'] and d['labSha256']==builds[build][1],'Wrong comparison binary')
            values=measurements[key]={}
            for c in d['cases']:
                s=c['fixture'];stream=c.get('metadataStreamSha256',c.get('inputStreamSha256'))
                check(stream and stream==fixtures.setdefault(s,stream),'Fixture mismatch')
                check(len(c['samples'])==5 and all(x['orderAndMembershipMatch'] and x['count']==(28 if s=='mixed' else s)
                      for x in c['samples']),'Membership or order')
                if s=='mixed':check(c['countAfterUnlock']==29,'Recovery')
                values[s]=[c[k] for k in ('firstMs','repeatMedianMs','repeatMinMs','repeatMaxMs')]
            check(list(values)==[0,1,1000,5000,'mixed'],'Missing size')
    probe=load(final/'scheduling.json')
    check(probe['complete'] and probe['labSha256']==builds['rc2'][1],'Wrong scheduling binary')
    check([c['size'] for c in probe['cases']]==list(fixtures),'Missing controller timings')
    for case in probe['cases']:
        check(case.get('metadataStreamSha256',case.get('inputStreamSha256'))==fixtures[case['size']],'Timing fixtures')
    return measurements

def package():
    name='Pastebound-M1.5.1-rc2-win-x64'
    path=dist/(name+'.zip');exe=dist/name/'Pastebound.exe'
    manifest={row.split('  ')[1]:row.split('  ')[0] for row in (dist/'M1.5.1-rc2-SHA256SUMS.txt').read_text('ascii').splitlines()}
    check(manifest=={p.name:digest(p) for p in [path,exe]},'Package checksum mismatch')
    files={'Pastebound.exe':exe,'README.md':root/'docs/rc2/start.md','iPhone.md':root/'docs/iPhone.md',
           'native-shortcuts.md':root/'docs/native-shortcuts.md','THIRD-PARTY-NOTICES.txt':root/'THIRD-PARTY-NOTICES.txt'}
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None and sorted(z.namelist())==sorted(files),'Package members')
        for k,v in files.items():check(sha(z.read(k))==digest(v),'Package mismatch '+k)
    with exe.open('rb') as f:
        check(f.read(2)==b'MZ','MZ')
        f.seek(60);f.seek(struct.unpack('<I',f.read(4))[0]);check(f.read(6)==b'PE\x00\x00\x64\x86','x64')
    # Inspect this specific compressed single-file build without running it.
    # Confirm the assembly by full digest, not simply by locating its file name.
    bundle=exe.read_bytes()
    entry=b'Pastebound.dll'
    pos=bundle.rfind(entry)
    check(pos>26,'Missing app assembly')
    start,size,length,kind,n=struct.unpack('<qqqBB',bundle[pos-26:pos])
    check(kind==1 and n==len(entry) and 0<start<start+length<pos and 0<size<8*2**20,'Unexpected bundle record')
    code=zlib.decompress(bundle[start:start+length],-15)
    artifact=root/'src/Pastebound/bin/Release/net10.0-windows10.0.26100.0/win-x64/Pastebound.dll'
    check(len(code)==size and sha(code)==digest(artifact),'Bundle differs from release output')
    assets={}
    for p in sorted((root/'src/Pastebound/Sender').iterdir()):
        if p.is_file():
            check(code.count(p.read_bytes())==1,'Unexpected embedded asset '+p.name)
            assets[p.name]=digest(p)
    check(len(assets)==7,'Unexpected sender inputs')
    return dict(verified=manifest,files=list(files),crc=True,platform='PE x64',launched=False,
                embeddedAssembly=sha(code),senderAssets=assets)

if __name__=='__main__':
    report=dict(inputs=verified_inputs(),suites=run_checks())
    print('Input preservation, 53 named checks, 51 new checks and downgrade controls verified')
    if '--inputs' not in sys.argv:
        report['history']=history()
        if '--prepublish' not in sys.argv:report['package']=package()
        save(e/'verification.json',report)
        print('History timings and comparisons verified',report.get('package',{}))
