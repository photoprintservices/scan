#!/usr/bin/env python3
# India EOD Swing Intelligence Engine — TejHQ free EOD, Dhan-free
# Daily OHLCV, 2–10 session swing horizon, full price-action analysis, research-only.
import os, re, io, json, time, zipfile, datetime as dt, warnings, xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import requests
warnings.filterwarnings('ignore')

IST = ZoneInfo('Asia/Kolkata')
UA = {'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
CFG = {
    'engine':'India EOD Swing Intelligence', 'version':'2.0.0', 'timeframe':'1D EOD',
    'holding_sessions':10, 'holding_min_sessions':2, 'capital':100000,
    'risk_fraction':0.005, 'max_position_fraction':0.25, 'min_rr':1.8,
    'volume_multiple':1.5, 'breakout_lookback':20, 'ema_fast':20, 'ema_slow':50,
    'atr_period':14, 'rsi_period':14, 'backtest_horizon':10, 'min_backtest_trades':10,
    'cost_pct_round_trip':0.20, 'monte_carlo_paths':1000, 'chart_rows':50,
    'chart_bars':520, 'universe':'152-stock curated NSE cash universe; static snapshot'
}
CURATED = '''TCS INFY WIPRO HCLTECH TECHM HDFCBANK ICICIBANK SBIN KOTAKBANK AXISBANK INDUSINDBK BAJFINANCE BAJAJFINSV SHRIRAMFIN SBILIFE HDFCLIFE MARUTI M&M EICHERMOT HEROMOTOCO ITC HINDUNILVR NESTLEIND BRITANNIA TATACONSUM JSWSTEEL TATASTEEL HINDALCO SUNPHARMA CIPLA DRREDDY APOLLOHOSP RELIANCE ONGC BPCL NTPC POWERGRID COALINDIA LT ADANIPORTS ULTRACEMCO GRASIM BEL ADANIENT BHARTIARTL TITAN ASIANPAINT TRENT FEDERALBNK IDFCFIRSTB AUBANK BANDHANBNK RBLBANK YESBANK CHOLAFIN MUTHOOTFIN MANAPPURAM PFC RECLTD LICHSGFIN SBICARD ICICIGI ICICIPRULI HDFCAMC LICI BSE CDSL JIOFIN POLICYBZR IRFC LTIM PERSISTENT COFORGE MPHASIS OFSS KPITTECH TATAELXSI BAJAJ-AUTO TVSMOTOR ASHOKLEY BHARATFORG BOSCHLTD MOTHERSON BALKRISIND TIINDIA UNOMINDA DABUR GODREJCP MARICO COLPAL UNITDSPR VBL VEDL NMDC SAIL JINDALSTEL NATIONALUM HINDCOPPER APLAPOLLO DIVISLAB LUPIN AUROPHARMA TORNTPHARM ZYDUSLIFE ALKEM MANKIND BIOCON MAXHEALTH FORTIS GLENMARK LAURUSLABS IOC GAIL TATAPOWER ADANIGREEN ADANIPOWER PETRONET OIL HINDPETRO NHPC JSWENERGY SIEMENS ABB HAL BHEL CGPOWER POLYCAB HAVELLS KEI CUMMINSIND RVNL CONCOR DIXON ETERNAL DMART INDIGO PIDILITIND NAUKRI SRF UPL BANKBARODA PNB CANBK UNIONBANK BANKINDIA INDIANB DLF GODREJPROP LODHA OBEROIRLTY PRESTIGE PHOENIXLTD'''.split()
WORLD = [('^GSPC','S&P 500'),('^IXIC','Nasdaq'),('^DJI','Dow'),('^N225','Nikkei'),('^HSI','Hang Seng'),('^FTSE','FTSE'),('^GDAXI','DAX')]
INDIA = [('^NSEI','Nifty 50'),('^NSEBANK','Bank Nifty'),('^BSESN','Sensex'),('^INDIAVIX','India VIX')]
MACRO = [('CL=F','Crude'),('GC=F','Gold'),('USDINR=X','USD/INR'),('^TNX','US 10Y')]
SECTOR_INDICES = [('^CNXIT','IT'),('^CNXFIN','Fin Services'),('^CNXAUTO','Auto'),('^CNXFMCG','FMCG'),('^CNXMETAL','Metal'),('^CNXPHARMA','Pharma'),('^CNXENERGY','Energy'),('^CNXINFRA','Infra'),('^CNXPSUBANK','PSU Bank'),('^CNXREALTY','Realty')]
SECTOR_GROUPS = {'IT':'TCS INFY WIPRO HCLTECH TECHM LTIM PERSISTENT COFORGE MPHASIS OFSS KPITTECH TATAELXSI','Bank':'HDFCBANK ICICIBANK SBIN KOTAKBANK AXISBANK INDUSINDBK FEDERALBNK IDFCFIRSTB AUBANK BANDHANBNK RBLBANK YESBANK BANKBARODA PNB CANBK UNIONBANK BANKINDIA INDIANB','Fin Services':'BAJFINANCE BAJAJFINSV SHRIRAMFIN CHOLAFIN MUTHOOTFIN MANAPPURAM PFC RECLTD LICHSGFIN SBICARD ICICIGI ICICIPRULI HDFCAMC LICI BSE CDSL JIOFIN POLICYBZR IRFC SBILIFE HDFCLIFE','Auto':'MARUTI M&M EICHERMOT HEROMOTOCO BAJAJ-AUTO TVSMOTOR ASHOKLEY BHARATFORG BOSCHLTD MOTHERSON BALKRISIND TIINDIA UNOMINDA','FMCG':'ITC HINDUNILVR NESTLEIND BRITANNIA TATACONSUM DABUR GODREJCP MARICO COLPAL UNITDSPR VBL','Metal':'JSWSTEEL TATASTEEL HINDALCO VEDL NMDC SAIL JINDALSTEL NATIONALUM HINDCOPPER APLAPOLLO','Pharma':'SUNPHARMA CIPLA DRREDDY APOLLOHOSP DIVISLAB LUPIN AUROPHARMA TORNTPHARM ZYDUSLIFE ALKEM MANKIND BIOCON MAXHEALTH FORTIS GLENMARK LAURUSLABS','Energy':'RELIANCE ONGC BPCL NTPC POWERGRID COALINDIA IOC GAIL TATAPOWER ADANIGREEN ADANIPOWER PETRONET OIL HINDPETRO NHPC JSWENERGY','Infra':'LT ADANIPORTS ULTRACEMCO GRASIM BEL ADANIENT SIEMENS ABB HAL BHEL CGPOWER POLYCAB HAVELLS KEI CUMMINSIND RVNL CONCOR DIXON','Realty':'DLF GODREJPROP LODHA OBEROIRLTY PRESTIGE PHOENIXLTD'}
SYMBOL_SECTOR={sym:sector for sector,items in SECTOR_GROUPS.items() for sym in items.split()}

SESSION = requests.Session(); SESSION.headers.update(UA)
def now_ist(): return dt.datetime.now(IST)
def safe_float(x):
    try:
        v=float(x)
        return v if np.isfinite(v) else None
    except Exception: return None
def clean_symbol(x):
    s=str(x or '').strip().upper(); s=re.sub(r'-(EQ|BE|BZ)$','',s)
    return s if re.fullmatch(r'[A-Z][A-Z0-9&._-]{0,24}',s) else ''
# TejHQ free/keyless EOD OHLCV source. No NSE website scraping, no Dhan, no Yahoo.
TEJHQ_BASE = os.getenv('TEJHQ_BASE_URL', 'https://api.tejhq.dev').rstrip('/')
_LAST_API_CALL = 0.0
def _rate_limit():
    global _LAST_API_CALL
    wait = 2.05 - (time.monotonic() - _LAST_API_CALL)
    if wait > 0: time.sleep(wait)
    _LAST_API_CALL = time.monotonic()

def _extract_records(payload):
    if isinstance(payload, list): return payload
    if not isinstance(payload, dict): return []
    for key in ('data','results','items','ohlcv','candles','records'):
        val=payload.get(key)
        if isinstance(val,list): return val
        if isinstance(val,dict):
            for k in ('data','results','items','records'):
                if isinstance(val.get(k),list): return val[k]
    return []

def tejhq_history(symbol, years=2):
    """Fetch daily NSE OHLCV. Returns empty DataFrame on unavailable/invalid data."""
    if os.getenv('DEMO'):
        raise RuntimeError('DEMO mode is disabled for production scanner; no synthetic market data allowed')
    end=now_ist().date(); begin=end-dt.timedelta(days=365*years+15)
    url=f'{TEJHQ_BASE}/v1/ohlcv/NSE/{symbol}'
    params={'from':begin.isoformat(),'to':end.isoformat()}
    last_error='unknown error'
    for attempt in range(3):
        try:
            _rate_limit()
            r=SESSION.get(url,params=params,timeout=35)
            if r.status_code==429:
                time.sleep(12*(attempt+1)); last_error='TejHQ rate limit (429)'; continue
            r.raise_for_status(); payload=r.json(); records=_extract_records(payload)
            if not records:
                last_error='TejHQ returned no OHLCV records / response schema changed'; continue
            df=pd.DataFrame(records)
            aliases={
              'date':'Date','datetime':'Date','timestamp':'Date','time':'Date',
              'open':'Open','o':'Open','high':'High','h':'High','low':'Low','l':'Low',
              'close':'Close','c':'Close','volume':'Volume','vol':'Volume','v':'Volume'}
            rename={}
            for col in df.columns:
                key=str(col).strip().lower()
                if key in aliases: rename[col]=aliases[key]
            df=df.rename(columns=rename)
            required=['Date','Open','High','Low','Close','Volume']
            if not all(c in df.columns for c in required):
                last_error='TejHQ OHLCV fields incomplete: '+','.join(map(str,df.columns)); continue
            df=df[required].copy(); df['Date']=pd.to_datetime(df['Date'],errors='coerce',utc=True)
            # Date-only strings in UTC remain the same calendar date; normalize to naive NSE date.
            df['Date']=df['Date'].dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
            for c in required[1:]: df[c]=pd.to_numeric(df[c],errors='coerce')
            df=df.dropna(subset=required).drop_duplicates('Date').sort_values('Date').set_index('Date')
            df=df[(df[['Open','High','Low','Close']]>0).all(axis=1) & (df.Volume>=0)]
            df=df[(df.High>=df[['Open','Close','Low']].max(axis=1)) & (df.Low<=df[['Open','Close','High']].min(axis=1))]
            if len(df)<80: last_error=f'Insufficient valid history: {len(df)} rows'; continue
            return df[['Open','High','Low','Close','Volume']]
        except Exception as e:
            last_error=f'{type(e).__name__}: {str(e)[:160]}'
            if attempt<2: time.sleep(3*(attempt+1))
    raise RuntimeError(last_error)

DATA_SOURCE = os.getenv('DATA_SOURCE', 'yahoo').lower()  # 'yahoo' (default) or 'tejhq'

def yahoo_history(symbol, years=2):
    """Daily NSE OHLCV from Yahoo Finance (yfinance). Drops today's unfinished bar. Raises on failure."""
    import yfinance as yf
    last_error = 'unknown error'
    for attempt in range(3):
        try:
            d = yf.download(f'{symbol}.NS', period=f'{years}y', interval='1d', progress=False, auto_adjust=False, threads=False)
            if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
            d = d[['Open','High','Low','Close','Volume']].apply(pd.to_numeric, errors='coerce').dropna()
            d.index = pd.to_datetime(d.index)
            if getattr(d.index, 'tz', None) is not None: d.index = d.index.tz_convert('Asia/Kolkata').tz_localize(None)
            d.index = d.index.normalize()
            d = d[~d.index.duplicated(keep='last')].sort_index()
            d = d[(d[['Open','High','Low','Close']] > 0).all(axis=1) & (d.Volume >= 0)]
            n = now_ist()
            if len(d) and d.index[-1].date() == n.date() and n.hour*60 + n.minute < 16*60: d = d.iloc[:-1]
            if len(d) < 80: last_error = f'Insufficient valid history: {len(d)} rows'; time.sleep(3*(attempt+1)); continue
            return d[['Open','High','Low','Close','Volume']]
        except Exception as e:
            last_error = f'{type(e).__name__}: {str(e)[:160]}'; time.sleep(3*(attempt+1))
    raise RuntimeError(last_error)

def eod_history(symbol, years=2):
    return tejhq_history(symbol, years=years) if DATA_SOURCE == 'tejhq' else yahoo_history(symbol, years=years)

def yf_history(symbol, period='2y'):
    # Compatibility wrapper used by the inherited analysis module.
    return eod_history(symbol, years=2)  # orig: tejhq_history(symbol, years=2)

def yf_index(symbol,period='1y'):
    # Index OHLCV is intentionally not inferred from constituent stocks.
    return pd.DataFrame()

def nse_session():
    raise RuntimeError('NSE website scraping is disabled in this scanner')

def fetch_fo_bhav():
    return {},None,'OI unavailable: TejHQ free EOD OHLCV tier does not provide F&O OI'

def fii_dii(): return None
def nse_volume_gainers(): return []
def mwpl_pct(names): return {}
def corporate_events(symbols,session_date): return {}
def google_news(query,n=5): return []
def screener_shareholding(sym): return {}

def economic_events():
    if os.getenv('DEMO'): return []
    try:
        r=SESSION.get('https://nfs.faireconomy.media/ff_calendar_thisweek.json',timeout=20); r.raise_for_status(); data=r.json(); out=[]; now=now_ist()
        for e in data if isinstance(data,list) else []:
            if str(e.get('impact','')).lower()!='high' or not e.get('date'): continue
            try:
                t=dt.datetime.fromisoformat(str(e['date']).replace('Z','+00:00'))
                if t.tzinfo is None:t=t.replace(tzinfo=dt.timezone.utc)
                t=t.astimezone(IST)
            except Exception:continue
            dh=(t-now).total_seconds()/3600
            if -72<=dh<=168: out.append({'time':t.strftime('%d %b %H:%M IST'),'country':e.get('country'),'title':e.get('title'),'actual':e.get('actual'),'forecast':e.get('forecast'),'previous':e.get('previous'),'status':'UPCOMING' if dh>0 else 'RELEASED' if e.get('actual') else 'PAST — ACTUAL NOT UPDATED','hours_from_now':round(dh,1)})
        return sorted(out,key=lambda x:x['hours_from_now'])
    except Exception:return []

def google_news(query,n=5): return []
def screener_shareholding(sym): return {}


# ================= QUALITY GATES + FREE CONTEXT FEEDS (added; Colab-style rules for 2-10 session swing) =================
USE_NSE = os.getenv('USE_NSE', '1') == '1'   # set USE_NSE=0 to skip every NSE call
CFG.update(max_risk_pct=6.0, min_base_rate=0.30, min_room_r=1.0, near_res_r=0.3, events_block_days=3)

def base_rate(d, gain, H):
    """Share of this stock's own past days where price touched +gain within the next H sessions."""
    fut = d.High.astype(float).rolling(H).max().shift(-H)
    m = (fut / d.Close.astype(float) - 1).dropna().tail(500)
    return float((m >= gain).mean()) if len(m) >= 100 else None

def swing_gates(x, s, pa, risk):
    """Returns (fail_reasons, info). Ported idea from Colab lt_analyze: resistance room, supply-zone veto, risk cap, base-rate."""
    e = float(s['entry']); atr = float(s['atr']); rk = float(risk); fails = []; src = []; in_supply = None
    def add(v, k):
        try:
            v = float(v)
            if np.isfinite(v) and v > e: src.append((v, k))
        except Exception: pass
    add(pa.get('nearest_resistance'), 'SwingHigh'); add(pa.get('next_resistance'), 'SwingHigh')
    for w in pa.get('wick_liquidity') or []:
        if str(w.get('kind', '')).upper().startswith('RESISTANCE'): add(w.get('level'), 'Wick')
    zones = [(z, s.get('setup') != 'Breakout') for z in (pa.get('supply_zones') or [])]   # daily zone = the pivot a breakout is clearing, so no veto for Breakout
    for tf in ('weekly_supply_demand', 'monthly_supply_demand'):
        zones += [(z, True) for z in ((pa.get(tf) or {}).get('supply') or [])]
    for z, veto in zones:
        try:
            lo, hi = float(z['low']), float(z['high'])
            if lo <= e <= hi:
                if veto: in_supply = (lo, hi)
            elif lo > e: src.append((lo, 'Supply'))
        except Exception: continue
    src.sort(); clusters = []
    for v, k in src:
        if clusters and v - clusters[-1]['hi'] <= 0.5 * atr: clusters[-1]['hi'] = v; clusters[-1]['kinds'].add(k)
        else: clusters.append({'lo': v, 'hi': v, 'kinds': {k}})
    nearest = src[0][0] if src else None
    room_any = (nearest - e) / rk if nearest else None
    strong = [c for c in clusters if len(c['kinds']) >= 2 or 'Supply' in c['kinds']]
    room_strong = (strong[0]['lo'] - e) / rk if strong else None
    if in_supply: fails.append(f'Price supply zone me ({in_supply[0]:.2f}-{in_supply[1]:.2f})')
    if room_any is not None and room_any < CFG['near_res_r']:
        fails.append(f'Entry ke upar resistance ₹{nearest:.2f} sirf {room_any:.2f}R door')
    elif room_strong is not None and room_strong < CFG['min_room_r']:
        fails.append(f"T1 se pehle strong resistance ₹{strong[0]['lo']:.2f} sirf {room_strong:.2f}R door ({'+'.join(sorted(strong[0]['kinds']))})")
    risk_pct = rk / e * 100
    if risk_pct > CFG['max_risk_pct']: fails.append(f"Stop-loss {risk_pct:.1f}% door > {CFG['max_risk_pct']}% cap")
    H = CFG['backtest_horizon']; gain = float(s['target']) / e - 1; p = base_rate(x, gain, H)
    if p is not None and p < CFG['min_base_rate']:
        fails.append(f"T1 (+{gain*100:.1f}%) {H} session me chhune ka base-rate sirf {p*100:.0f}% (chahiye {CFG['min_base_rate']*100:.0f}%)")
    info = {'nearest_resistance': round(nearest, 2) if nearest else None, 'room_any_r': round(room_any, 2) if room_any is not None else None,
            'nearest_strong_resistance': round(strong[0]['lo'], 2) if strong else None, 'room_strong_r': round(room_strong, 2) if room_strong is not None else None,
            'in_supply_zone': bool(in_supply), 'risk_pct': round(risk_pct, 2), 'base_rate_t1': round(p, 2) if p is not None else None, 'base_rate_sessions': H}
    return fails, info

def yahoo_index(symbol, years=2):
    """Index OHLC from Yahoo (e.g. ^NSEI). Returns empty DataFrame on failure."""
    try:
        import yfinance as yf
        d = yf.download(symbol, period=f'{years}y', interval='1d', progress=False, auto_adjust=False, threads=False)
        if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
        d = d[['Open', 'High', 'Low', 'Close', 'Volume']].apply(pd.to_numeric, errors='coerce').dropna(subset=['Open', 'High', 'Low', 'Close']).fillna(0)
        d.index = pd.to_datetime(d.index)
        if getattr(d.index, 'tz', None) is not None: d.index = d.index.tz_convert('Asia/Kolkata').tz_localize(None)
        d.index = d.index.normalize(); d = d[~d.index.duplicated(keep='last')].sort_index()
        n = now_ist()
        if len(d) and d.index[-1].date() == n.date() and n.hour * 60 + n.minute < 16 * 60: d = d.iloc[:-1]
        return d
    except Exception:
        return pd.DataFrame()

WORLD = [('^NSEI', 'NIFTY 50'), ('^NSEBANK', 'BANK NIFTY'), ('^INDIAVIX', 'India VIX'), ('^GSPC', 'S&P 500'), ('^IXIC', 'Nasdaq'),
         ('CL=F', 'Crude oil WTI'), ('BZ=F', 'Brent'), ('GC=F', 'Gold'), ('DX-Y.NYB', 'US Dollar index'), ('^TNX', 'US 10Y yield'), ('INR=X', 'USD/INR')]
SECTORS = [('^CNXIT', 'IT'), ('^CNXAUTO', 'Auto'), ('^CNXPHARMA', 'Pharma'), ('^CNXMETAL', 'Metal'), ('^CNXENERGY', 'Energy'), ('^CNXFMCG', 'FMCG'), ('^CNXINFRA', 'Infra')]

def _snapshot(pairs):
    out = []
    try: import yfinance as yf
    except Exception: return out
    for sym, name in pairs:
        try:
            d = yf.download(sym, period='10d', interval='1d', progress=False, auto_adjust=False, threads=False)
            if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
            c = pd.to_numeric(d['Close'], errors='coerce').dropna()
            if len(c) >= 2: out.append({'symbol': sym, 'name': name, 'close': round(float(c.iloc[-1]), 2), 'change_pct': round(float((c.iloc[-1] / c.iloc[-2] - 1) * 100), 2), 'date': str(pd.Timestamp(c.index[-1]).date())})
        except Exception: continue
    return out
def world_snapshot(): return _snapshot(WORLD)
def sector_snapshot(): return _snapshot(SECTORS)

def google_news(query, n=5):
    """Headlines only (title, link, source, time) from Google News RSS."""
    if os.getenv('DEMO'): return []
    try:
        import xml.etree.ElementTree as ET
        r = SESSION.get('https://news.google.com/rss/search', params={'q': query, 'hl': 'en-IN', 'gl': 'IN', 'ceid': 'IN:en'}, timeout=20); r.raise_for_status()
        out = []
        for it in ET.fromstring(r.content).iter('item'):
            link = (it.findtext('link') or '').strip()
            out.append({'title': (it.findtext('title') or '').strip(), 'link': link, 'url': link, 'source': (it.findtext('source') or '').strip(), 'published': (it.findtext('pubDate') or '').strip()})
            if len(out) >= n: break
        return out
    except Exception:
        return []

def _nse_session():
    s = requests.Session(); s.headers.update({**UA, 'Accept': 'application/json', 'Referer': 'https://www.nseindia.com/'}); return s

def nse_fo_bhav(today=None):
    """Free EOD F&O OI from NSE bhavcopy. Returns (date, {sym:{oi,oich,lot,pcr,fut_price_change_pct}}, status). Never raises."""
    import io, zipfile
    today = today or now_ist().date()
    for k in range(9):
        d = today - dt.timedelta(days=k)
        if d.weekday() >= 5: continue
        try:
            r = SESSION.get(f'https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip', timeout=25)
            if r.status_code != 200: continue
            z = zipfile.ZipFile(io.BytesIO(r.content)); df = pd.read_csv(z.open(z.namelist()[0]))
            df.columns = [c.strip() for c in df.columns]; df['XpryDt'] = pd.to_datetime(df['XpryDt']); res = {}
            for sym, g in df[df.FinInstrmTp == 'STF'].groupby('TckrSymb'):
                x = g.sort_values('XpryDt').iloc[0]; base = x.OpnIntrst - x.ChngInOpnIntrst
                pc = x.get('PrvsClsPric'); cl = x.get('ClsPric')
                res[sym] = {'oi': float(x.OpnIntrst), 'oich': float(x.ChngInOpnIntrst / base * 100) if base else None,
                            'lot': int(x.NewBrdLotQty) if 'NewBrdLotQty' in g else None,
                            'fut_price_change_pct': float((cl / pc - 1) * 100) if pc and cl else None}
            for sym, g in df[df.FinInstrmTp == 'STO'].groupby('TckrSymb'):
                g = g[g.XpryDt == g.XpryDt.min()]; pe = g[g.OptnTp == 'PE'].TtlTradgVol.sum(); ce = g[g.OptnTp == 'CE'].TtlTradgVol.sum()
                if sym in res and ce: res[sym]['pcr'] = float(pe / ce)
            return d, res, f'OK: NSE F&O bhavcopy {d.isoformat()}'
        except Exception:
            continue
    return None, {}, 'OI unavailable: NSE bhavcopy not reachable from this runner (OI is optional for swing)'

def fii_dii():
    try:
        s = _nse_session(); s.get('https://www.nseindia.com', timeout=15)
        r = s.get('https://www.nseindia.com/api/fiidiiTradeReact', timeout=15)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

def nse_extras(names, today):
    """Results/board-meeting dates + corporate actions (next 30 days) + volume gainers. Never raises. -> (events{sym:[(date,text)]}, gainers set, checked set)"""
    try:
        s = _nse_session(); s.get('https://www.nseindia.com', timeout=15)
    except Exception:
        return {}, set(), set()
    def get(path, **p):
        try:
            r = s.get('https://www.nseindia.com/api/' + path, params=p, timeout=20); return r.json() if r.status_code == 200 else None
        except Exception: return None
    vg = get('live-analysis-volume-gainers'); gain = {z.get('symbol') for z in (vg or {}).get('data', [])} if isinstance(vg, dict) else set()
    ev, checked = {}, set()
    for n in names:
        L = []
        for path, kd, kt in (('corporates-corporateActions', 'exDate', 'subject'), ('event-calendar', 'date', 'purpose')):
            j = get(path, index='equities', symbol=n)
            if isinstance(j, list):
                checked.add(n)
                for z in j:
                    t = pd.to_datetime(z.get(kd), errors='coerce', dayfirst=True)
                    if pd.notna(t) and 0 <= (t.date() - today).days <= 30: L.append((t.date(), str(z.get(kt) or z.get('bm_desc') or '')[:70]))
        ev[n] = sorted(set(L)); time.sleep(0.4)
    return ev, gain, checked

def apply_event_gates(rows, ev, checked, today):
    """Results within 3 days -> BLOCK; results inside the holding window -> warning; unchecked -> warning."""
    for r in rows:
        sym = r['symbol']; evs = ev.get(sym, []) if ev else []
        r['events'] = [{'date': d.isoformat(), 'text': t} for d, t in evs]
        r['events_status'] = 'OK' if sym in checked else 'NO DATA — NSE se results/corporate-action date check nahi hua'
        res = [(d, t) for d, t in evs if 'result' in t.lower()]
        near = [(d, t) for d, t in res if (d - today).days <= CFG['events_block_days']]
        mid = [(d, t) for d, t in res if CFG['events_block_days'] < (d - today).days <= 14]
        if r.get('signal') != 'BUY': continue
        if near:
            d, t = near[0]; r['signal'] = 'WAIT'; r['risk']['verdict'] = 'BLOCK'
            r['risk']['reasons'].append(f'Results/board meeting {d:%d-%b} ({t}) — gap risk, naya entry mat lo'); r['reason'] = '; '.join(r['risk']['reasons'])
        elif mid:
            r['reason'] += f' | ⚠ Results {mid[0][0]:%d-%b} holding window ke andar — pehle exit ya size chhota rakho'
        elif sym not in checked:
            r['reason'] += ' | ⚠ NSE results-date check nahi ho paaya — broker/NSE par khud dekho'
# ================= END QUALITY GATES + CONTEXT FEEDS =================

def rsi(series,n=14):
    delta=series.diff(); gain=delta.clip(lower=0).ewm(alpha=1/n,adjust=False,min_periods=n).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/n,adjust=False,min_periods=n).mean()
    rs=gain/loss.replace(0,np.nan); out=100-100/(1+rs); return out.mask((loss==0)&(gain>0),100).fillna(50)
