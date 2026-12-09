# Agent guide

- `app.py` contains CSV parsing, FFT/envelope analysis, GAF generation, sample signals, and the `http.server` API/static server.
- `static/` contains the single-page offline UI; keep it dependency-free.
- `tests/` uses Python's standard `unittest` framework.
- Run with `python3 app.py`; run checks with `python3 -m unittest discover -s tests`.
- Keep numerical methods documented in code and preserve offline operation. Use standard-library-only backend code and readable vanilla JS.
