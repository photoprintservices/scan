"""Manual check: which free data feeds can GitHub's servers actually reach? Never fails the job; read the OK/FAIL lines in the log."""
import datetime as dt, requests
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36', 'Accept-Language': 'en-US,en;q=0.9'}
res = []
def check(name, fn):
    try: ok, note = fn()
    except Exception as e: ok, note = False, f'{type(e).__name__}: {str(e)[:110]}'
    res.append(ok); print(('OK   ' if ok else 'FAIL ') + name + ' | ' + str(note))

def yahoo(sym):
    import yfinance as yf
    d = yf.download(sym, period='1mo', interval='1d', progress=False, threads=False)
    return len(d) > 5, f'{len(d)} daily rows'
def bhav():
    for k in range(9):
        d = dt.date.today() - dt.timedelta(days=k)
        if d.weekday() >= 5: continue
        r = requests.get(f'https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip', headers=UA, timeout=25)
        if r.status_code == 200: return True, f'{d} ({len(r.content)//1024} KB)'
    return False, 'no file returned for last 9 weekdays (last status ' + str(r.status_code) + ')'
def nse_api(path, **p):
    s = requests.Session(); s.headers.update({**UA, 'Accept': 'application/json', 'Referer': 'https://www.nseindia.com/'})
    s.get('https://www.nseindia.com', timeout=15)
    r = s.get('https://www.nseindia.com/api/' + path, params=p, timeout=20)
    return r.status_code == 200, f'HTTP {r.status_code}, {len(r.content)} bytes'
def simple(url, **kw):
    r = requests.get(url, headers=UA, timeout=20, **kw); return r.status_code == 200, f'HTTP {r.status_code}, {len(r.content)} bytes'

check('Yahoo index ^NSEI', lambda: yahoo('^NSEI'))
check('Yahoo stock RELIANCE.NS', lambda: yahoo('RELIANCE.NS'))
check('NSE archives F&O bhavcopy (OI)', bhav)
check('NSE API event-calendar (results dates)', lambda: nse_api('event-calendar', index='equities', symbol='RELIANCE'))
check('NSE API FII/DII', lambda: nse_api('fiidiiTradeReact'))
check('Google News RSS', lambda: simple('https://news.google.com/rss/search', params={'q': 'Nifty', 'hl': 'en-IN', 'gl': 'IN', 'ceid': 'IN:en'}))
check('ForexFactory calendar JSON', lambda: simple('https://nfs.faireconomy.media/ff_calendar_thisweek.json'))
check('Screener.in company page', lambda: simple('https://www.screener.in/company/RELIANCE/'))
print(f'\nSUMMARY: {sum(res)}/{len(res)} reachable')
