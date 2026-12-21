"""Optional release check. Requires Playwright and an installed Chromium."""
from pathlib import Path
import sys,subprocess,shutil,tempfile
from playwright.sync_api import sync_playwright
from datetime import date, timedelta
from evidence import sessions
import json, replay, time
import desk
from test_quotes import quotes
def main():
 with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
    t=Path(temp)
    for pattern in ['*.py','desk.html','Saarthi-Preview.html']:
        for f in Path('.').glob(pattern):shutil.copy(f,t)
    proc=subprocess.Popen([sys.executable,'launch.py','--test'],cwd=t,stdout=subprocess.PIPE,text=True)
    try:
        url=proc.stdout.readline().strip()
        b=p.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        page=b.new_page(viewport={'width':1440,'height':950})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(8500)
        def tab(i):
            page.locator(f'nav button[onclick="page({i})"]').click()
        def check_state(expression):
            # Playwright's wait_for_function evaluates strings inside the page.
            # Poll over the automation connection to keep the desk CSP intact.
            until=time.monotonic()+10
            while not page.evaluate(expression):
                assert time.monotonic()<until, (expression,page.inner_text('#err'),errors)
                page.wait_for_timeout(50)
        def wait():
            page.locator('h1').wait_for()
            page.locator('#busy').wait_for(state='hidden')
        page.set_content((t/'Saarthi-Preview.html').read_text('utf8'));wait()
        page.screenshot(path='/tmp/summary.png')
        tab(11)
        page.set_viewport_size({'width':390,'height':870})
        for i in (11, 12, 7, 4):
            tab(i)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),('overflow',i)
        page.set_viewport_size({'width':1440,'height':950})
        for i in range(13):tab(i)
        page.goto(url);wait()
        for i in range(13):tab(i)
        tab(11)
        page.select_option('header select','ARUNA')
        assert 'What does this price imply?' in page.inner_text('.memo')
        page.screenshot(path='/tmp/memo.png')
        page.select_option('header select','HELIO')
        assert 'terminated' in page.inner_text('.memo')
        tab(12)
        assert page.locator('.tape button').count()==10
        page.locator('.tape button').nth(3).click()
        assert '6,074.58' in page.inner_text('#replayDetail')
        page.screenshot(path='/tmp/replay.png')
        spec=replay.scenario()
        spec['sessions'][3]['open']=439
        (t/'scenario.json').write_text(json.dumps(spec))
        page.set_input_files('#scenario',t/'scenario.json')
        page.get_by_text('Run scenario',exact=True).click()
        check_state('tape?.warning.first_price===439')
        assert page.evaluate('J===null && A.decision_replay.warning.first_price===440')
        tab(1);page.get_by_text('What are the risks?').click();assert 'Bear case' in page.locator('#answer').inner_text()
        tab(4);page.select_option('#strategy','put');page.fill('#fees','10')
        assert '₹' in page.inner_text('#pay')
        tab(8);page.fill('#capital','200000');page.select_option('#window','40');page.get_by_text('Run backtest').click();wait()
        assert page.evaluate('A.config.capital')==200000
        tab(9);page.get_by_text('Pause new candidates').click()
        check_state('H===true && A.blocked')
        page.on('dialog',lambda d:d.accept())
        page.get_by_text('Resume research').click();check_state('H===false && !A.blocked')
        tab(10);page.select_option('#mode','upload')
        days=sessions(date(2025,1,1),date(2025,6,2))
        for name in ['bars','reference']:
            (t/(name+'.csv')).write_text('date,symbol,open,close,volume\n'+''.join(f'{d},TEST,100,101,1200000\n' for d in days))
        (t/'events.csv').write_text('date,symbol,kind,title,source\n2025-06-02,TEST,NOTICE,<img src=x onerror=alert(1)>,sample')
        wide=quotes(day=days[-1],expiry=days[-1]+timedelta(days=30))
        for r in wide:
            mid=(r['bid']+r['ask'])/2
            r.update(bid=mid-5,ask=mid+5)
        (t/'options.csv').write_text(desk.encode(wide))
        (t/'risk_events.csv').write_text('available,symbol,kind,source\n2025-05-12,TEST,THESIS_BROKEN,Earlier notice\n')
        (t/'disclosures.csv').write_text('available,symbol,kind,fact,source,assumption\n2025-05-30,TEST,THESIS_RESTORED,Contract renewed,https://example.org/renewal,Customer retained\n')
        page.fill('#end',str(days[-1]));page.set_input_files('#files',list(t.glob('*.csv')))
        page.get_by_text('Start analysis').click();check_state('A.demo===false');wait()
        assert page.evaluate('A.demo===false && A.quality.length===0'),page.inner_text('#err')
        tab(5);assert not page.locator('article img').count()
        tab(11)
        assert 'Restored' in page.inner_text('article')
        assert page.locator('article a[href="https://example.org/renewal"]').count()>=1
        tab(4)
        def probabilities():
            return page.locator('#probabilities td:last-child').all_text_contents()
        assert probabilities()==['42.68%','35.63%','35.63%']
        page.fill('#fees','25')
        assert probabilities()==['42.68%','35.63%','34.96%']
        assert page.locator('#probabilities td:nth-child(2)').all_text_contents()==['₹1,561.06','₹1,811.06','₹1,836.06']
        page.screenshot(path='/tmp/saarthi-quote-bases.png')
        for leg,prob in [('call','30.69%'),('put','32.92%')]:
            page.select_option('#strategy',leg)
            assert probabilities()[-1]==prob
        page.fill('#fees','-1')
        assert not page.locator('#probabilities').count()
        tab(7);page.get_by_text('Record 2025').click();check_state('J!==null')
        page.reload();wait();assert page.evaluate('J.history.length')==1
        page.set_viewport_size({'width':390,'height':870})
        for i in range(13):
            tab(i)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),('overflow',i)
        assert not errors,errors
        print('Desktop, narrow layout, demo, local import, pause/resume, payoff, Q&A, journal, persistence and preview passed')
        b.close()
    finally:proc.terminate();proc.wait()
if __name__=='__main__':main()
