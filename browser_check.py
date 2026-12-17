"""Optional release check. Requires Playwright and an installed Chromium."""
from pathlib import Path
import sys,subprocess,shutil,tempfile
from playwright.sync_api import sync_playwright
from datetime import date
from evidence import sessions
import json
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
            page.locator('nav button').nth(i).click()
        def wait():
            page.locator('h1').wait_for()
            page.locator('#busy').wait_for(state='hidden')
        page.goto((t/'Saarthi-Preview.html').as_uri());wait()
        page.screenshot(path='/tmp/summary.png')
        for i in range(11):tab(i)
        page.goto(url);wait()
        for i in range(11):tab(i)
        tab(1);page.get_by_text('What are the risks?').click();assert 'Bear case' in page.locator('#answer').inner_text()
        tab(4);page.select_option('#strategy','put');page.fill('#fees','10')
        assert '₹' in page.inner_text('#pay')
        tab(8);page.fill('#capital','200000');page.select_option('#window','40');page.get_by_text('Run backtest').click();wait()
        assert page.evaluate('A.config.capital')==200000
        tab(9);page.get_by_text('Pause new candidates').click()
        page.wait_for_function('H===true && A.blocked')
        page.on('dialog',lambda d:d.accept())
        page.get_by_text('Resume research').click();page.wait_for_function('H===false && !A.blocked')
        tab(10);page.select_option('#mode','upload')
        days=sessions(date(2025,1,1),date(2025,6,2))
        for name in ['bars','reference']:
            (t/(name+'.csv')).write_text('date,symbol,open,close,volume\n'+''.join(f'{d},TEST,100,101,1200000\n' for d in days))
        (t/'events.csv').write_text('date,symbol,kind,title,source\n2025-06-02,TEST,NOTICE,<img src=x onerror=alert(1)>,sample')
        page.fill('#end',str(days[-1]));page.set_input_files('#files',list(t.glob('*.csv')))
        page.get_by_text('Start analysis').click();wait()
        assert page.evaluate('A.demo===false && A.quality.length===0'),page.inner_text('#err')
        tab(5);assert not page.locator('article img').count()
        tab(7);page.get_by_text('Record 2025').click();page.wait_for_function('J!==null')
        page.reload();wait();assert page.evaluate('J.history.length')==1
        page.set_viewport_size({'width':390,'height':870})
        for i in range(11):
            tab(i)
            if page.evaluate('document.documentElement.scrollWidth>innerWidth+2'):print('overflow',i)
        assert not errors,errors
        print('Desktop, narrow layout, demo, local import, pause/resume, payoff, Q&A, journal, persistence and preview passed')
        b.close()
    finally:proc.terminate();proc.wait()
if __name__=='__main__':main()