def enrich(d):
    x=d.copy(); c=x.Close; prev=c.shift()
    x['ema20']=c.ewm(span=20,adjust=False).mean(); x['ema50']=c.ewm(span=50,adjust=False).mean()
    tr=pd.concat([x.High-x.Low,(x.High-prev).abs(),(x.Low-prev).abs()],axis=1).max(axis=1)
    x['atr']=tr.ewm(alpha=1/CFG['atr_period'],adjust=False,min_periods=CFG['atr_period']).mean()
    x['rsi']=rsi(c); x['prior_high']=x.High.rolling(20).max().shift(); x['prior_low']=x.Low.rolling(20).min().shift()
    x['vol_x']=x.Volume/x.Volume.shift().rolling(20).mean()
    x['macd']=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    x['macd_signal']=x['macd'].ewm(span=9,adjust=False).mean()
    x['macd_hist']=x['macd']-x['macd_signal']
    return x

def _pivot_points(values,left=3,right=3):
    highs=[];lows=[];a=np.asarray(values,dtype=float)
    for i in range(left,len(a)-right):
        w=a[i-left:i+right+1]
        if a[i]==np.max(w) and np.sum(w==a[i])==1:highs.append(i)
        if a[i]==np.min(w) and np.sum(w==a[i])==1:lows.append(i)
    return highs,lows

