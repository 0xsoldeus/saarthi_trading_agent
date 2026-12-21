import csv, json, os, time, io, hashlib, http.client
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from engine import check,symbol
from urllib.parse import urlsplit
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
IST=timezone(timedelta(hours=5,minutes=30))

def read(path,manifest):
    raw=path.read_bytes()
    manifest[path.name]=hashlib.sha256(raw).hexdigest()
    return raw.decode('utf-8-sig')

def rows(path,manifest):
    return list(csv.DictReader(io.StringIO(read(path,manifest)))) if path.exists() else []

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(data,encoding='utf8')
    tmp.replace(path)

def request(conn,path,body=None):
    try:
        conn.request('POST' if body else 'GET',path,body,{'Content-Type':'application/json'} if body else {})
        res=conn.getresponse()
        check(res.status==200,f'HTTP {res.status} refused, no redirects')
        data=res.read(8000001)
        check(len(data)<=8000000,'Oversize response')
        return data
    finally: conn.close()

def history(tickers,end):
    data=[]
    for s in sorted(set(tickers)):
        args=dict(apikey=os.environ['OPENALGO_APIKEY'],symbol=symbol(s),exchange='NSE',interval='D',
            start_date=str(end-timedelta(days=540)),end_date=str(end))
        reply=json.loads(request(http.client.HTTPConnection('127.0.0.1',5000,timeout=25),
                                 '/api/v1/history',json.dumps(args)))
        check(reply['status']=='success' and reply['data'],'No broker history')
        for bar in reply['data']:
            d=datetime.fromtimestamp(int(bar['timestamp']),IST).date()
            data.append(dict(date=str(d),symbol=s,open=bar['open'],close=bar['close'],volume=bar['volume']))
        time.sleep(1)
    return data

def feed(config,end,manifest,*,cutoff=None):
    if cutoff is not None:
        check(isinstance(cutoff,datetime) and cutoff.utcoffset() is not None,'RSS cutoff requires a timezone')
    url=config['url']
    u=urlsplit(url)
    check(u.scheme=='https' and u.hostname and not u.username and u.port in (None,443),'HTTPS feed required')
    raw=request(http.client.HTTPSConnection(u.hostname,timeout=15),(u.path or '/')+('?'+u.query if u.query else ''))
    manifest[url]=hashlib.sha256(raw).hexdigest()
    xml=raw.decode('utf-8-sig')
    check('<!DOCTYPE' not in xml.upper() and '<!ENTITY' not in xml.upper(),'Unsupported XML')
    root=ET.fromstring(xml)
    check(root.tag=='rss','Expected RSS 2.0')
    out=[]
    for item in root.findall('./channel/item'):
        title=item.findtext('title','').strip()
        stamp=parsedate_to_datetime(item.findtext('pubDate',''))
        check(stamp.tzinfo is not None,'Missing RSS time zone')
        if cutoff is not None and stamp>cutoff:continue
        d=stamp.astimezone(IST).date()
        if d<=end and config['keyword'].casefold() in title.casefold():
            out.append(dict(date=str(d),symbol=symbol(config['symbol']),kind='UNVERIFIED',title=title[:300],source=item.findtext('link') or url))
    return out

def demo():
    import math
    from engine import bs
    days=[]
    d=date(2024,1,1)
    while len(days)<320:
        if d.weekday()<5: days.append(d)
        d+=timedelta(days=1)
    bars=[]; opts=[]
    for i,d in enumerate(days):
        for j,s in enumerate(['DEMO-A','DEMO-B','DEMO-C']):
            c=250+0.08*i+12*math.sin(i/10+j*2)+3*math.cos(i/4)
            bars.append(dict(date=str(d),symbol=s,open=round(c+math.sin(i),2),close=round(c,2),volume=10000 if j==2 else 800000))
        for dt in (30,29):
            for k in (960,1000,1040):
                for side in ('CE','PE'):
                    p=bs(1000,k,dt/365,.06,.2+.016*math.sin(i/10)+(1000-k)*.0003,side)[0]
                    opts.append(dict(date=str(d),expiry=str(d+timedelta(days=dt)),symbol='DEMO-IDX',spot=1000,
                        strike=k,side=side,lot=25,bid=round(p-.1,3),ask=round(p+.1,3),rate=.06))
    events=[dict(date=str(days[-1]),symbol='DEMO-A',kind='NOTICE',title='Example rail procurement tender opens',source='Synthetic')]
    return days[-1],bars,opts,events
