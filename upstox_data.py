"""Optional broker data client. Only two GET routes. Credentials stay in memory."""
import argparse,csv,http.client,io,json,os,time
from urllib.parse import quote,urlencode
from datetime import datetime,date,timedelta
from pathlib import Path
from inputs import IST,save
from engine import symbol,check,chain,num,market

def get(path):
    c=http.client.HTTPSConnection('api.upstox.com',timeout=25)
    try:
        c.request('GET',path,headers={'Authorization':'Bearer '+os.environ['UPSTOX_TOKEN'],'Accept':'application/json'})
        res=c.getresponse()
        check(res.status==200,f'Upstox HTTP {res.status}')
        raw=res.read(8000001)
        check(len(raw)<=8000000,'Response too large')
        obj=json.loads(raw)
        check(obj['status']=='success','Provider error')
        return obj['data']
    finally:c.close()

def history(mapping,end):
    values=[]
    for s,key in mapping.items():
        check(key.startswith('NSE_EQ|'),'NSE equity keys required')
        path='/v3/historical-candle/'+quote(key,safe='')+f'/days/1/{end}/{end-timedelta(days=540)}'
        candles=get(path)['candles']
        check(candles,'Empty candles')
        for x in candles:
            stamp=datetime.fromisoformat(x[0])
            check(stamp.tzinfo is not None,'Missing broker timezone')
            values.append(dict(date=str(stamp.astimezone(IST).date()),symbol=symbol(s),open=x[1],close=x[4],volume=x[5]))
        time.sleep(1)
    days,_=market(values,end)
    check(days[-1]==end,'Incomplete history')
    return values

def capture(expiry,lot,rate,day):
    check(expiry>day,'Use an unexpired series')
    data=get('/v2/option/chain?'+urlencode(dict(instrument_key='NSE_INDEX|Nifty 50',expiry_date=str(expiry))))
    values=[]
    rejected=0
    for x in data:
        check(x['expiry']==str(expiry),'Unexpected expiry')
        spot=num(x['underlying_spot_price'])
        if abs(num(x['strike_price'])/spot-1)>.05:continue
        pair=[]
        for side,key in [('CE','call_options'),('PE','put_options')]:
            q=(x.get(key) or {}).get('market_data') or {}
            if not q.get('bid_price') or not q.get('ask_price'):break
            pair.append(dict(date=str(day),expiry=str(expiry),symbol='NIFTY',spot=spot,strike=x['strike_price'],
                side=side,lot=lot,bid=q['bid_price'],ask=q['ask_price'],rate=rate))
        if len(pair)!=2:
            rejected+=1
            continue
        try:chain(pair,day,check_atm=False)
        except ValueError:
            rejected+=1
            continue
        values.extend(pair)
    check(values,'No usable pairs')
    chain(values,day)
    print('Rejected pairs inside 5% window',rejected)
    return values

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='mode',required=True)
    a=sub.add_parser('bars')
    a.add_argument('mapping',type=Path)
    a.add_argument('session',type=date.fromisoformat)
    b=sub.add_parser('snapshot')
    b.add_argument('expiry',type=date.fromisoformat)
    b.add_argument('lot',type=int)
    b.add_argument('rate',type=float)
    args=p.parse_args()
    now=datetime.now(IST)
    if args.mode=='bars':
        check(args.session<now.date() or (args.session==now.date() and now.hour>=17),'Need completed session')
        rows=history(json.loads(args.mapping.read_text()),args.session)
        target=Path('broker')/str(args.session)/'bars.csv'
    else:
        check(now.weekday()<5 and 915<=now.hour*100+now.minute<=1529,'Outside regular window')
        rows=capture(args.expiry,args.lot,args.rate,now.date())
        target=Path('snapshots')/(now.strftime('%Y%m%d-%H%M%S')+'-'+str(args.expiry)+'.csv')
    target.parent.mkdir(exist_ok=True,parents=True)
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    save(target,stream.getvalue())
    print(target)

if __name__=='__main__':main()