def confirmed_pivots(d,k=3):
    h=d.High.values; l=d.Low.values; raw=[]
    for i in range(k,len(d)-k):
        if h[i]>=h[i-k:i+k+1].max():raw.append((i,'H',float(h[i])))
        if l[i]<=l[i-k:i+k+1].min():raw.append((i,'L',float(l[i])))
    raw.sort(key=lambda x:(x[0],x[1])); out=[]
    for p in raw:
        if out and out[-1][1]==p[1]:
            if (p[1]=='H' and p[2]>=out[-1][2]) or (p[1]=='L' and p[2]<=out[-1][2]):out[-1]=p
        else:out.append(p)
    return out

def harmonic_candidate(d,atr):
    pv=confirmed_pivots(d.tail(180).reset_index(drop=True),3); zig=[]
    for p in pv:
        if not zig:zig.append(p);continue
        last=zig[-1]
        if p[1]==last[1]:
            if (p[1]=='H' and p[2]>=last[2]) or (p[1]=='L' and p[2]<=last[2]):zig[-1]=p
        elif abs(p[2]-last[2])>=max(1.5*atr,float(d.Close.iloc[-1])*.015):zig.append(p)
    if len(zig)<5:return None
    q=zig[-5:]; types=''.join(x[1] for x in q)
    if types not in ('LHLHL','HLHLH'):return None
    X,A,B,C,D=[x[2] for x in q]; xa=abs(A-X);ab=abs(A-B);bc=abs(C-B);cd=abs(C-D)
    if min(xa,ab,bc,cd)<=0:return None
    rab=ab/xa;rbc=bc/ab;rcd=cd/bc;rxd=abs(A-D)/xa
    tests={
      'Gartley':(.55<=rab<=.68 and .382<=rbc<=.886 and .70<=rxd<=.84 and 1.0<=rcd<=1.7),
      'Bat':(.35<=rab<=.55 and .382<=rbc<=.886 and .82<=rxd<=.95 and 1.5<=rcd<=2.7),
      'Butterfly':(.70<=rab<=.86 and .382<=rbc<=.886 and 1.2<=rxd<=1.7 and 1.5<=rcd<=2.4),
      'Crab':(.35<=rab<=.68 and .382<=rbc<=.886 and 1.5<=rxd<=1.72 and 2.0<=rcd<=3.8),
      'Deep Crab':(.82<=rab<=.92 and .382<=rbc<=.886 and 1.5<=rxd<=1.72 and 2.0<=rcd<=3.8)}
    name=next((k for k,v in tests.items() if v),None)
    if not name:return None
    return {'name':name,'direction':'BULL' if types=='LHLHL' else 'BEAR','ratios':[round(rab,3),round(rbc,3),round(rcd,3),round(rxd,3)],'status':'CANDIDATE — PRZ/reversal confirmation required','points':[{'index':int(x[0]),'price':round(float(x[2]),2),'label':lab} for x,lab in zip(q,'XABCD')]}

def elliott_candidate(d,atr):
    pv=confirmed_pivots(d.tail(180).reset_index(drop=True),3); zig=[]
    for p in pv:
        if not zig:zig.append(p);continue
        last=zig[-1]
        if p[1]==last[1]:
            if (p[1]=='H' and p[2]>=last[2]) or (p[1]=='L' and p[2]<=last[2]):zig[-1]=p
        elif abs(p[2]-last[2])>=max(1.2*atr,float(d.Close.iloc[-1])*.012):zig.append(p)
    if len(zig)>=5:
        q=zig[-5:]; ty=''.join(x[1] for x in q); p=[x[2] for x in q]; close=float(d.Close.iloc[-1])
        if ty=='LHLHL':
            l0,h1,l2,h3,l4=p; w1=h1-l0; w3=h3-l2
            if l2>l0 and h3>h1 and l4>h1 and w3>w1 and .236<=(h3-l4)/max(w3,1e-9)<=.62 and close>l4:return 'Wave-4 pullback candidate; Wave-5 extension possible'
    return None

