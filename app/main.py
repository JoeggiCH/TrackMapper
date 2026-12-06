"""
main.py - the TrackMapper web service (FastAPI).

The service exposes a small REST API plus the static web frontend
in the "web" folder. It reuses the core modules:

- ImportSchweizmobil: fetches and filters tracks from schweizmobil.ch
- PrepareMap: renders map.html (kept for the Publish pipeline)
- encryption: access to the encrypted trackmapper.conf

Run with: python3 server.py [--host ...] [--port ...]

Joerg Kummer, Dec 2026
"""

import json
import os
import threading
from collections import deque
from datetime import datetime
from os.path import isfile
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

import ImportSchweizmobil as IS
import PrepareMap as PM
import encryption as en
from app import config as cfg

debug = 1

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --------------------------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------------------------

SETTINGS = cfg.load_settings()
cfg.ensure_dirs(SETTINGS)

FILTER_KEY = "filter"   # optional "filter" dict stored inside trackmapper.conf

# --------------------------------------------------------------------------------------------
# filter model (field names match the keys of ImportSchweizmobil.Filter)
# --------------------------------------------------------------------------------------------


class FilterModel(BaseModel):
    hike: bool = True
    bike: bool = True
    MinDuration: float = 0.0
    MaxDuration: float = 1000.0
    MinLength: float = 0.0
    MaxLength: float = 500.0
    MinUp: float = 0.0
    MaxUp: float = 5000.0
    Nincludes: str = ""
    Nexcludes: str = ""
    MinLon: float = 5.7
    MaxLon: float = 10.8
    MinLat: float = 45.7
    MaxLat: float = 48.0
    MinMdate: str = "01/01/1970"
    MaxMdate: str = "01/01/2050"
    MinUdate: str = "01/01/1970"
    MaxUdate: str = "01/01/2050"
    id: str = ""

    @field_validator("MinMdate", "MaxMdate", "MinUdate", "MaxUdate")
    @classmethod
    def check_dates(cls, v):
        try:
            datetime.strptime(v, '%d/%m/%Y')
        except ValueError:
            raise ValueError(f"invalid date '{v}', expected format dd/mm/yyyy")
        return v


class SettingsModel(BaseModel):
    sm_username: Optional[str] = None
    sm_password: Optional[str] = None   # None or empty = keep existing
    data_path: Optional[str] = None


class FetchModel(BaseModel):
    opo: int = Field(default=2, ge=0, le=2)   # 0 bbox, 1 vias, 2 detailed


# --------------------------------------------------------------------------------------------
# job state (one fetch job at a time)
# --------------------------------------------------------------------------------------------


class JobState:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.stage = "idle"
        self.progress = 0.0
        self.message = ""
        self.last_error = None
        self.log = deque(maxlen=500)


job = JobState()


def log_line(msg):
    job.log.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def progress_cb(done, total, msg):
    if total > 0:
        job.progress = round(100.0 * done / total, 1)
    if msg:
        job.message = msg
        log_line(msg)


# --------------------------------------------------------------------------------------------
# glue to the core modules (same mechanism the desktop GUI uses)
# --------------------------------------------------------------------------------------------


def setup_modules():
    """
    Push the settings into the core modules' globals,
    exactly like DoSettings() in TrackMapper.pyw does.
    """
    IS.outfp = SETTINGS['data_path']
    IS.creds = json.dumps({
        "username": SETTINGS['sm_username'],
        "password": SETTINGS['sm_password']
    })
    IS.debug = 1
    if IS.opo not in (0, 1, 2):
        IS.opo = 2

    PM.infile = SETTINGS['data_path'] + 'GeoJSON/schweizmobil.GeoJSON'
    PM.outfile = SETTINGS['data_path'] + 'html/map.html'
    PM.debug = 1


def load_filter_from_settings():
    f = SETTINGS.get(FILTER_KEY)
    if isinstance(f, dict):
        try:
            FilterModel(**f)      # validate
            IS.Filter.update(f)
        except Exception as e:
            log_line(f"stored filter invalid, using defaults ({e})")


def save_filter_to_settings():
    SETTINGS[FILTER_KEY] = dict(IS.Filter)
    cfg.save_settings(SETTINGS)


setup_modules()
load_filter_from_settings()

# --------------------------------------------------------------------------------------------
# background job
# --------------------------------------------------------------------------------------------


