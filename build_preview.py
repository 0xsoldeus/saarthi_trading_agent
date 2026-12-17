import json
from launch import make,DEFAULT,ROOT
a,_=make(DEFAULT,{})
s=(ROOT/'desk.html').read_text('utf8')
(ROOT/'Saarthi-Preview.html').write_text(s.replace('const SNAP=null;', 'const SNAP='+json.dumps(dict(a=a,halt=False,saved=False,journal=None),ensure_ascii=True).replace('<','\\u003c')+';'),encoding='utf8')