def gann_levels(close,anchor=None):
    root=np.sqrt(max(close,.01)); sq=[round((root+.25*k)**2,2) for k in range(-8,9) if k]
    near=sorted(sq,key=lambda x:abs(x-close))[:4]
    fan=None
    if anchor:
        i1,p1,i2,p2=anchor; unit=(p2-p1)/max(i2-i1,1); bars=max(0,179-i2)
        fan={'1x1':round(p2+unit*bars,2),'2x1':round(p2+2*unit*bars,2),'1x2':round(p2+.5*unit*bars,2)}
    return {'square_of_9_nearby':sorted(near),'fan_projection':fan,'note':'Heuristic geometry only; not a standalone trade signal'}

def price_action(d):
    close=float(d.Close.iloc[-1]); high=float(d.High.iloc[-1]); low=float(d.Low.iloc[-1]); tr=pd.concat([d.High-d.Low,(d.High-d.Close.shift()).abs(),(d.Low-d.Close.shift()).abs()],axis=1).max(axis=1)
    atr=float(tr.rolling(14).mean().iloc[-1]) if len(d)>=14 else max(high-low,close*.01); atr=atr if np.isfinite(atr) and atr>0 else max(close*.01,.01)
    z=d.tail(180); hi_idx,lo_idx=_pivot_points(z.High.values)[0],_pivot_points(z.Low.values)[1]
    highs=[(int(i),float(z.High.iloc[i])) for i in hi_idx[-6:]]; lows=[(int(i),float(z.Low.iloc[i])) for i in lo_idx[-6:]]
    resist=sorted([v for _,v in highs if v>close]); support=sorted([v for _,v in lows if v<close],reverse=True)
    supply=[{'low':round(v-.35*atr,2),'high':round(v+.15*atr,2),'pivot_index':i} for i,v in highs[-2:]]
    demand=[{'low':round(v-.15*atr,2),'high':round(v+.35*atr,2),'pivot_index':i} for i,v in lows[-2:]]
    structure='RANGE / UNCONFIRMED'
    if len(highs)>=2 and len(lows)>=2:
        if highs[-1][1]>highs[-2][1] and lows[-1][1]>lows[-2][1]:structure='HH + HL (BULLISH)'
        elif highs[-1][1]<highs[-2][1] and lows[-1][1]<lows[-2][1]:structure='LH + LL (BEARISH)'
        elif highs[-1][1]>highs[-2][1]:structure='HIGHER HIGH; LOW STRUCTURE MIXED'
        elif highs[-1][1]<highs[-2][1]:structure='LOWER HIGH; LOW STRUCTURE MIXED'
    swlo=float(lows[-1][1]) if lows else float(z.Low.tail(60).min()); swhi=float(highs[-1][1]) if highs else float(z.High.tail(60).max()); lo0,hi0=sorted([swlo,swhi]); span=hi0-lo0
    fib={k:round(hi0-span*r,2) for k,r in [('0.236',.236),('0.382',.382),('0.500',.5),('0.618',.618),('0.786',.786)]} if span>0 else {}
    trend=[]
    if len(lows)>=2:trend.append({'kind':'Swing support trendline','x1':lows[-2][0],'y1':round(lows[-2][1],2),'x2':lows[-1][0],'y2':round(lows[-1][1],2)})
    if len(highs)>=2:trend.append({'kind':'Swing resistance trendline','x1':highs[-2][0],'y1':round(highs[-2][1],2),'x2':highs[-1][0],'y2':round(highs[-1][1],2)})
    o=float(d.Open.iloc[-1]); po=float(d.Open.iloc[-2]); pc=float(d.Close.iloc[-2]); body=abs(close-o); rng=max(high-low,1e-9); lower=min(o,close)-low; upper=high-max(o,close); patterns=[]
    if close>o and pc<po and close>=po and o<=pc:patterns.append('Bullish engulfing')
    if close<o and pc>po and close<=po and o>=pc:patterns.append('Bearish engulfing')
    if lower>=2*max(body,1e-9) and upper<=.35*max(body,1e-9):patterns.append('Hammer-like candle')
    if upper>=2*max(body,1e-9) and lower<=.35*max(body,1e-9):patterns.append('Shooting-star-like candle')
    # Fixed-range volume profile approximation: distribute each candle volume across price bins.
    profile=z.tail(120); plo=float(profile.Low.min()); phi=float(profile.High.max()); poc=vah=val=None
    if phi>plo and profile.Volume.sum()>0:
        edges=np.linspace(plo,phi,41); bins=np.zeros(40)
        for hh,ll,vv in zip(profile.High.values,profile.Low.values,profile.Volume.values):
            a=max(0,min(39,int(np.searchsorted(edges,ll,'right')-1))); b=max(a,min(39,int(np.searchsorted(edges,hh,'left')-1))); bins[a:b+1]+=vv/(b-a+1)
        pi=int(bins.argmax()); aa=bb=pi; acc=bins[pi]
        while acc<.70*bins.sum() and (aa>0 or bb<39):
            up=bins[bb+1] if bb<39 else -1; dn=bins[aa-1] if aa>0 else -1
            if up>=dn:bb+=1;acc+=bins[bb]
            else:aa-=1;acc+=bins[aa]
        ctr=(edges[:-1]+edges[1:])/2; poc=round(float(ctr[pi]),2); vah=round(float(edges[bb+1]),2); val=round(float(edges[aa]),2)
    harm=harmonic_candidate(d,atr); ell=elliott_candidate(d,atr); gann=gann_levels(close, (lows[-2][0],lows[-2][1],lows[-1][0],lows[-1][1]) if len(lows)>=2 else None)
    # Original LT engine pattern family: H&S / inverse H&S plus double top/bottom candidates.
    piv=confirmed_pivots(z.reset_index(drop=True),3); chart_patterns=[]
    elliott_points=[{'index':int(x[0]),'price':round(float(x[2]),2),'label':str(i)} for i,x in enumerate(piv[-6:])] if ell else []
    if len(piv)>=5:
        q=piv[-5:];ty=''.join(x[1] for x in q);pp=[x[2] for x in q]
        if ty=='HLHLH' and pp[2]>max(pp[0],pp[4]) and abs(pp[0]-pp[4])/max((pp[0]+pp[4])/2,1e-9)<=.10:
            neck=(pp[1]+pp[3])/2;chart_patterns.append({'name':'Head & Shoulders','side':'BEAR','neckline':round(neck,2),'status':'BROKEN' if close<neck else 'FORMING'})
        if ty=='LHLHL' and pp[2]<min(pp[0],pp[4]) and abs(pp[0]-pp[4])/max((pp[0]+pp[4])/2,1e-9)<=.10:
            neck=(pp[1]+pp[3])/2;chart_patterns.append({'name':'Inverse Head & Shoulders','side':'BULL','neckline':round(neck,2),'status':'BROKEN' if close>neck else 'FORMING'})
    # Measured-move / AB=CD / consolidation-range projections (candidate levels only).
    measured=[]
    if len(piv)>=3:
        q=piv[-3:]
        if ''.join(x[1] for x in q)=='LHL':
            A,B,C=[x[2] for x in q]
            if C>A and close>B:
                measured.append({'name':'AB=CD measured move','level':round(C+(B-A),2),'side':'BULL'})
                measured.append({'name':'AB=CD 1.272 extension','level':round(C+1.272*(B-A),2),'side':'BULL'})
        if ''.join(x[1] for x in q)=='HLH':
            A,B,C=[x[2] for x in q]
            if C<A and close<B:
                measured.append({'name':'Bearish measured move','level':round(C-(A-B),2),'side':'BEAR'})
    for nbox in (20,30,40):
        if len(d)>nbox+5:
            seg=d.iloc[-(nbox+5):-5];bh=float(seg.High.max());bl=float(seg.Low.min())
            if (bh-bl)/max(bl,1e-9)<.12 and close>bh:
                measured.append({'name':f'{nbox}-bar range breakout projection','level':round(bh+(bh-bl),2),'side':'BULL'});break
            if (bh-bl)/max(bl,1e-9)<.12 and close<bl:
                measured.append({'name':f'{nbox}-bar range breakdown projection','level':round(bl-(bh-bl),2),'side':'BEAR'});break
    # Wick-based liquidity references from the same rejection logic used by LT weekly/monthly analysis.
    wick_liquidity=[]
    for j in range(max(0,len(z)-150),len(z)):
        oo,hh,ll,cc=map(float,(z.Open.iloc[j],z.High.iloc[j],z.Low.iloc[j],z.Close.iloc[j]))
        rr=max(hh-ll,1e-9);up=hh-max(oo,cc);dn=min(oo,cc)-ll
        if up>=.40*rr and up>=.5*atr:wick_liquidity.append({'kind':'RESISTANCE / upper-wick liquidity','level':round(hh,2)})
        if dn>=.40*rr and dn>=.5*atr:wick_liquidity.append({'kind':'SUPPORT / lower-wick liquidity','level':round(ll,2)})
    # Cluster pivot levels into confluence bands rather than flooding the chart with every pivot.
    levels=sorted([(v,'SUPPORT') for v in support[:6]]+[(v,'RESISTANCE') for v in resist[:6]])
    confluence=[]
    for val,kind in levels:
        if confluence and confluence[-1]['kind']==kind and abs(val-confluence[-1]['mid'])<=.5*atr:
            zc=confluence[-1];zc['levels'].append(round(val,2));zc['mid']=round(float(np.mean(zc['levels'])),2)
        else:confluence.append({'kind':kind,'mid':round(val,2),'levels':[round(val,2)]})
    # Weekly and monthly supply/demand are calculated from resampled completed EOD bars.
    def timeframe_zones(frame, label):
        if frame is None or len(frame)<12: return {'status':'INSUFFICIENT DATA','supply':[],'demand':[]}
        ff=frame.copy(); ff=ff.dropna(subset=['High','Low','Close'])
        hh,_=_pivot_points(ff.High.values,2,2); _,ll=_pivot_points(ff.Low.values,2,2)
        sup=[]; dem=[]
        prev=ff.Close.shift(); trf=pd.concat([ff.High-ff.Low,(ff.High-prev).abs(),(ff.Low-prev).abs()],axis=1).max(axis=1)
        tf_atr=float(trf.tail(14).mean()) if len(ff)>=14 else float(trf.mean())
        unit=max(float(ff.Close.iloc[-1])*.003, (tf_atr if np.isfinite(tf_atr) else 0)*.25)
        for ix in hh[-4:]:
            val=float(ff.High.iloc[ix]); sup.append({'low':round(val-unit,2),'high':round(val+unit,2),'pivot_date':str(pd.Timestamp(ff.index[ix]).date())})
        for ix in ll[-4:]:
            val=float(ff.Low.iloc[ix]); dem.append({'low':round(val-unit,2),'high':round(val+unit,2),'pivot_date':str(pd.Timestamp(ff.index[ix]).date())})
        return {'status':'AVAILABLE','supply':sup,'demand':dem}
    weekly_frame=d.resample('W-FRI').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    monthly_frame=d.resample('ME').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    weekly=timeframe_zones(weekly_frame, 'WEEKLY')
    monthly=timeframe_zones(monthly_frame, 'MONTHLY')
    def timeframe_fib(frame):
        if frame is None or len(frame)<8: return {'status':'INSUFFICIENT DATA','retracement':{},'extensions':{}}
        sample=frame.tail(52); low0=float(sample.Low.min()); high0=float(sample.High.max()); width=high0-low0
        if width<=0: return {'status':'INSUFFICIENT DATA','retracement':{},'extensions':{}}
        return {'status':'AVAILABLE','swing_low':round(low0,2),'swing_high':round(high0,2),'retracement':{k:round(high0-width*r,2) for k,r in [('0.382',.382),('0.500',.5),('0.618',.618),('0.786',.786)]},'extensions':{k:round(low0+width*r,2) for k,r in [('1.272',1.272),('1.618',1.618)]}}
    weekly_fib=timeframe_fib(weekly_frame); monthly_fib=timeframe_fib(monthly_frame)
    fib_extensions={}
    if span>0:
        fib_extensions={'1.272':round(lo0+span*1.272,2),'1.618':round(lo0+span*1.618,2),'2.000':round(lo0+span*2.0,2)}
    return {'as_of':str(pd.Timestamp(d.index[-1]).date()),'structure':structure,'nearest_support':round(support[0],2) if support else None,'next_support':round(support[1],2) if len(support)>1 else None,'nearest_resistance':round(resist[0],2) if resist else None,'next_resistance':round(resist[1],2) if len(resist)>1 else None,'supply_zones':supply,'demand_zones':demand,'weekly_supply_demand':weekly,'monthly_supply_demand':monthly,'weekly_fibonacci':weekly_fib,'monthly_fibonacci':monthly_fib,'fibonacci':fib,'fibonacci_extensions':fib_extensions,'trendlines':trend,'patterns':patterns or ['No simple reversal pattern detected'],'swing_range':{'low':round(lo0,2),'high':round(hi0,2)},'volume_profile':{'poc':poc,'vah':vah,'val':val},'harmonic_candidate':harm,'elliott_candidate':ell,'gann_levels':gann,'chart_patterns':chart_patterns,'measured_moves':measured,'wick_liquidity':wick_liquidity[-12:],'confluence_levels':confluence,'elliott_points':elliott_points,'method':'Adapted Intelligence Engine v6.1.1: supply/demand, swing trendlines, Fibonacci, harmonic (Gartley/Bat/Butterfly/Crab/Deep Crab), Elliott, Gann Square-of-9/fan, H&S/double patterns, fixed-range volume profile, wick liquidity, BOS/CHOCH, FVG/OB, Wyckoff, liquidity sweeps and measured moves. All rule-based candidates.'}


