"""Check authored foreground/surface pairs and the action boundary."""
from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[1]
src=root/'src/Pastebound'
xaml=(src/'OpalWindow.xaml').read_text(encoding='utf-8')
css=(src/'Sender/style.css').read_text(encoding='utf-8')
def lum(value):
    rgb=(int(value[i:i+2],16)/255 for i in (1,3,5))
    linear=(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb)
    return sum(c*k for c,k in zip(linear,(.2126,.7152,.0722)))
def ratio(a,b):
    l,h=sorted([lum(a),lum(b)])
    return (h+.05)/(l+.05)
results={}
def check(name,fg,bg,required=4.5):
    assert all(value.lower() in (css+xaml).lower() for value in (fg,bg))
    actual=ratio(fg,bg)
    results[name]={'foreground':fg,'background':bg,'ratio':round(actual,2),'minimum':required}
    assert actual>=required,(name,actual)
border=re.search(r'x:Name="SaveButton".+?BorderBrush="(#[0-9A-F]{6})"',xaml).group(1)
check('Heading','#321621','#F5E2E4')
check('Details','#724A54','#F5E2E4')
check('Identity and focus','#681F2C','#F5E2E4')
check('Copy','#FFFDFB','#681F2C')
check('Copy on hover','#FFFDFB','#802C3D')
check('Save outline',border,'#F5E2E4',3)
check('Shutter label','#FFFDFB','#421420')
check('Viewfinder status','#EDC8BF','#421420')
check('Shutter rim','#FF9B92','#421420',3)
check('Connection','#EDC8BF','#120E11')
print({name:d['ratio'] for name,d in results.items()})
(root/'docs/m1.5/evidence/contrast.json').write_text(json.dumps(results,indent=2)+'\n')
