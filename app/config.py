"""
config.py handles the TrackMapper settings for the web service:

- locates the settings folder and the data folder (platform dependent)
- loads and saves the encrypted trackmapper.conf (using encryption.py)
- creates the data folder structure (cache, GeoJSON, html)

The password for the encrypted settings file is resolved in this order:
1. explicit argument
2. TRACKMAPPER_PASS environment variable
3. "default" (same as the desktop GUI's empty-password default)
"""

import os
import sys
from os.path import isfile, expanduser

import encryption as en

debug = 1

CONF_NAME = 'trackmapper.conf'


def platform_folders():
    """
    Returns (SettingsFolder, DataFolder).
    SettingsFolder is not user-configurable,
    DataFolder is user-configurable.
    """
    if sys.platform == "win32":
        # on Windows
        SettingsFolder = expanduser('~').replace("\\", "/") + "/AppData/Local/TrackMapper/"
        DataFolder = expanduser('~').replace("\\", "/") + '/Documents/TrackMapper/'
    else:
        # unix assumed
        SettingsFolder = expanduser('~') + "/.TrackMapper/"
        DataFolder = expanduser('~') + "/TrackMapper/"
    return SettingsFolder, DataFolder


def conf_path():
    SettingsFolder, _ = platform_folders()
    return SettingsFolder + CONF_NAME


def resolve_password(explicit=None):
    if explicit:
        return explicit
    env = os.environ.get("TRACKMAPPER_PASS")
    if env:
        return env
    return "default"


def default_settings():
    _, DataFolder = platform_folders()
    return {
        "sm_username": "",
        "sm_password": "",
        "data_path": DataFolder
    }


def load_settings(explicit=None):
    """
    Loads the settings from the encrypted conf file.
    If no conf file exists, one is created with default settings.
    Raises RuntimeError if the conf file exists but cannot be decrypted.
    """
    pw = resolve_password(explicit)
    SettingsFolder, _ = platform_folders()
    os.makedirs(SettingsFolder, exist_ok=True)

    if isfile(conf_path()):
        s = en.rd_dec_dict(pw, conf_path())
        if not s:
            raise RuntimeError(
                f"failed to decrypt {conf_path()} - wrong password?")
        # make sure the required keys exist
        d = default_settings()
        for key in d:
            s.setdefault(key, d[key])
        return s

    s = default_settings()
    save_settings(s, explicit)
    return s


def save_settings(settings, explicit=None):
    pw = resolve_password(explicit)
    SettingsFolder, _ = platform_folders()
    os.makedirs(SettingsFolder, exist_ok=True)
    en.wr_enc_dict(pw, conf_path(), settings)


def ensure_dirs(settings):
    """
    Creates the data folder structure, assuming write permissions.
    data_path is expected to end with a '/'.
    """
    dp = settings['data_path']
    if not dp.endswith('/'):
        dp += '/'
        settings['data_path'] = dp
    for sub in ['', 'cache', 'cache/schweizmobil.ch/', 'GeoJSON', 'html']:
        os.makedirs(dp + sub, exist_ok=True)


if __name__ == "__main__":
    s = load_settings()
    print("settings folder:", platform_folders()[0])
    print("data path:", s['data_path'])
    ensure_dirs(s)
    print("data folder structure ensured")