def pa_evidence(d):
    out=[]
    if len(d)<60:return out
    o,h,l,c,v=[d[k].astype(float).values for k in ('Open','High','Low','Close','Volume')]; n=len(c); body=abs(c[-1]-o[-1]); rng=max(h[-1]-l[-1],1e-9); med=float(np.nanmedian(v[-21:-1])); vr=v[-1]/med if med>0 else 0
    lower=min(o[-1],c[-1])-l[-1]; upper=h[-1]-max(o[-1],c[-1])
    if c[-2]<o[-2] and c[-1]>o[-1] and c[-1]>=o[-2] and o[-1]<=c[-2]:out.append(('Candlestick','BULL','Bullish engulfing'))
    if c[-2]>o[-2] and c[-1]<o[-1] and c[-1]<=o[-2] and o[-1]>=c[-2]:out.append(('Candlestick','BEAR','Bearish engulfing'))
    if lower>=max(2*body,.45*rng) and c[-1]>=l[-1]+.6*rng:out.append(('Candlestick','BULL','Hammer / lower-wick rejection'))
    if upper>=max(2*body,.45*rng) and c[-1]<=l[-1]+.4*rng:out.append(('Candlestick','BEAR','Shooting-star / upper-wick rejection'))
    ph=float(np.max(h[-21:-1])); pl=float(np.min(l[-21:-1]))
    if c[-1]>ph:out.append(('Market Structure','BULL',f'BOS above {ph:.2f}; volume {vr:.2f}x'))
    if c[-1]<pl:out.append(('Market Structure','BEAR',f'BOS below {pl:.2f}; volume {vr:.2f}x'))
    boxh=float(np.max(h[-41:-1])); boxl=float(np.min(l[-41:-1]))
    if l[-1]<boxl and c[-1]>boxl and vr>=1.2:out.append(('Wyckoff','BULL',f'Spring/reclaim {boxl:.2f}; volume {vr:.2f}x'))
    if h[-1]>boxh and c[-1]<boxh and vr>=1.2:out.append(('Wyckoff','BEAR',f'Upthrust/rejection {boxh:.2f}; volume {vr:.2f}x'))
    if h[-1]>ph and c[-1]<ph:out.append(('Liquidity Sweep','BEAR',f'Buy-side sweep above {ph:.2f}'))
    if l[-1]<pl and c[-1]>pl:out.append(('Liquidity Sweep','BULL',f'Sell-side sweep below {pl:.2f}'))
    if l[-1]>h[-3]:out.append(('SMC / FVG','BULL',f'Bullish FVG {h[-3]:.2f}-{l[-1]:.2f}'))
    if h[-1]<l[-3]:out.append(('SMC / FVG','BEAR',f'Bearish FVG {h[-1]:.2f}-{l[-3]:.2f}'))
    atr=float(np.nanmean([max(h[j]-l[j],abs(h[j]-c[j-1]),abs(l[j]-c[j-1])) for j in range(max(1,n-15),n)]))
    if atr>0 and c[-2]>o[-2] and c[-2]-o[-2]>1.5*atr and c[-2]>np.max(h[-12:-2]):
        j=next((j for j in range(n-3,max(-1,n-8),-1) if c[j]<o[j]),None)
        if j is not None:out.append(('SMC / Order Block','BULL',f'Demand OB candidate {l[j]:.2f}-{h[j]:.2f}'))
    if atr>0 and o[-2]>c[-2] and o[-2]-c[-2]>1.5*atr and c[-2]<np.min(l[-12:-2]):
        j=next((j for j in range(n-3,max(-1,n-8),-1) if c[j]>o[j]),None)
        if j is not None:out.append(('SMC / Order Block','BEAR',f'Supply OB candidate {l[j]:.2f}-{h[j]:.2f}'))
    # Double top/bottom candidates: explicitly unconfirmed until neckline breaks.
    look=min(80,n-1); tol=float(np.nanmedian(c[-20:]))*.018; hh=h[-look:]; ll=l[-look:]
    tops=sorted([(i,float(hh[i])) for i in range(2,look-2) if hh[i]>=np.max(hh[i-2:i+3])]); bottoms=sorted([(i,float(ll[i])) for i in range(2,look-2) if ll[i]<=np.min(ll[i-2:i+3])])
    for i in range(len(tops)):
        for j in range(i+1,len(tops)):
            i1,p1=tops[i];i2,p2=tops[j]
            if i2-i1>=8 and abs(p1-p2)<=tol:
                neck=float(np.min(l[-look+i1:-look+i2+1]));out.append(('Chart Pattern','BEAR',f'Double Top candidate; neckline {neck:.2f}; '+('broken' if c[-1]<neck else 'unconfirmed')));break
        else:continue
        break
    for i in range(len(bottoms)):
        for j in range(i+1,len(bottoms)):
            i1,p1=bottoms[i];i2,p2=bottoms[j]
            if i2-i1>=8 and abs(p1-p2)<=tol:
                neck=float(np.max(h[-look+i1:-look+i2+1]));out.append(('Chart Pattern','BULL',f'Double Bottom candidate; neckline {neck:.2f}; '+('broken' if c[-1]>neck else 'unconfirmed')));break
        else:continue
        break
    # Flag / compression candidates, never promoted to a confirmed trade by themselves.
    impulse=(c[-11]/c[-26]-1)*100 if n>=30 else 0; consolidation=(np.max(h[-10:])-np.min(l[-10:]))/max(c[-10],1e-9)*100 if n>=30 else 999
    if impulse>7 and consolidation<max(4,abs(impulse)*.55):out.append(('Chart Pattern','BULL',f'Bull-flag candidate; impulse {impulse:.1f}%, consolidation {consolidation:.1f}%'))
    elif impulse<-7 and consolidation<max(4,abs(impulse)*.55):out.append(('Chart Pattern','BEAR',f'Bear-flag candidate; impulse {impulse:.1f}%, consolidation {consolidation:.1f}%'))
    return out

def signal_at(d,i):
    if i<60:return None
    x=d.iloc[i]; px=float(x.Close); atr=safe_float(x.atr); e20=float(x.ema20); e50=float(x.ema50); vr=safe_float(x.vol_x) or 0; r=float(x.rsi)
    if not atr or not np.isfinite(atr):return None
    prior_hi=float(d.High.iloc[i-20:i].max()); prior_lo=float(d.Low.iloc[i-20:i].min()); bullish=bool(x.Close>x.Open); prev_bear=bool(d.Close.iloc[i-1]<d.Open.iloc[i-1]); engulf=bullish and prev_bear and x.Close>=d.Open.iloc[i-1] and x.Open<=d.Close.iloc[i-1]
    breakout=px>prior_hi and vr>=CFG['volume_multiple'] and e20>e50 and r>=52
    pullback=e20>e50 and x.Low<=e20*1.015 and px>e20 and (engulf or (bullish and px>(x.High+x.Low)/2)) and 48<=r<=72 and (px-e20)/atr<=2.0
    breakdown=px<prior_lo and vr>=CFG['volume_multiple'] and e20<e50
    if breakout:kind='Breakout'; side='BUY'; sl=min(float(x.Low)-.25*atr,prior_hi-.45*atr)
    elif pullback:kind='Pullback'; side='BUY'; sl=min(float(x.Low)-.25*atr,e20-.35*atr)
    elif breakdown:kind='Breakdown / EXIT'; side='SELL'; sl=None
    else:return None
    entry=px; risk=entry-sl if side=='BUY' else None
    target=entry+CFG['min_rr']*risk if risk and risk>0 else None
    target2=entry+2.5*risk if risk and risk>0 else None
    return {'setup':kind,'side':side,'entry':entry,'sl':sl,'target':target,'target2':target2,'atr':atr,'rsi':r,'vol_x':vr,'prior_high':prior_hi,'prior_low':prior_lo,'ema20':e20,'ema50':e50,'bar':str(pd.Timestamp(d.index[i]).date())}