def run_job():
    summary = ""
    try:
        job.stage = "importing"
        job.message = "connecting to schweizmobil.ch"
        result = IS.Import_Schweizmobil(progress_cb=progress_cb)
        if result:
            if result.get("warning"):
                log_line(f"WARNING: {result['warning']}")
            if not result.get("ok", True):
                raise RuntimeError(result.get("error") or "import failed")
            parts = [f"included {result.get('included', 0)} "
                     f"of {result.get('total', 0)} tracks"]
            if result.get('filtered_out'):
                parts.append(f"{result['filtered_out']} filtered out")
            if result.get('no_data'):
                parts.append(f"{result['no_data']} without usable data")
            summary = "; ".join(parts)
            job.message = summary
            log_line(summary)
        job.stage = "rendering"
        job.message = "preparing map.html"
        PM.Prepare_Map()
        job.stage = "done"
        job.message = (summary + " (map.html updated)"
                       if summary else "done (map.html updated)")
    except Exception as e:
        job.last_error = str(e)
        job.stage = "error"
        job.message = f"error: {e}"
        log_line(f"ERROR: {e}")
    finally:
        job.running = False


# --------------------------------------------------------------------------------------------
# REST API
# --------------------------------------------------------------------------------------------

app = FastAPI(title="TrackMapper",
              description="Local service to fetch, filter and map "
                          "schweizmobil.ch tracks")


@app.get("/api/settings")
def get_settings():
    return {
        "sm_username": SETTINGS['sm_username'],
        "data_path": SETTINGS['data_path'],
        "has_credentials": bool(SETTINGS['sm_username'] and
                                SETTINGS['sm_password']),
        # sm_password is never returned to the client
    }


@app.put("/api/settings")
def put_settings(s: SettingsModel):
    if s.data_path:
        SETTINGS['data_path'] = s.data_path
    if s.sm_username is not None:
        SETTINGS['sm_username'] = s.sm_username
    if s.sm_password:   # empty string or None = keep the existing password
        SETTINGS['sm_password'] = s.sm_password
    cfg.save_settings(SETTINGS)
    cfg.ensure_dirs(SETTINGS)
    setup_modules()
    return {"ok": True}


@app.get("/api/filter")
def get_filter():
    return dict(IS.Filter)


@app.put("/api/filter")
def put_filter(f: FilterModel):
    IS.Filter.update(f.model_dump())
    save_filter_to_settings()
    return dict(IS.Filter)


@app.post("/api/fetch")
def start_fetch(params: FetchModel = None):
    if not (SETTINGS.get('sm_username') and SETTINGS.get('sm_password')):
        raise HTTPException(status_code=400,
                            detail="no schweizmobil.ch credentials configured "
                                   "- please set them in the Settings panel")
    with job.lock:
        if job.running:
            raise HTTPException(status_code=409,
                                detail="a fetch job is already running")
        job.running = True
    job.progress = 0.0
    job.last_error = None
    job.stage = "starting"
    job.message = "starting"
    if params:
        IS.opo = params.opo
    log_line(f"fetch started (opo={IS.opo})")
    threading.Thread(target=run_job, daemon=True).start()
    return {"started": True, "opo": IS.opo}


@app.get("/api/status")
def get_status():
    geojson = SETTINGS['data_path'] + 'GeoJSON/schweizmobil.GeoJSON'
    return {
        "running": job.running,
        "stage": job.stage,
        "progress": job.progress,
        "message": job.message,
        "last_error": job.last_error,
        "geojson_available": isfile(geojson),
        "geojson_mtime": os.path.getmtime(geojson) if isfile(geojson) else None
    }


@app.get("/api/log")
def get_log():
    return {"lines": list(job.log)}


@app.get("/api/tracks.geojson")
def get_tracks():
    geojson = SETTINGS['data_path'] + 'GeoJSON/schweizmobil.GeoJSON'
    if not isfile(geojson):
        raise HTTPException(status_code=404,
                            detail="no GeoJSON yet - fetch data first")
    return FileResponse(geojson, media_type="application/geo+json",
                        headers={"Cache-Control": "no-cache"})


# --------------------------------------------------------------------------------------------
# static web frontend - mounted last so /api/* takes precedence
# --------------------------------------------------------------------------------------------

webdir = os.path.join(REPO_ROOT, "web")
app.mount("/", StaticFiles(directory=webdir, html=True), name="web")
