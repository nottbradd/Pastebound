"""Regenerate tables from the completed trial block, including any negative deltas."""
from lab import ART,check
from statistics import median
from math import ceil
import json

def read(key):
    return json.loads((ART/(key+'.json')).read_text())
def ms(x):
    return round(x,2)
def pct(a,b):
    return f'{(b/a-1)*100:+.1f}%' if a else '—'
def p95(samples):
    return sorted(samples)[ceil(.95*len(samples))-1]
def med(samples):
    return median(samples)
def spread(n):
    return f'{n:,.2f}'
def both(runs,fn):
    return [fn(v) for v in runs]
def flat(group,get):
    return [value for each in group for value in get(each)]

def chart(soak):
    # Render only the measured data, and retain the equivalent accessible table.
    def y(value):
        return 267-187*(value-15)/25
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 336" role="img" aria-labelledby="title desc">',
         '<title id="title">Receiver private memory over 1,000 mixed transfers</title>',
         '<desc id="desc">The candidate peaks by 200 transfers and settles around 28 MiB. Baseline varies around 23 to 30 MiB. Full samples are in the adjacent table.</desc>',
         '<rect width="800" height="336" rx="14" fill="#fffdfb"/>',
         '<g font-family="Segoe UI,Arial,sans-serif" fill="#321e24" font-size="14">',
         '<text x="26" y="31" font-weight="600" font-size="19">Private memory during 1,000 transfers</text>',
         '<text x="26" y="55">MiB · sampled every 100 receipts, before forced collection</text>']
    for n in range(15,41,5):
        svg.append(f'<path d="M66 {y(n):.1f}H760" stroke="#e0d5d6"/><text x="53" y="{y(n)+5:.1f}" text-anchor="end">{n}</text>')
    for i in range(11):
        svg.append(f'<text x="{66+69*i}" y="293" text-anchor="middle">{i*100:,}</text>')
    svg.append('<text x="410" y="320" text-anchor="middle">Completed transfers after warm-up</text>')
    for v,(name,color,leg) in enumerate([('M1.5','#356475',549),('RC1','#681f2c',665)]):
        dash='' if v else ' stroke-dasharray="7 4"'
        samples=[soak[v]['start'],*soak[v]['snapshots']]
        coords=[(66+69*i,y(d['privateBytes']/2**20)) for i,d in enumerate(samples)]
        poly=' '.join(f'{x},{h:.2f}' for x,h in coords)
        svg.append(f'<polyline points="{poly}" stroke="{color}" stroke-width="2.8" fill="none"{dash}/>')
        svg.append(f'<path d="M{leg} 34h35" stroke="{color}" stroke-width="3"{dash}/><text x="{leg+43}" y="39" font-weight="600">{name}</text>')
        for x,h in coords:
            svg.append(f'<circle cx="{x}" cy="{h:.2f}" r="3.5" fill="{color}"/>')
    svg.append('</g></svg>')
    (ART/'memory.svg').write_text('\\n'.join(svg),encoding='utf8')