def backtest(d):
    """Signal at close of day i; entry at next session open, not same-day close."""
    trades=[]; last=-999
    for i in range(60,len(d)-CFG['backtest_horizon']-1):
        sig=signal_at(d,i)
        if not sig or sig['side']!='BUY' or i<last+CFG['holding_sessions']: continue
        entry=float(d.Open.iloc[i+1]); sl=float(sig['sl'])
        if not np.isfinite(entry) or entry<=0 or entry<=sl: continue
        risk=entry-sl; tp=entry+CFG['min_rr']*risk; result=None
        # If next session opens below stop, assume stop execution at open (gap risk).
        if float(d.Open.iloc[i+1])<=sl: result=(float(d.Open.iloc[i+1])-entry)/risk
        else:
            for j in range(i+1,min(i+1+CFG['backtest_horizon'],len(d))):
                op=float(d.Open.iloc[j]); lo=float(d.Low.iloc[j]); hi=float(d.High.iloc[j])
                if op<=sl: result=(op-entry)/risk; break
                if op>=tp: result=(tp-entry)/risk; break
                # Conservative stop-first if both stop and target trade inside same daily candle.
                if lo<=sl: result=-1.0; break
                if hi>=tp: result=CFG['min_rr']; break
            if result is None:
                last_close=float(d.Close.iloc[min(i+CFG['backtest_horizon'],len(d)-1)])
                result=(last_close-entry)/risk
        result-=CFG['cost_pct_round_trip']/100*entry/risk
        trades.append(result); last=i
    if not trades:return {'n':0,'win':None,'avg_r':None,'net_r':0,'entry_model':'NEXT_SESSION_OPEN'}
    a=np.asarray(trades); return {'n':len(a),'win':round(float((a>0).mean()*100),1),'avg_r':round(float(a.mean()),2),'net_r':round(float(a.sum()),2),'entry_model':'NEXT_SESSION_OPEN'}

def monte_carlo(d,entry,sl,tp):
    if os.getenv('DEMO'): pass
    ret=d.Close.pct_change().dropna().tail(180).values
    if len(ret)<30:return {'target':None,'stop':None,'open':None}
    rng=np.random.default_rng(27); n=CFG['monte_carlo_paths']; hits={'target':0,'stop':0,'open':0}
    for _ in range(n):
        price=entry; state='open'
        for rr in rng.choice(ret,size=CFG['holding_sessions'],replace=True):
            nxt=price*(1+rr)
            if nxt<=sl:state='stop';break
            if nxt>=tp:state='target';break
            price=nxt
        hits[state]+=1
    return {k:round(v/n*100,1) for k,v in hits.items()}

def chart_payload(d):
    x=enrich(d).tail(CFG['chart_bars']); out=[]
    for ts,r in x.iterrows():
        out.append({'time':pd.Timestamp(ts).strftime('%Y-%m-%d'),'open':round(float(r.Open),2),'high':round(float(r.High),2),'low':round(float(r.Low),2),'close':round(float(r.Close),2),'volume':int(max(0,float(r.Volume))),'ema20':round(float(r.ema20),2),'ema50':round(float(r.ema50),2),'rsi':round(float(r.rsi),1),'macd':round(float(r.macd),4),'macd_signal':round(float(r.macd_signal),4),'macd_hist':round(float(r.macd_hist),4)})
    return out

def quant_metrics(d,benchmark):
    r=d.Close.pct_change().dropna(); rf=.065/252
    result={'alpha':None,'beta':None,'sharpe':None,'sortino':None,'correlation':None,'annual_volatility':None,'obv':'DATA UNAVAILABLE','parabolic':'—'}
    if benchmark is not None and len(benchmark)>2:
        b=benchmark.Close.pct_change().dropna(); ix=r.index.intersection(b.index); a=r.loc[ix]; bb=b.loc[ix]
        if len(ix)>=40 and bb.var()>0 and a.std()>0:
            beta=float(np.cov(a,bb)[0,1]/bb.var()); alpha=float(((a.mean()-rf)-beta*(bb.mean()-rf))*252*100)
            result.update(alpha=round(alpha,2),beta=round(beta,2),correlation=round(float(a.corr(bb)),2))
    if len(r)>=40 and r.std()>0:
        result['sharpe']=round(float((r.mean()-rf)/r.std()*np.sqrt(252)),2)
        downside=np.sqrt((np.minimum(r-rf,0)**2).mean())
        result['sortino']=round(float((r.mean()-rf)/downside*np.sqrt(252)),2) if downside>0 else None
        result['annual_volatility']=round(float(r.std()*np.sqrt(252)*100),1)
    obv=(np.sign(d.Close.diff().fillna(0))*d.Volume).cumsum()
    result['obv']='↑' if len(obv)>=11 and obv.iloc[-1]>obv.iloc[-11] else '↓'
    y=d.Close.values[-40:-3]
    if len(y)>=30:
        xx=np.linspace(-1,1,len(y)); aa,bb,cc=np.polyfit(xx,y,2); xl=(len(y)+2)/(len(y)-1)*2-1
        projected=aa*xl*xl+bb*xl+cc; dev=(d.Close.iloc[-1]/projected-1)*100 if projected else 0
        result['parabolic']='↑' if aa>0 and dev>2 else '↓' if aa<0 and dev< -2 else '—'
    return result

def build_row(sym,d,fo,regime,benchmark=None):
    x=enrich(d); s=signal_at(x,len(x)-1)
    if s is None:return None
    patterns=pa_evidence(x); pa=price_action(x); pa.update(structure_overlay(x))
    bt=backtest(x); quant=quant_metrics(x,benchmark); gate_info={}
    if s['side']=='BUY':
        risk=s['entry']-s['sl']; rr=(s['target']-s['entry'])/risk if risk>0 else 0
        risk_budget=CFG['capital']*CFG['risk_fraction']; max_cap=CFG['capital']*CFG['max_position_fraction']
        qty=max(0,min(int(risk_budget/risk) if risk>0 else 0,int(max_cap/s['entry']) if s['entry']>0 else 0))
        max_loss=round(qty*risk,2); capital_used=round(qty*s['entry'],2)
        mc=monte_carlo(x,s['entry'],s['sl'],s['target'])
        why=[]
        if rr<CFG['min_rr']-1e-9:why.append('R:R below minimum')  # orig: if rr<CFG['min_rr']  (float error gave false BLOCK)
        if qty<1:why.append('Position size is below one share at the configured ₹500 risk budget / capital cap')
        if bt['n']<CFG['min_backtest_trades']:why.append(f"{CFG['backtest_horizon']}-session backtest sample {bt['n']} below {CFG['min_backtest_trades']}")
        if bt['avg_r'] is None or bt['avg_r']<=0:why.append('Backtest expectancy not positive / unavailable')
        if regime in ('BEARISH','SIDEWAYS'):why.append(f'NIFTY regime {regime}: long setup needs stronger confirmation')
        try:
            _gf,gate_info=swing_gates(x,s,pa,risk); why.extend(_gf)
        except Exception as _e: why.append(f'Quality gates could not run ({type(_e).__name__})')
        signal='BUY' if not why else 'WAIT'
        risk_obj={'verdict':'PASS' if not why else 'BLOCK','reasons':why,'qty':qty,'rr':round(rr,2),'max_loss':max_loss,'capital_used':capital_used,'risk_budget':round(risk_budget,2)}
    else:
        signal='SELL / EXIT';why=['Bearish breakdown: review existing long positions; not a cash short-entry instruction'];risk_obj={'verdict':'INFO','reasons':why,'qty':0,'rr':None,'max_loss':0,'capital_used':0}
        mc={'target':None,'stop':None,'open':None}
    fo_row=fo.get(sym); oi_pattern='DATA UNAVAILABLE'
    if fo_row and fo_row.get('oich') is not None and fo_row.get('fut_price_change_pct') is not None:
        op=fo_row['oich']; pp=fo_row['fut_price_change_pct']
        oi_pattern='LONG BUILDUP' if pp>0 and op>0 else 'SHORT BUILDUP' if pp<0 and op>0 else 'SHORT COVERING' if pp>0 and op<0 else 'LONG UNWINDING' if pp<0 and op<0 else 'NEUTRAL'
    setup_results=[{'strategy':s['setup'],'side':s['side'],'state':'SETUP','reason':f"Daily close {s['entry']:.2f}; EMA20 {s['ema20']:.2f}; EMA50 {s['ema50']:.2f}; volume {s['vol_x']:.2f}x"}]
    for cat,side,desc in patterns:setup_results.append({'strategy':cat,'side':'BUY' if side=='BULL' else 'SELL','state':'PATTERN_CANDIDATE','reason':desc})
    score=55+(10 if s['setup']=='Breakout' else 7)+(8 if s['vol_x']>=1.5 else 0)+(6 if s['ema20']>s['ema50'] else 0)+(6 if bt['avg_r'] and bt['avg_r']>0 else 0)+(5 if oi_pattern=='LONG BUILDUP' else 0)+(3 if quant.get('alpha') and quant['alpha']>0 else 0)+(3 if quant.get('sortino') and quant['sortino']>0 else 0)-min(20,len(why)*5)
    row={'symbol':sym,'signal':signal,'setup':s['setup'],'entry':round(s['entry'],2),'sl':round(s['sl'],2) if s['sl'] else None,'target':round(s['target'],2) if s['target'] else None,'target1':round(s['target'],2) if s['target'] else None,'target2':round(s.get('target2'),2) if s.get('target2') else None,'rsi':round(s['rsi'],1),'vol_x':round(s['vol_x'],2),'backtest':bt,'replay':mc,'risk':risk_obj,'market_regime':regime,'score':int(max(0,min(100,score))),'confidence_score':int(max(0,min(100,score))),'score_type':'Technical confluence score; not a probability or guaranteed win rate','reason':'; '.join(why) if why else 'Daily EOD setup passed technical, risk and backtest gates; next-session trigger/price must be checked manually.','bar':s['bar'],'holding_sessions':CFG['holding_sessions'],'sector':SYMBOL_SECTOR.get(sym,'Others / Unclassified'),'quant':quant,'time_exit':f"Close after maximum {CFG['holding_sessions']} trading sessions if neither SL nor target hits",'oi':fo_row,'oi_pattern':oi_pattern,'strategy_results':setup_results,'pattern_candidates':patterns,'price_action':pa,'chart':None}
    row['quality_gates']=gate_info
    return row

def market_regime(nifty):
    if nifty is None or len(nifty)<60:return 'UNKNOWN'
    x=enrich(nifty).iloc[-1]
    if x.Close>x.ema20>x.ema50:return 'BULLISH'
    if x.Close<x.ema20<x.ema50:return 'BEARISH'
    return 'SIDEWAYS'

