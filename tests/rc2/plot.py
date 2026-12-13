"""Minute samples on a common scale. Never interpolate beyond the end of either run."""
from pathlib import Path
import json,math,sys
from xml.etree import ElementTree
here=Path(__file__).resolve().parents[2]/'docs/rc2'
data=[json.loads((here/'evidence'/name/'observations.json').read_bytes()) for name in ['rc1','rc2']]
if any(run['status'] not in ('Passed','Completed') for run in data):raise ValueError('Incomplete observations')
out=['<svg xmlns="http://www.w3.org/2000/svg" width="1110" height="856" viewBox="0 0 1110 856" role="img" aria-labelledby="name desc">',
     '<title id="name">Receiver resource measurements over awake time</title>',
     '<desc id="desc">Each column is a different frozen receiver. Rows show working set, private memory, managed heap and number of handles sampled once per minute. Tinted spans are scheduled transfers. Scales match across columns. The shorter RC2 column ends at 222 minutes.</desc>',
     '<rect width="1110" height="856" fill="#fffafa"/>',
     '<g font-family="Segoe UI,Arial,sans-serif" fill="#321b22">']
def text(x,y,s,sz=14,weight=400,align='start',ink='#321b22'):
    out.append(f'<text x="{x}" y="{y}" font-size="{sz}" text-anchor="{align}" fill="{ink}" font-weight="{weight}">{s}</text>')
text(30,39,'Receiver resources by awake minute',25,600)
text(30,67,'Shaded periods indicate paced uploads and resume tests. Lines join observed samples only.',15)
text(264,105,'RC1   ·   240 min',19,600)
text(722,105,'RC2   ·   222 min',19,600)
for i,(label,key,unit,scale,step) in enumerate([('Working set','working','MiB',2**20,10),('Private memory','privateBytes','MiB',2**20,5),
                                            ('Managed heap','managed','MiB',2**20,1),('Handles','handles','count',1,100)]):
    top=128+164*i
    values=[r[key]/scale for d in data for r in d['samples']]
    low=max(0,math.floor(min(values)/step)*step)
    high=math.ceil(max(values)/step)*step
    if high<=low:high+=step
    text(30,top+44,label,16,600);text(30,top+68,unit,14,400,'start','#684d56')
    for j,d in enumerate(data):
        origin=231+446*j
        dur=d['requestedMinutes']
        w=386;h=116
        x=lambda t:origin+w*t/240
        y=lambda v:top+h*(high-v)/(high-low)
        for minute in (15,65,115,165):
            for start,n in ((minute,15),(minute+45,5)):
                out.append(f'<rect x="{x(start):.3f}" y="{top}" width="{w*n/240:.3f}" height="{h}" fill="#f5e3e2"/>')
        for value in (low,(low+high)/2,high):
            out.append(f'<line x1="{origin}" x2="{x(240):.2f}" y1="{y(value):.2f}" y2="{y(value):.2f}" stroke="#d8c6ca"/>')
            text(origin-9,y(value)+5,f'{value:g}',13,400,'end')
        for t in (0,60,120,180,dur):
            text(x(t),top+h+21,str(t),13,400,'middle')
        pts=' '.join(f"{x(min(dur,r['awake']/60)):.2f},{y(r[key]/scale):.2f}" for r in d['samples'])
        out.append(f'<polyline points="{pts}" stroke="#701c30" stroke-linejoin="round" stroke-width="1.85" fill="none"/>')
        out.append(f'<circle cx="{x(dur):.2f}" cy="{y(d["samples"][-1][key]/scale):.2f}" r="3" fill="#701c30"/>')
text(30,801,'Lines use separate vertical scales per measure. Values can change between samples.',14)
text(30,826,'The working-set line excludes transient peaks that occurred between readings. See the raw peak counter in the summary.',14)
out.append('</g></svg>')
xml='\n'.join(out)
ElementTree.fromstring(xml)
(here/'evidence/resources.svg').write_text(xml,encoding='utf8')
