"""Start the local server and open the browser.  python run.py [--port 8765] [--no-browser]"""
from __future__ import annotations

import argparse
import threading
import webbrowser

import uvicorn


def main() -> None:
    ap = argparse.ArgumentParser(description="Infor ERP Assessment 360")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.port}"
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"  Infor ERP Assessment 360 running at {url}  (Ctrl+C to stop)")
    uvicorn.run("app.main:app", host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
