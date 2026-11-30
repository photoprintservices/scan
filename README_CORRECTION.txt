INDIA EOD SWING SCANNER — CORRECTION PACKAGE

This is a repair overlay for the currently deployed repository:
https://github.com/photoprintservices/scan

FILES TO UPLOAD TO REPOSITORY ROOT:
- patch_scanner.py
- requirements_swing_scanner.txt
- .github/workflows/eod-swing-scan.yml (replace the currently active EOD workflow file)

WHAT IT FIXES:
1. pandas monthly resample alias M -> ME (the observed Invalid frequency: M error).
2. Stocks with no exact breakout/pullback trigger are retained as WAIT rows instead of disappearing from the dashboard. No entry/SL/target is invented.
3. Dashboard title/source/holding-period labels are synchronized to the EOD engine.
4. Workflow compiles the scanner, runs it, validates the generated JSON, and refuses to publish if no rows were produced.
5. Commit is restricted to the scanner, dashboard and two generated report files; it does not delete unrelated repository files.

IMPORTANT:
- The workflow is a correction overlay; it patches the existing Python file in-place during Actions.
- It does not invent OI. OI remains NO DATA on the free OHLCV tier.
- This does not make Elliott/Gann/harmonic heuristics predictive; those remain candidate annotations.
- Do not enable a second workflow that runs the old scan.py at the same time.
- After uploading, disable/delete the previous competing workflow and run this workflow manually once.
