from pathlib import Path
import json
BOARDS={
 'Market breadth':[('Equities','universe'),('Above 50-day mean','above_mean'),('Observed headlines','headlines')],
 'Opportunity review':[('Screen matches','candidates'),('Contract groups','contracts'),('Matched documents','matched')],
 'Options research':[('Observed chains','chains'),('Median ATM IV','median_iv_pct','percent'),('Median spread','median_spread_pct','percent')],
 'Paper portfolio':[('Journal enabled','paper_enabled'),('Open paper names','paper_positions'),('Paper NAV in INR','paper_nav','currencyINR'),('Research pause','paused')],
 'Strategy replay':[('Historical NAV','replay_nav','currencyINR'),('Double cost NAV','stress_nav','currencyINR'),('Worst drawdown','drawdown_pct','percent'),('Mean exposure','mean_exposure_pct','percent'),('Closed trades','closed')],
 'System health':[('Worker heartbeat age','time() - saarthi_heartbeat_seconds','s'),('Latest publication age','time() - saarthi_last_success_seconds','s'),('Last attempt failed','failed'),('Report due','due'),('Storage available','disk_free_bytes','bytes'),('Host memory available','memory_available_bytes','bytes'),('Host load · 1 min','load1'),('Manual pause','manual_pause')],
 'Position reviews':[('Exit reviews','exit_reviews'),('Other reviews','position_reviews'),('Unpriced holdings','missing_prices'),('Universe warnings','flagged_names')],
}
def generate():
    dest=Path(__file__).parent/'monitoring/dashboards'
    for j,(title,series) in enumerate(BOARDS.items(),1):
        panels=[]
        for i,item in enumerate([('Synthetic mode · 1 = demo','demo')]+series):
            label,expr,*unit=item
            if ' ' not in expr:expr='saarthi_'+expr
            panels.append(dict(id=i+1,title=label,type='stat' if i==0 else 'timeseries',
                datasource={'type':'prometheus','uid':'saarthi-prom'},targets=[dict(expr=expr,refId='A',legendFormat=label)],
                gridPos=dict(x=12*(i%2),y=7*(i//2),w=12,h=7),
                fieldConfig=dict(defaults=dict(unit=unit[0] if unit else 'short',noValue='No observations'),overrides=[])))
        data=dict(uid=f'saarthi-{j}',title=title,tags=['saarthi','research'],schemaVersion=39,version=1,refresh='30s',
                  timezone='Asia/Kolkata',time={'from':'now-7d','to':'now'},panels=panels)
        (dest/f'{j}.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':generate()
