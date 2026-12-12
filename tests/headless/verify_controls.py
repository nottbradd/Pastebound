"""Require complete baseline reports and exactly the documented negative controls."""
from lab import ART,check
import json
controls={
    'regression':(13,{'storage','bad_history','lost_original','observer','address'}),
    'sender':(9,{'no stale retry after acknowledged ID changes','already removed draft not resent','authenticated name refreshed'}),
    'additional':(3,{'png_metadata'})
}
for name,(count,failures) in controls.items():
    doc=json.loads((ART/(name+'-before.json')).read_text())
    results={k:v if type(v)==str else v['result'] for k,v in doc.items() if k not in ('engine','physicalPhone')}
    check(len(results)==count and {k for k,v in results.items() if v!='Passed'}==failures,'Unexpected control '+name)
    print(name,'documented baseline failures reproduced',len(failures))
