INDIA EOD SWING INTELLIGENCE — CORRECTED ORIGINAL ENGINE

Files in this package:
- India_EOD_Swing_Intelligence_FINAL.py : repaired TejHQ-based engine with original price-action analysis modules retained.
- requirements_swing_scanner.txt       : dependencies expected by workflow.
- .github/workflows/eod-swing-scan.yml : scheduled + manual GitHub Actions workflow.

Install in the ROOT of photoprintservices/scan. Keep index.html and other existing dashboard files.

Important corrections:
- Monthly resampling uses pandas-compatible 'ME' rather than deprecated/invalid 'M'.
- Keeps 2–10 trading-session holding horizon.
- Keeps the weekly/monthly supply-demand, weekly/monthly Fibonacci, harmonic patterns (Gartley/Bat/Butterfly/Crab), Elliott candidate, Gann levels, volume profile, trendlines, BOS/CHOCH, FVG, order blocks, liquidity sweeps, candlestick and chart-pattern modules from the existing v2 engine.
- OI remains NO DATA on TejHQ free/keyless tier; it is not fabricated and is not a mandatory cash-equity filter.
- Does not scrape NSE, Screener or use Dhan credentials.
- Does not publish raw OHLCV candles in public GitHub JSON; chart-history candles therefore remain unavailable in the public dashboard unless a permitted private/licensed chart-data arrangement is used. Derived levels and patterns remain in price_action_summary.
- Workflow refuses to publish if zero valid histories are returned and validates both JSON outputs before commit.

This is not a claim that a live GitHub run has been tested. After replacing the existing FINAL.py and workflow, run Actions manually and inspect the logs and JSON. Do not treat a BUY as a guaranteed result.
