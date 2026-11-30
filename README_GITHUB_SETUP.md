# India EOD Swing Intelligence — GitHub Actions package

## Included
- `India_EOD_Swing_Intelligence_FINAL.py` — Python scanner
- `requirements_swing_scanner.txt` — dependencies
- `.github/workflows/eod-swing-scan.yml` — weekday automation + manual trigger

## Install into the EXISTING repository
1. Extract this ZIP.
2. Copy its contents into the root of your existing GitHub repository. Keep all existing website files; do not delete or overwrite `index.html`.
3. Ensure the workflow path is exactly `.github/workflows/eod-swing-scan.yml`.
4. In GitHub: **Settings → Actions → General → Workflow permissions → Read and write permissions**.
5. Open **Actions → India EOD Swing Scanner → Run workflow** for the first test.
6. Inspect the run log and verify that `data.json` and `EOD_Swing_Report_LATEST.json` were committed.

## Schedule
- 09:15 IST (03:45 UTC), weekdays
- 10:30 IST (05:00 UTC), weekdays retry

GitHub scheduled runs can be delayed. The report uses actual EOD dates and must not be represented as live data.

## Data limitations
- Price history: TejHQ keyless EOD OHLCV API.
- No Dhan credentials, NSE website scraping, or Yahoo Finance fallback.
- The selected free data tier does not provide the required F&O OI feed. OI/PCR/Futures positioning remain `NO DATA`; no OI is inferred. OI is optional for cash-stock swing setups.
- This code's universe is the 152 curated NSE cash stocks in the script, not the previous 221-symbol list and not a current F&O universe.
- Raw OHLCV candles are not published in the generated JSON; only derived analytics are intended for the public dashboard. Review current provider terms before use.
- Elliott, Gann, harmonic and other pattern outputs are heuristic candidates, not guaranteed signals.
- A `CONFIRMED BUY` label is a rule-based research classification, not a profit guarantee.

## Existing dashboard compatibility
This package does not overwrite the existing website interface. The scanner writes `data.json` and `EOD_Swing_Report_LATEST.json`. The old dashboard's expected JSON schema has not been inspected in this package build, so compatibility must be checked before relying on the display. If schemas differ, an adapter is needed.

## Validation status
- Python syntax compilation: PASS.
- Live TejHQ API connectivity: NOT VERIFIED here.
- End-to-end GitHub Actions run: NOT YET RUN.
- Existing dashboard schema compatibility: NOT VERIFIED.
