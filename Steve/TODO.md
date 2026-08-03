# Steve AI Assistant - Bug Fix & Real-Time Demo Plan

## ✅ Approved Plan (Full GUI launch)

### 1. Fix Remaining Code Bugs

- [x] Fix plugin system package shadowing (`assistant/plugins.py` vs `assistant/plugins/`)
- [x] Fix `gui/app.py`: add missing `plugin_manager` import; fix invalid canvas `corner_radius` option
- [x] Fix `commands.py`: add missing `Path` import
- [x] Fix `ai.py`: add missing `_process_anthropic_stream` method
- [x] Fix `test_all_modules.py`: enum-vs-string comparison bugs
- [x] Fix `listen.py`: graceful fallback when microphone / PyAudio is unavailable
- [x] Fix `system_monitor.py`: fast `netsh`-based WiFi status (avoids slow PowerShell calls)

### 2. Fix Intent Parsing Order in `assistant/commands.py`

- [x] Reorder `OPEN_FOLDER` / `OPEN_WEBSITE` before `OPEN_APP` so specific commands route correctly
- [x] Tighten `OPEN_WEBSITE` regex (require dotted domain / explicit "website" keyword)
- [x] Move `SEARCH_YOUTUBE` before `SEARCH_GOOGLE`
- [x] Add standalone `\bshutdown\b` / `\brestart\b` patterns
- [x] Refine `CALCULATE` pattern so "ask what is python" routes to `ASK_AI`

### 3. Fix Test Harness Reporting (`test_all_modules.py`)

- [x] Make `print_result()` update summary counters so totals/pass-rate are accurate
- [x] Fix `plugins.py` file-path check to the canonical `assistant/plugins/__init__.py`

### 4. Quiet Console Log Noise (`config.py`)

- [x] Set noisy third-party loggers (`comtypes`, `urllib3`, `requests`) to `WARNING`

### 5. Verify & Run

- [x] Re-run `test_all_modules.py` under UTF-8 mode (chcp 65001) to confirm all checks pass with accurate totals
  - ✅ **97/97 tests passed (100% pass rate, 0 failed, 0 errors)** on Python 3.13.14
  - Note: run with `$env:PYTHONIOENCODING="utf-8"` to avoid cp1252 console encoding errors
- [ ] Launch Steve GUI (real-time experience)