def run():
    phases=['before','after']
    runs=[[read(f'bench-{side}-{i}') for i in range(4,7)] for side in phases]
    soak=[read('soak-'+side) for side in phases]
    warm=[read('warm-'+side) for side in phases]
    first=runs[0][0]
    check(all(v['version']==phase and str(v['trial'])==str(n) for phase,group in zip(phases,runs)
              for n,v in enumerate(group,4)),'Wrong trial IDs')
    check(all(v['complete'] and v['inputs']==first['inputs'] and len(v['series']['postMs'])==160 and
              v['recent']['nItems']==214 for trial in runs for v in trial),'Incomplete or mismatched benchmark inputs')
    check(all(v['complete'] and v['target']==1000 and v['events']==1012 and v['stages']==0 and
              v['responses']=={'png200':334,'jpeg200':666} for v in soak),'Incomplete soak')
    rows=[]
    def put(s=''):
        rows.append(s)
    def table(cols):
        put()
        put('| '+' | '.join(cols)+' |')
        put('| --- |'+' ---: |'*(len(cols)-1))
    def comparison(name,a,b,fmt=spread,rel=True):
        put(f'| {name} | {fmt(a)} | {fmt(b)} |'+(f' {pct(a,b)} |' if rel else ''))
    def dist(name,get):
        a,b=both(runs,lambda g:flat(g,get))
        check(len(a)==len(b),'Mismatched sample sizes')
        put(f'| {name} | {len(a)} | {med(a):.2f} | {med(b):.2f} | {pct(med(a),med(b))} | {p95(a):.2f} | {p95(b):.2f} |')
    mib=2**20
    put('# Measured results')
    put()
    put('Generated from recorded values by [summarize.py](../../../tests/headless/summarize.py). See the [test method](../tests.md) for scope and limitations. B is the M1.5 source snapshot. C is the RC1 source. Times are milliseconds unless marked. Changes are C relative to B. A positive change indicates a higher reading. MiB is 1,048,576 bytes.')
    put()
    put('## Start and idle')
    put()
    put('Median of three fresh profiles, 15 restarts and three 20-second idle windows per version. The idle readings are snapshots at the end of each window. CPU uses the difference in processor time across the window.')
    table(['Measurement','B','C','Change'])
    for label,get in [
        ('New profile and certificate, ms',lambda g:med(x['firstStartMs'] for x in g)),
        ('Existing profile, ms',lambda g:med(flat(g,lambda x:x['warmStartMs']))),
        ('Existing profile p95, ms',lambda g:p95(flat(g,lambda x:x['warmStartMs']))),
        ('CPU, % of one logical processor',lambda g:med(x['idle']['oneCorePercent'] for x in g)),
        ('Working set, MiB',lambda g:med(x['idle']['end']['working']/mib for x in g)),
        ('Private, MiB',lambda g:med(x['idle']['end']['privateBytes']/mib for x in g)),
        ('Process handles',lambda g:med(x['idle']['end']['handles'] for x in g)),
        ('Threads',lambda g:med(x['idle']['end']['threads'] for x in g))]:
        comparison(label,*both(runs,get))
    put()
    put('## Real HTTPS transfers and history')
    put()
    put('Pooled timed observations from three runs. The tail uses nearest-rank p95. Each POST includes client hashing, loopback HTTPS, staging, verification, decoder work, durable writes and the response. The history scan reads receipt metadata only.')
    table(['Measurement','n each','B median','C median','Change','B p95','C p95'])
    labels={'png':'1280 × 960 RGBA PNG','jpg':'1920 × 1080 JPEG','camera':'4032 × 3024 JPEG, EXIF 6'}
    for k,name in labels.items():dist(name,lambda x:x[k]['postMs'])
    dist('1080p JPEG steady series',lambda x:x['series']['postMs'])
    dist('Read 214 receipts',lambda x:x['recent']['ms'])
    put()
    put('### Receiver managed allocation in bytes per completed request')
    table(['Input and encoded bytes','B','C','Change'])
    for k,name in labels.items():
        size=first['inputs'][k]['bytes']
        comparison(f'{name} ({size:,})',*both(runs,lambda g:sum(v[k]['delta']['allocated'] for v in g)/sum(len(v[k]['postMs']) for v in g)),fmt=lambda x:f'{x:,.0f}')
    put()
    put('## Image operations')
    put()
    put('Receive preparation includes the preflight, oriented decode and thumbnail on the corresponding production path. The other rows measure the full-resolution copy path and an isolated thumbnail from that bitmap. Do not add them to the receive time. Buffer preparation creates both output formats without clipboard publication.')
    table(['Operation','n each','B median','C median','Change','B p95','C p95'])
    for k,name in labels.items():
        for m,op in [('prepare','receive preparation'),('decode','copy decode'),('thumbnail','thumbnail alone'),('buffers','PNG + DIB buffers')]:
            dist(name+' · '+op,lambda x:[sample[m] for sample in x[k]['microMs']])
    put()
    put('## Repeated work')
    put()
    put('Independent 160-request 1080p bursts with one warmed worker per run. Each cell is the median of three runs. No forced collections between start and rest. After GC is a diagnostic sample after two forced collections.')
    table(['Measurement','B','C'])
    for k,label,d in [('privateBytes','Private MiB',mib),('working','Working set MiB',mib),('managed','Managed heap MiB',mib),
                     ('handles','Process handles',1),('gdi','GDI handles',1)]:
        for step,get in [('start',lambda x:x['series']['snapshots'][0]),('rest',lambda x:x['afterRest']),('after GC',lambda x:x['afterGC'])]:
            comparison(label+' · '+step,*both(runs,lambda g:med(get(x)[k]/d for x in g)),rel=False)
    for key,title,div in [('allocated','Managed allocation MiB',mib),('gen2','Gen 2 collections',1),('cpuMs','Receiver CPU ms',1)]:
        comparison(title,*both(runs,lambda g:med((x['afterRest'][key]-x['series']['snapshots'][0][key])/div for x in g)),rel=False)
    comparison('Peak working set MiB',*both(runs,lambda g:med(x['afterRest']['peak']/mib for x in g)),rel=False)
    put()
    put('### 1,000 mixed transfers per build')
    put()
    put('One independent run per build. Twelve warm-ups precede 334 PNGs and 666 JPEGs. Each build recorded 1,012 receipts, 1,012 unique arrival claims and zero remaining staging directories. Each row below is a sample of the same process, in order.')
    chart(soak)
    put()
    put('![Private memory rises initially and settles around 28 MiB for RC1, with no sustained climb in the second half.](memory.svg)')
    table(['At','B private MiB','C private MiB','B working MiB','C working MiB','B handles','C handles','B GDI','C GDI'])
    for label,get in [('Warm',lambda x:x['start'])]+[(str((i+1)*100),lambda x,j=i:x['snapshots'][j]) for i in range(10)]+[('4 s rest',lambda x:x['rest']),('After GC',lambda x:x['collected'])]:
        values=[get(x) for x in soak]
        put('| '+label+' | '+' | '.join([f"{x[k]/mib:.2f}" for k in ['privateBytes','working'] for x in values]+[str(x[k]) for k in ['handles','gdi'] for x in values])+' |')
    table(['Measurement','B','C','Change'])
    for k,label,d in [('allocated','Managed allocation MiB',mib),('gen2','Gen 2 collections',1),('cpuMs','Process CPU ms',1)]:
        comparison(label,*[(x['rest'][k]-x['start'][k])/d for x in soak])
    for k,label in [('managed','Retained managed heap MiB'),('privateBytes','Private bytes after GC, MiB'),('peak','Peak working set MiB')]:
        comparison(label,*[x['collected'][k]/mib for x in soak])
    comparison('First history scan with 1,012 items, ms',*[x['recentMs'] for x in soak])
    put()
    put('### Rapidly dismissed preparation')
    put()
    put('Twelve warm-and-release cycles on one 1600 × 1200 JPEG, separated by about 25 ms with four seconds to settle. One process per version. This is a stress scenario. No banner is opened and no clipboard data is published.')
    table(['Measurement','B','C','Change'])
    comparison('Process CPU ms',*[x['cpuMs'] for x in warm])
    comparison('Process peak working set MiB',*[x['peakWorkingSet']/mib for x in warm])
    put()
    put('## Raw trials')
    put()
    for side in phases:
        keys=[f'bench-{side}-{i}' for i in range(4,7)]+[f'soak-{side}',f'warm-{side}']
        put(' · '.join(f'[{key}]({key}.json)' for key in keys))
        put()
    (ART/'measurements.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
if __name__=='__main__':run()
