#!/usr/bin/env python3
"""
TrackMapper local web service - entry point.

Starts the FastAPI application (app/main.py) which serves

- the web frontend (web/index.html) at http://localhost:8000/
- the REST API at http://localhost:8000/api/...

The password for the encrypted settings file (trackmapper.conf) can be
given with --password or the TRACKMAPPER_PASS environment variable;
by default "empty password" is used, same as the desktop GUI.

Examples:
  python3 server.py
  python3 server.py --port 8080
  TRACKMAPPER_PASS=secret python3 server.py --host 0.0.0.0
"""

import argparse
import os
import sys

# make sure the repo root is on sys.path, so the core modules
# (ImportSchweizmobil, PrepareMap, encryption) can be imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(
        description="TrackMapper local web service")
    parser.add_argument("--host", default="127.0.0.1",
                        help="interface to bind (default: 127.0.0.1, "
                             "localhost only)")
    parser.add_argument("--port", type=int, default=8000,
                        help="TCP port to bind (default: 8000)")
    parser.add_argument("--password", default=None,
                        help="password for the encrypted settings file "
                             "(trackmapper.conf)")
    args = parser.parse_args()

    if args.password:
        os.environ["TRACKMAPPER_PASS"] = args.password

    import uvicorn
    from app.main import app
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
