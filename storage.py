import datetime
import json
import os
import tempfile
import time
import traceback

READ_RETRIES = 15
READ_RETRY_DELAY_SEC = 0.3

DAYS = ['월', '화', '수', '목', '금', '토', '일']

APP_DIR = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'ClassAlarmWidget')
SCHEDULE_PATH = os.path.join(APP_DIR, 'schedule.json')
SETTINGS_PATH = os.path.join(APP_DIR, 'settings.json')
DEBUG_LOG_PATH = os.path.join(APP_DIR, 'debug.log')

DEFAULT_SETTINGS = {
    'pos_x': None,
    'pos_y': None,
    'font_family': '맑은 고딕',
    'font_size': 11,
    'bg_color': '#1e1e2e',
    'fg_color': '#cdd6f4',
}


def ensure_dir():
    os.makedirs(APP_DIR, exist_ok=True)


def _log(msg):
    try:
        ensure_dir()
        ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        with open(DEBUG_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(f"[{ts}] pid={os.getpid()} {msg}\n")
    except Exception:
        pass


def _counts(data):
    return {d: len(data.get(d, [])) for d in DAYS}


def load_schedule():
    ensure_dir()
    if not os.path.exists(SCHEDULE_PATH):
        _log("LOAD: schedule.json missing -> returning empty defaults")
        return {d: [] for d in DAYS}

    # Antivirus / OneDrive sync / search indexers can briefly hold an
    # exclusive handle on a file right after it changes, which shows up here
    # as a transient OSError (sharing violation) or a torn read. Retry a few
    # times before ever falling back to "no data" so a fresh launch never
    # loses a class's schedule to a race it didn't cause.
    last_error = None
    for attempt in range(1, READ_RETRIES + 1):
        try:
            with open(SCHEDULE_PATH, 'r', encoding='utf-8') as f:
                raw = f.read()
            data = json.loads(raw)
        except (json.JSONDecodeError, OSError) as e:
            last_error = e
            _log(f"LOAD: attempt {attempt}/{READ_RETRIES} failed ({e!r}), retrying")
            time.sleep(READ_RETRY_DELAY_SEC)
            continue
        for d in DAYS:
            data.setdefault(d, [])
        _log(f"LOAD: ok (attempt {attempt}) counts={_counts(data)}")
        return data

    _log(f"LOAD: FAILED after {READ_RETRIES} attempts ({last_error!r}) -> returning empty defaults\n"
         f"{traceback.format_exc()}")
    return {d: [] for d in DAYS}


def save_schedule(data):
    ensure_dir()
    _log(f"SAVE: requested counts={_counts(data)}")
    # write atomically: temp file + replace, so a crash mid-write can never
    # leave schedule.json truncated/corrupted (which load_schedule would
    # otherwise silently treat as "no data").
    fd, tmp_path = tempfile.mkstemp(dir=APP_DIR, prefix='schedule_', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        for attempt in range(1, READ_RETRIES + 1):
            try:
                os.replace(tmp_path, SCHEDULE_PATH)
                break
            except OSError as e:
                if attempt == READ_RETRIES:
                    raise
                _log(f"SAVE: replace attempt {attempt}/{READ_RETRIES} failed ({e!r}), retrying")
                time.sleep(READ_RETRY_DELAY_SEC)
        _log("SAVE: ok")
    except Exception:
        _log(f"SAVE: FAILED\n{traceback.format_exc()}")
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def load_settings():
    ensure_dir()
    if not os.path.exists(SETTINGS_PATH):
        return dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_SETTINGS)
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data)
    return merged


def save_settings(data):
    ensure_dir()
    with open(SETTINGS_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