def source_links():
    if DATA_SOURCE!='tejhq': return [{'name':'Yahoo Finance daily OHLCV','url':'https://finance.yahoo.com/','role':'Primary daily OHLCV source via yfinance; free, may be delayed; not exchange-licensed'},{'name':'NSE archives / website','url':'https://www.nseindia.com/','role':'F&O OI (bhavcopy), results dates, FII/DII — best effort, cloud runners are sometimes blocked'},{'name':'Google News RSS','url':'https://news.google.com/','role':'Headlines only'},{'name':'ForexFactory calendar JSON','url':'https://nfs.faireconomy.media/','role':'High-impact economic events'}]
    return [{'name':'TejHQ EOD OHLCV API','url':'https://docs.tejhq.dev/','role':'Primary daily OHLCV source; free tier; third-party data, not exchange-licensed'}]

# =================== PRICE ACTION MODULES PORTED FROM INTELLIGENCE ENGINE v6.1.1 ===================
# Evidence is heuristic/descriptive; never interpreted as institutional order flow or a standalone signal.
def structure_overlay(d):
    x=d.tail(220).reset_index(drop=True)
    if len(x)<25:return {'bos':[],'choch':[],'fvg':[],'order_blocks':[],'structure_state':'INSUFFICIENT DATA','liquidity_sweeps':[]}
    h=x.High.values.astype(float); l=x.Low.values.astype(float); c=x.Close.values.astype(float); o=x.Open.values.astype(float)
    piv=confirmed_pivots(x,3); highs=[p for p in piv if p[1]=='H']; lows=[p for p in piv if p[1]=='L']
    close=float(c[-1]); bos=[]; choch=[]; fvg=[]; obs=[]; state='RANGE / UNCONFIRMED'
    if len(highs)>=2 and len(lows)>=2:
        if highs[-1][2]>highs[-2][2] and lows[-1][2]>lows[-2][2]:state='HH + HL (BULLISH)'
        elif highs[-1][2]<highs[-2][2] and lows[-1][2]<lows[-2][2]:state='LH + LL (BEARISH)'
    if highs and close>highs[-1][2]:
        bos.append({'side':'BULL','level':round(highs[-1][2],2),'index':highs[-1][0],'label':'Bullish BOS'})
        if state.startswith('LH + LL'):choch.append({'side':'BULL','level':round(highs[-1][2],2),'index':highs[-1][0],'label':'Bullish CHOCH'})
    if lows and close<lows[-1][2]:
        bos.append({'side':'BEAR','level':round(lows[-1][2],2),'index':lows[-1][0],'label':'Bearish BOS'})
        if state.startswith('HH + HL'):choch.append({'side':'BEAR','level':round(lows[-1][2],2),'index':lows[-1][0],'label':'Bearish CHOCH'})
    for i in range(2,len(x)):
        if l[i]>h[i-2]:
            lo,hi=float(h[i-2]),float(l[i])
            if not np.any(l[i+1:]<=lo):fvg.append({'side':'BULL','low':round(lo,2),'high':round(hi,2),'index':i-2,'label':'Bullish FVG'})
        if h[i]<l[i-2]:
            lo,hi=float(h[i]),float(l[i-2])
            if not np.any(h[i+1:]>=hi):fvg.append({'side':'BEAR','low':round(lo,2),'high':round(hi,2),'index':i-2,'label':'Bearish FVG'})
    tr=np.maximum(h-l,np.maximum(np.abs(h-np.r_[c[0],c[:-1]]),np.abs(l-np.r_[c[0],c[:-1]])))
    atr=float(np.nanmean(tr[-14:])) if len(tr)>=14 else float(np.nanmean(tr))
    if np.isfinite(atr) and atr>0:
        for i in range(max(12,len(x)-45),len(x)):
            if abs(c[i]-o[i])<1.5*atr:continue
            if c[i]>o[i] and c[i]>np.max(h[max(0,i-10):i]):
                j=next((j for j in range(i-1,max(-1,i-6),-1) if c[j]<o[j]),None)
                if j is not None:obs.append({'side':'BULL','low':round(float(l[j]),2),'high':round(float(h[j]),2),'index':j,'label':'Demand OB candidate'})
            elif c[i]<o[i] and c[i]<np.min(l[max(0,i-10):i]):
                j=next((j for j in range(i-1,max(-1,i-6),-1) if c[j]>o[j]),None)
                if j is not None:obs.append({'side':'BEAR','low':round(float(l[j]),2),'high':round(float(h[j]),2),'index':j,'label':'Supply OB candidate'})
    valid=[]
    for z in obs:
        after=x.iloc[z['index']+1:]
        broken=(after.Close<z['low']).any() if z['side']=='BULL' else (after.Close>z['high']).any()
        if not broken:valid.append(z)
    sweeps=[]
    ph=float(np.max(h[-21:-1])); pl=float(np.min(l[-21:-1]))
    if h[-1]>ph and close<ph:sweeps.append({'side':'BEAR','level':round(ph,2),'label':'Buy-side liquidity sweep'})
    if l[-1]<pl and close>pl:sweeps.append({'side':'BULL','level':round(pl,2),'label':'Sell-side liquidity sweep'})
    return {'bos':bos[-2:],'choch':choch[-2:],'fvg':fvg[-5:],'order_blocks':valid[-5:],
            'structure_state':state,'liquidity_sweeps':sweeps}

def pa_evidence(d):
    out=[]
    if len(d)<60:return out
    o,h,l,c,v=[d[k].astype(float).values for k in ('Open','High','Low','Close','Volume')]
    n=len(c); body=abs(c[-1]-o[-1]); rng=max(h[-1]-l[-1],1e-9); med=float(np.nanmedian(v[-21:-1])); vr=v[-1]/med if med>0 else 0
    lower=min(o[-1],c[-1])-l[-1]; upper=h[-1]-max(o[-1],c[-1])
    if c[-2]<o[-2] and c[-1]>o[-1] and c[-1]>=o[-2] and o[-1]<=c[-2]:out.append(('Candlestick','BULL','Bullish engulfing'))
    if c[-2]>o[-2] and c[-1]<o[-1] and c[-1]<=o[-2] and o[-1]>=c[-2]:out.append(('Candlestick','BEAR','Bearish engulfing'))
    if lower>=max(2*body,.45*rng) and c[-1]>=l[-1]+.6*rng:out.append(('Candlestick','BULL','Hammer / lower-wick rejection'))
    if upper>=max(2*body,.45*rng) and c[-1]<=l[-1]+.4*rng:out.append(('Candlestick','BEAR','Shooting-star / upper-wick rejection'))
    ph=float(np.max(h[-21:-1])); pl=float(np.min(l[-21:-1]))
    if c[-1]>ph:out.append(('Market Structure','BULL',f'BOS above {ph:.2f}; volume {vr:.2f}x'))
    if c[-1]<pl:out.append(('Market Structure','BEAR',f'BOS below {pl:.2f}; volume {vr:.2f}x'))
    boxh=float(np.max(h[-41:-1])); boxl=float(np.min(l[-41:-1]))
    if l[-1]<boxl and c[-1]>boxl and vr>=1.2:out.append(('Wyckoff','BULL',f'Spring/reclaim {boxl:.2f}; volume {vr:.2f}x'))
    if h[-1]>boxh and c[-1]<boxh and vr>=1.2:out.append(('Wyckoff','BEAR',f'Upthrust/rejection {boxh:.2f}; volume {vr:.2f}x'))
    if h[-1]>ph and c[-1]<ph:out.append(('Liquidity Sweep','BEAR',f'Buy-side sweep above {ph:.2f}'))
    if l[-1]<pl and c[-1]>pl:out.append(('Liquidity Sweep','BULL',f'Sell-side sweep below {pl:.2f}'))
    if l[-1]>h[-3]:out.append(('SMC / FVG','BULL',f'Bullish FVG {h[-3]:.2f}-{l[-1]:.2f}'))
    if h[-1]<l[-3]:out.append(('SMC / FVG','BEAR',f'Bearish FVG {h[-1]:.2f}-{l[-3]:.2f}'))
    tr=np.maximum(h-l,np.maximum(np.abs(h-np.r_[c[0],c[:-1]]),np.abs(l-np.r_[c[0],c[:-1]])))
    atr=float(np.nanmean(tr[-14:]))
    if atr>0 and c[-2]>o[-2] and c[-2]-o[-2]>1.5*atr and c[-2]>np.max(h[-12:-2]):
        j=next((j for j in range(n-3,max(-1,n-8),-1) if c[j]<o[j]),None)
        if j is not None:out.append(('SMC / Order Block','BULL',f'Demand OB candidate {l[j]:.2f}-{h[j]:.2f}'))
    if atr>0 and o[-2]>c[-2] and o[-2]-c[-2]>1.5*atr and c[-2]<np.min(l[-12:-2]):
        j=next((j for j in range(n-3,max(-1,n-8),-1) if c[j]>o[j]),None)
        if j is not None:out.append(('SMC / Order Block','BEAR',f'Supply OB candidate {l[j]:.2f}-{h[j]:.2f}'))
    # Double top/bottom and flag/compression candidates, unconfirmed until neckline break.
    look=min(80,n-1);tol=float(np.nanmedian(c[-20:]))*.018;hh=h[-look:];ll=l[-look:]
    tops=sorted([(i,float(hh[i])) for i in range(2,look-2) if hh[i]>=np.max(hh[i-2:i+3])]);bottoms=sorted([(i,float(ll[i])) for i in range(2,look-2) if ll[i]<=np.min(ll[i-2:i+3])])
    for seq,side in ((tops,'BEAR'),(bottoms,'BULL')):
        found=False
        for ai in range(len(seq)):
            for bi in range(ai+1,len(seq)):
                i1,p1=seq[ai];i2,p2=seq[bi]
                if i2-i1>=8 and abs(p1-p2)<=tol:
                    neck=float(np.min(l[-look+i1:-look+i2+1])) if side=='BEAR' else float(np.max(h[-look+i1:-look+i2+1]))
                    name='Double Top' if side=='BEAR' else 'Double Bottom'
                    out.append(('Chart Pattern',side,f'{name} candidate; neckline {neck:.2f}; '+('broken' if (c[-1]<neck if side=='BEAR' else c[-1]>neck) else 'unconfirmed')))
                    found=True;break
            if found:break
    impulse=(c[-11]/c[-26]-1)*100 if n>=30 else 0
    consolidation=(np.max(h[-10:])-np.min(l[-10:]))/max(c[-10],1e-9)*100 if n>=30 else 999
    if impulse>7 and consolidation<max(4,abs(impulse)*.55):out.append(('Chart Pattern','BULL',f'Bull-flag candidate; impulse {impulse:.1f}%, consolidation {consolidation:.1f}%'))
    elif impulse<-7 and consolidation<max(4,abs(impulse)*.55):out.append(('Chart Pattern','BEAR',f'Bear-flag candidate; impulse {impulse:.1f}%, consolidation {consolidation:.1f}%'))
    # Harmonic / Elliott / H&S candidates are shown as evidence, never as trade votes.
    atr0=float(np.nanmean(tr[-14:])) if len(tr)>=14 else float(np.nanmean(tr))
    hm=harmonic_candidate(d,atr0) if atr0>0 else None
    if hm:out.append(('Harmonic',hm['direction'],f"{hm['name']} candidate; ratios {hm['ratios']}"))
    el=elliott_candidate(d,atr0) if atr0>0 else None
    if el:out.append(('Elliott Wave','BULL' if 'expected' in el.lower() or 'bounce' in el.lower() else 'BEAR',el))
    overlays=structure_overlay(d)
    for z in overlays['bos']:out.append(('BOS',z['side'],f"{z['label']} at {z['level']:.2f}"))
    for z in overlays['choch']:out.append(('CHOCH',z['side'],f"{z['label']} at {z['level']:.2f}"))
    for z in overlays['fvg']:out.append(('SMC / FVG',z['side'],f"{z['label']} {z['low']:.2f}-{z['high']:.2f}"))
    for z in overlays['order_blocks']:out.append(('SMC / Order Block',z['side'],f"{z['label']} {z['low']:.2f}-{z['high']:.2f}"))
    for z in overlays['liquidity_sweeps']:out.append(('Liquidity Sweep',z['side'],f"{z['label']} at {z['level']:.2f}"))
    for z in price_action(d).get('chart_patterns',[]):out.append(('Chart Pattern',z['side'],f"{z['name']} {z['status']}; neckline {z['neckline']}"))
    # Ported intelligence modules: harmonic, Elliott, Gann, volume profile, Fib, trendlines,
    # supply/demand, plus measured-move references are added to the per-symbol analysis payload.
    return out

