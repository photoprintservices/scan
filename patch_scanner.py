#!/usr/bin/env python3
"""Idempotent repair for the currently deployed India EOD Swing scanner."""
from pathlib import Path

p = Path('India_EOD_Swing_Intelligence_FINAL.py')
if not p.exists():
    raise SystemExit('ERROR: India_EOD_Swing_Intelligence_FINAL.py not found in repository root')
s = p.read_text(encoding='utf-8')

# Pandas 2.x removed the old month-end alias 'M'; 'ME' is the supported alias.
if "d.resample('M')" in s:
    s = s.replace("d.resample('M')", "d.resample('ME')")
elif "d.resample('ME')" not in s:
    raise SystemExit("ERROR: Could not locate monthly resample expression; refusing an unsafe edit")

# Do not silently drop every stock when no exact breakout/pullback trigger exists.
old = """def build_row(sym,d,fo,regime,benchmark=None):
    x=enrich(d); s=signal_at(x,len(x)-1)
    if s is None:return None
    patterns=pa_evidence(x); pa=price_action(x); pa.update(structure_overlay(x))
"""
new = """def build_row(sym,d,fo,regime,benchmark=None):
    x=enrich(d); s=signal_at(x,len(x)-1)
    patterns=pa_evidence(x); pa=price_action(x); pa.update(structure_overlay(x))
    if s is None:
        # Keep the stock visible as WAIT, with a clear reason; never fabricate an entry.
        last=x.iloc[-1]
        return {
            'symbol':sym,'signal':'WAIT','setup':'No qualifying EOD trigger',
            'entry':None,'sl':None,'target':None,'target1':None,'target2':None,
            'rsi':round(float(last.rsi),1) if pd.notna(last.rsi) else None,
            'vol_x':round(float(last.vol_x),2) if pd.notna(last.vol_x) else None,
            'backtest':{'n':0,'win':None,'avg_r':None,'net_r':0,'entry_model':'NEXT_SESSION_OPEN'},
            'replay':{'target':None,'stop':None,'open':None},
            'risk':{'verdict':'WAIT','reasons':['No qualifying breakout/pullback/breakdown trigger on latest completed daily candle'],'qty':0,'rr':None,'max_loss':0,'capital_used':0},
            'market_regime':regime,'score':0,'confidence_score':0,
            'score_type':'Technical confluence score; not a probability',
            'reason':'No qualifying breakout/pullback trigger on the latest completed daily candle; wait for a valid setup.',
            'bar':str(pd.Timestamp(x.index[-1]).date()),'holding_sessions':CFG['holding_sessions'],
            'sector':SYMBOL_SECTOR.get(sym,'Others / Unclassified'),'quant':quant_metrics(x,benchmark),
            'time_exit':f\"Close after maximum {CFG['holding_sessions']} trading sessions if neither SL nor target hits\",
            'oi':None,'oi_pattern':'NO DATA','oi_status':'NO DATA',
            'strategy_results':[],'pattern_candidates':patterns,'price_action':pa,'chart':None
        }
"""
if old in s:
    s = s.replace(old, new)
elif "No qualifying EOD trigger" not in s:
    raise SystemExit('ERROR: build_row block did not match expected deployed version; refusing unsafe edit')

# Mark report metadata as the repaired version.
s = s.replace("'version':'2.0.0'", "'version':'2.0.1'")
s = s.replace("'price_action_version':'v2.0-weekly-monthly-supply-demand-fib-elliott-gann-harmonic'", "'price_action_version':'v2.0.1-weekly-monthly-supply-demand-fib-elliott-gann-harmonic'")
p.write_text(s, encoding='utf-8')

# Keep the existing dashboard UI, correct stale labels and data-source claims.
html = Path('index.html')
if html.exists():
    h = html.read_text(encoding='utf-8')
    h = h.replace('India EOD Swing Intelligence v1.3', 'India EOD Swing Intelligence v2.0.1')
    h = h.replace('Loading latest Yahoo Finance scan…', 'Loading latest EOD swing scan…')
    h = h.replace('interactive Yahoo Finance technical charts', 'interactive EOD technical charts')
    h = h.replace('Scanner uses daily Yahoo Finance OHLCV;', 'Scanner uses daily TejHQ EOD OHLCV;')
    h = h.replace('Holding horizon is 1–3 trading sessions.', 'Holding horizon is 2–10 trading sessions.')
    html.write_text(h, encoding='utf-8')

print('PATCH_OK: monthly resample alias fixed; non-trigger stocks retained as WAIT; dashboard labels synchronized.')