def chart_payload(d):
    x=enrich(d).tail(CFG['chart_bars']); out=[]
    for ts,r in x.iterrows():
        out.append({'time':pd.Timestamp(ts).strftime('%Y-%m-%d'),'open':round(float(r.Open),2),'high':round(float(r.High),2),'low':round(float(r.Low),2),'close':round(float(r.Close),2),'volume':int(max(0,float(r.Volume))),'ema20':round(float(r.ema20),2),'ema50':round(float(r.ema50),2),'rsi':round(float(r.rsi),1),'macd':round(float(r.macd),4),'macd_signal':round(float(r.macd_signal),4),'macd_hist':round(float(r.macd_hist),4)})
    return out
# ================= END PORTED PRICE ACTION MODULES =================


def breadth_regime(histories):
    vals=[]
    for d in histories.values():
        if len(d)<60: continue
        c=d.Close.astype(float); e20=c.ewm(span=20,adjust=False).mean().iloc[-1]; e50=c.ewm(span=50,adjust=False).mean().iloc[-1]
        vals.append((float(c.iloc[-1])>e20, float(c.iloc[-1])>e50))
    if len(vals)<30: return 'UNKNOWN', {'valid_stocks':len(vals),'above_ema20_pct':None,'above_ema50_pct':None}
    p20=sum(x[0] for x in vals)/len(vals)*100; p50=sum(x[1] for x in vals)/len(vals)*100
    regime='BULLISH' if p20>=60 and p50>=55 else 'BEARISH' if p20<=40 and p50<=45 else 'SIDEWAYS'
    return regime, {'valid_stocks':len(vals),'above_ema20_pct':round(p20,1),'above_ema50_pct':round(p50,1),'method':'Universe breadth; not a fabricated NIFTY index'}

def main():
    start=time.time(); symbols=list(dict.fromkeys(CURATED)); rows=[]; errors=[]; histories={}
    # TejHQ free tier allows 5 requests / 10 seconds; sequential pacing avoids bursts.
    for n,sym in enumerate(symbols,1):
        try:
            d=eod_history(sym,years=2)  # orig: d=tejhq_history(sym,years=2)
            if d is None or len(d)<80: raise RuntimeError('Less than 80 valid daily OHLCV bars')
            latest=pd.Timestamp(d.index[-1]).date(); age=(now_ist().date()-latest).days
            if age>7: raise RuntimeError(f'STALE EOD data: last bar {latest}, {age} calendar days old')
            histories[sym]=d
        except Exception as e:
            errors.append({'symbol':sym,'error':f'{type(e).__name__}: {str(e)[:180]}'})
        if n%25==0: print(f'Fetched {n}/{len(symbols)} symbols; valid={len(histories)}; errors={len(errors)}')
    regime,breadth=breadth_regime(histories)
    # No F&O/OI source in free tier. OI is explicitly NO DATA and never fabricated.
    fo={}; benchmark=None  # orig
    nifty=yahoo_index('^NSEI')
    if len(nifty)>=60:
        _nr=market_regime(nifty)
        if _nr!='UNKNOWN':
            breadth['universe_breadth_regime']=regime; regime=_nr; benchmark=nifty
            breadth['method']='NIFTY 50 EMA20/50 (Yahoo ^NSEI); universe breadth shown separately'
    fo_asof=None; fo_msg='OI skipped (USE_NSE=0)'
    if USE_NSE: fo_asof,fo,fo_msg=nse_fo_bhav()
    fo_data=fo
    for sym,d in histories.items():
        try:
            row=build_row(sym,d,fo,regime,benchmark)
            if row:
                row['data_source']=('TejHQ free EOD OHLCV' if DATA_SOURCE=='tejhq' else 'Yahoo Finance daily EOD'); row['data_asof']=str(pd.Timestamp(d.index[-1]).date())
                row['data_age_calendar_days']=(now_ist().date()-pd.Timestamp(d.index[-1]).date()).days
                row['oi_status']='NO DATA'; row['oi']='NO DATA'; row['oi_pattern']='NO DATA — not used as a mandatory cash-stock filter'
                row['chart']=([] if DATA_SOURCE=='tejhq' else chart_payload(d))  # orig: row['chart']=[]  # Raw OHLCV candles are not embedded in the public GitHub Pages JSON; derived price-action levels remain available.
                pa=row.get('price_action') or {}
                row['price_action_summary']={'weekly_supply_demand':pa.get('weekly_supply_demand'),'monthly_supply_demand':pa.get('monthly_supply_demand'),'weekly_fibonacci':pa.get('weekly_fibonacci'),'monthly_fibonacci':pa.get('monthly_fibonacci'),'fibonacci':pa.get('fibonacci'),'fibonacci_extensions':pa.get('fibonacci_extensions'),'elliott_candidate':pa.get('elliott_candidate'),'gann_levels':pa.get('gann_levels'),'harmonic_candidate':pa.get('harmonic_candidate'),'chart_patterns':pa.get('chart_patterns')}
                rows.append(row)
        except Exception as e: errors.append({'symbol':sym,'error':f'analysis {type(e).__name__}: {str(e)[:160]}'})
    today_ist=now_ist().date(); ev_map={}; checked=set(); ctx_gainers=[]
    if USE_NSE and rows:
        try:
            ev_map,_g,checked=nse_extras([r['symbol'] for r in rows[:60]],today_ist); ctx_gainers=sorted(_g)[:30]
        except Exception as _e: errors.append({'symbol':'*','error':f'NSE events {type(_e).__name__}'})
    apply_event_gates(rows,ev_map,checked,today_ist)
    ctx_fii=fii_dii() if USE_NSE else None
    ctx_econ=economic_events(); ctx_news=google_news('India stock market Nifty Sensex',6); ctx_snews={}
    for _r in [r for r in rows if r['signal'] in ('BUY','WAIT')][:12]: ctx_snews[_r['symbol']]=google_news(f"{_r['symbol']} share NSE",3)
    ctx_corp={k:[f"{d:%d-%b} {t}" for d,t in v] for k,v in ev_map.items() if v}
    world=world_snapshot(); idx_rows=[w for w in world if w['symbol'] in ('^NSEI','^NSEBANK','^INDIAVIX')]; sectors=sector_snapshot()
    if os.getenv('PUBLISH_CONTEXT','1')!='1': ctx_fii=None; ctx_econ=[]; ctx_corp={}; ctx_news=[]; ctx_snews={}; ctx_gainers=[]  # safety valve if dashboard cannot render these
    rows.sort(key=lambda r:(r['signal']!='BUY',-r['score']))
    for _r in rows[CFG['chart_rows']:]: _r['chart']=[]  # keep JSON small: candles only for top rows
    asof=max([str(pd.Timestamp(d.index[-1]).date()) for d in histories.values()] or ['—'])
    updated=now_ist().strftime('%d %b %Y, %H:%M IST')
    payload={'updated':updated,'scan_asof':asof,'scanned':len(histories),'universe_count':len(symbols),'universe_source':f'Static curated NSE cash universe ({len(symbols)} symbols); not claimed as current F&O universe','data_source':('TejHQ free/keyless EOD OHLCV API; no Dhan, no Yahoo, no NSE scraping' if DATA_SOURCE=='tejhq' else 'Yahoo Finance daily EOD OHLCV (yfinance); no Dhan, no NSE scraping'),'chart_data_source':('Raw OHLCV candles withheld from public JSON under provider data-use restrictions; derived chart levels and pattern analysis retained' if DATA_SOURCE=='tejhq' else 'Yahoo Finance daily candles for top setup stocks'),'chart_history_count':sum(1 for _r in rows if _r.get('chart')),'chart_history_status':('NOT PUBLISHED — raw OHLCV is not redistributed in public repository' if DATA_SOURCE=='tejhq' else 'PUBLISHED — Yahoo daily candles for top setups'),'price_action_version':'v2.0-weekly-monthly-supply-demand-fib-elliott-gann-harmonic','market_regime':regime,'market_breadth':breadth,'demo':False,'config':CFG,'rows':rows,'errors':errors,'fo_bhavcopy_asof':(fo_asof.isoformat() if fo_asof else None),'fo_bhavcopy_status':(fo_msg if fo_data else 'NO DATA — NSE bhavcopy not reachable (OI optional for swing)'),'fo_bhavcopy_error':(None if fo_data else fo_msg),'mwpl_pct':{},'nse_volume_gainers':ctx_gainers,'fii_dii':ctx_fii,'economic_events':ctx_econ,'corporate_events':ctx_corp,'shareholding':{},'macro_news':ctx_news,'stock_news':ctx_snews,'market_context':[],'market_indices':idx_rows,'world_snapshot':world,'sector_indices':sectors,'sources':source_links(),'runtime_seconds':round(time.time()-start,1),'data_policy':('Derived signals and levels only; raw OHLCV candles are not published to public dashboard. Verify TejHQ terms and data freshness before live decisions.' if DATA_SOURCE=='tejhq' else 'Yahoo Finance data is free and may be delayed or wrong; verify prices in your broker before any decision.')}
    Path('data.json').write_text(json.dumps(payload,indent=2,default=str,ensure_ascii=False),encoding='utf-8')
    Path('EOD_Swing_Report_LATEST.json').write_text(json.dumps(payload,indent=2,default=str,ensure_ascii=False),encoding='utf-8')
    print(f"EOD scan complete: {len(histories)}/{len(symbols)} valid histories; {len(rows)} setups; breadth regime={regime}; OI=NO DATA; runtime={payload['runtime_seconds']}s")
    print('Updated data.json and EOD_Swing_Report_LATEST.json')

if __name__=='__main__':main()
