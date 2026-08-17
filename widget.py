import datetime
import os
import tkinter as tk

import winsound

import storage
from settings_window import SettingsWindow
from tray_icon import TrayIcon

DAY_NAMES = ['월', '화', '수', '목', '금', '토', '일']

WIDTH, HEIGHT = 260, 110

FG_CLOSE = '#f38ba8'
NOTIFY_BG = '#f9e2af'
NOTIFY_FG = '#1e1e2e'


def _clamp(v):
    return max(0, min(255, int(round(v))))


def _hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)


def _luminance(hex_color):
    r, g, b = _hex_to_rgb(hex_color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def shade(hex_color, amount):
    """amount > 0 lightens toward white, amount < 0 darkens toward black."""
    r, g, b = _hex_to_rgb(hex_color)

    def adjust(c):
        if amount >= 0:
            return _clamp(c + (255 - c) * amount)
        return _clamp(c + c * amount)

    return f'#{adjust(r):02x}{adjust(g):02x}{adjust(b):02x}'


class ClassWidget(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("수업 시간 알리미")
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        try:
            self.attributes('-alpha', 0.96)
        except tk.TclError:
            pass

        storage._log("WIDGET: starting")
        self.settings = storage.load_settings()
        self.schedule = storage.load_schedule()
        self.notified_periods = set()
        self._drag_offset = (0, 0)
        self._settings_win = None

        self._load_theme_from_settings()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_ui()
        self._restore_position()

        self.tray = TrayIcon(
            on_open_settings=lambda: self.after(0, self.open_settings),
            on_show_widget=lambda: self.after(0, self._show_and_lift),
            on_reload=lambda: self.after(0, self.reload_from_disk),
            on_quit=lambda: self.after(0, self.on_close),
        )
        self.tray.start()

        self._tick()

    def _show_and_lift(self):
        self.deiconify()
        self.lift()

    def reload_from_disk(self):
        """Manually re-read the schedule file from disk. Exists as a one-click
        fallback for when the automatic load at startup ends up empty/stale
        (seen with antivirus briefly locking a just-saved file) — no need to
        fully quit and relaunch the app just to pick up saved data."""
        storage._log("WIDGET: manual reload requested")
        self.schedule = storage.load_schedule()
        self.notified_periods.clear()
        self._update_status()

    # ---------- theme ----------

    def _load_theme_from_settings(self):
        self.font_family = self.settings.get('font_family') or '맑은 고딕'
        self.font_size = self.settings.get('font_size') or 11
        self.bg_color = self.settings.get('bg_color') or '#1e1e2e'
        self.fg_color = self.settings.get('fg_color') or '#cdd6f4'

        is_dark = _luminance(self.bg_color) < 128
        self.header_bg = shade(self.bg_color, 0.12 if is_dark else -0.12)
        self.sub_color = shade(self.fg_color, -0.2)
        self.status_on = '#a6e3a1' if is_dark else '#2f7d32'
        self.status_break = '#f9e2af' if is_dark else '#8a6d00'
        self.status_off = self.sub_color

        self.title_font = (self.font_family, max(8, self.font_size - 2), 'bold')
        self.icon_font = (self.font_family, self.font_size + 1)
        self.status_font = (self.font_family, self.font_size + 1, 'bold')
        self.sub_font = (self.font_family, max(7, self.font_size - 2))
        self.clock_font = (self.font_family, max(6, self.font_size - 3))

    def apply_appearance(self, new_settings):
        """Re-theme the already-built widget in place (no restart needed)."""
        self.settings = new_settings
        self._load_theme_from_settings()

        self.configure(bg=self.bg_color)
        self.header.configure(bg=self.header_bg)
        self.body.configure(bg=self.bg_color)
        self.title_lbl.configure(bg=self.header_bg, fg=self.fg_color, font=self.title_font)
        self.btn_close.configure(bg=self.header_bg, font=self.icon_font)
        self.btn_settings.configure(bg=self.header_bg, fg=self.fg_color, font=self.icon_font)
        self.btn_reload.configure(bg=self.header_bg, fg=self.fg_color, font=self.icon_font)
        self.sub_label.configure(bg=self.bg_color, fg=self.sub_color, font=self.sub_font)
        self.clock_label.configure(bg=self.bg_color, fg=self.sub_color, font=self.clock_font)
        self.status_label.configure(bg=self.bg_color, font=self.status_font)
        self._update_status()

    # ---------- UI construction ----------

    def _build_ui(self):
        self.header = header = tk.Frame(self, bg=self.header_bg)
        header.pack(fill='x')

        self.title_lbl = title_lbl = tk.Label(
            header, text="\U0001F550 수업 알리미", bg=self.header_bg, fg=self.fg_color,
            font=self.title_font, anchor='w'
        )
        title_lbl.pack(side='left', padx=(8, 0), pady=4)

        self.btn_close = tk.Label(
            header, text="✕", bg=self.header_bg, fg=FG_CLOSE,
            font=self.icon_font, cursor='hand2'
        )
        self.btn_close.pack(side='right', padx=(2, 6))
        self.btn_close.bind('<Button-1>', lambda e: self.on_close())

        self.btn_settings = tk.Label(
            header, text="⚙", bg=self.header_bg, fg=self.fg_color,
            font=self.icon_font, cursor='hand2'
        )
        self.btn_settings.pack(side='right', padx=(4, 2))
        self.btn_settings.bind('<Button-1>', lambda e: self.open_settings())

        self.btn_reload = tk.Label(
            header, text="⟳", bg=self.header_bg, fg=self.fg_color,
            font=self.icon_font, cursor='hand2'
        )
        self.btn_reload.pack(side='right', padx=(4, 2))
        self.btn_reload.bind('<Button-1>', lambda e: self.reload_from_disk())

        self.body = body = tk.Frame(self, bg=self.bg_color)
        body.pack(fill='both', expand=True)

        self.status_label = tk.Label(
            body, text="불러오는 중...", bg=self.bg_color, fg=self.status_on,
            font=self.status_font, wraplength=WIDTH - 20, justify='left'
        )
        self.status_label.pack(padx=10, pady=(8, 2), anchor='w')

        self.sub_label = tk.Label(
            body, text="", bg=self.bg_color, fg=self.sub_color,
            font=self.sub_font, wraplength=WIDTH - 20, justify='left'
        )
        self.sub_label.pack(padx=10, pady=(0, 4), anchor='w')

        self.clock_label = tk.Label(
            body, text="", bg=self.bg_color, fg=self.sub_color, font=self.clock_font
        )
        self.clock_label.pack(padx=10, pady=(0, 6), anchor='w')

        self.configure(bg=self.bg_color)

        # Dragging: bind on every non-button surface so the whole widget is movable.
        for w in (self, header, title_lbl, body, self.status_label, self.sub_label, self.clock_label):
            w.bind('<ButtonPress-1>', self._start_drag)
            w.bind('<B1-Motion>', self._do_drag)
            w.bind('<ButtonRelease-1>', self._end_drag)

    # ---------- dragging ----------

    def _start_drag(self, event):
        self._drag_offset = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _do_drag(self, event):
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.geometry(f"+{x}+{y}")

    def _end_drag(self, event):
        self.settings['pos_x'] = self.winfo_x()
        self.settings['pos_y'] = self.winfo_y()
        storage.save_settings(self.settings)

    def _restore_position(self):
        self.update_idletasks()
        x = self.settings.get('pos_x')
        y = self.settings.get('pos_y')
        if x is None or y is None:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            x = sw - WIDTH - 20
            y = sh - HEIGHT - 60
        self.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")

    # ---------- settings window ----------

    def open_settings(self):
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.lift()
            self._settings_win.focus_force()
            return
        self._settings_win = SettingsWindow(
            self, self.schedule, self.settings,
            on_save=self._on_schedule_saved,
            on_appearance_save=self.apply_appearance,
        )

    def _on_schedule_saved(self, new_schedule):
        self.schedule = new_schedule
        self.notified_periods.clear()

    def on_close(self):
        storage._log("WIDGET: closing (X button / WM_DELETE_WINDOW)")
        try:
            self.tray.stop()
        except Exception:
            pass
        self.destroy()
        os._exit(0)

    # ---------- main loop ----------

    def _tick(self):
        self._update_status()
        self._check_notifications()
        self.after(1000, self._tick)

    def _get_today_periods(self):
        idx = datetime.datetime.today().weekday()  # 0=Mon .. 6=Sun
        day = DAY_NAMES[idx]
        periods = self.schedule.get(day, [])
        return day, sorted(periods, key=lambda p: p.get('start', ''))

    def _update_status(self):
        now = datetime.datetime.now()
        self.clock_label.config(text=now.strftime('%Y-%m-%d %H:%M:%S'))

        day, periods = self._get_today_periods()
        if not periods:
            self.status_label.config(text=f"오늘({day}) 등록된 수업 없음", fg=self.status_off)
            self.sub_label.config(text="설정(⚙)에서 시간표를 등록하세요")
            return

        current = None
        nxt = None
        nxt_start_dt = None
        for p in periods:
            try:
                st = datetime.datetime.strptime(p['start'], '%H:%M').time()
                et = datetime.datetime.strptime(p['end'], '%H:%M').time()
            except (ValueError, KeyError):
                continue
            st_dt = datetime.datetime.combine(now.date(), st)
            et_dt = datetime.datetime.combine(now.date(), et)
            if st_dt <= now <= et_dt:
                current = p
                break
            if now < st_dt and (nxt_start_dt is None or st_dt < nxt_start_dt):
                nxt = p
                nxt_start_dt = st_dt

        if current:
            self.status_label.config(text=f"{current.get('period', '?')}교시 진행 중", fg=self.status_on)
            self.sub_label.config(text=f"{current.get('subject', '')}  ({current['start']}~{current['end']})")
        elif nxt:
            self.status_label.config(text="쉬는 시간", fg=self.status_break)
            self.sub_label.config(
                text=f"다음: {nxt.get('period', '?')}교시 {nxt.get('subject', '')} ({nxt['start']}~)"
            )
        else:
            self.status_label.config(text="오늘 수업 종료", fg=self.status_off)
            self.sub_label.config(text="수고하셨습니다")

    def _check_notifications(self):
        now = datetime.datetime.now()
        day, periods = self._get_today_periods()
        for p in periods:
            try:
                st = datetime.datetime.strptime(p['start'], '%H:%M').time()
            except (ValueError, KeyError):
                continue
            st_dt = datetime.datetime.combine(now.date(), st)
            delta = (st_dt - now).total_seconds()
            key = (now.date().isoformat(), day, p.get('period'), p.get('start'))
            if 0 <= delta <= 60 and key not in self.notified_periods:
                self.notified_periods.add(key)
                self._notify(p)

    def _notify(self, period):
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass
        NotifyPopup(self, period)


class NotifyPopup(tk.Toplevel):
    def __init__(self, master, period):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        self.configure(bg=NOTIFY_BG)

        w, h = 300, 100
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

        msg = f"1분 후 {period.get('period', '?')}교시 [{period.get('subject', '')}] 수업이 시작됩니다!"
        tk.Label(
            self, text=msg, bg=NOTIFY_BG, fg=NOTIFY_FG,
            font=('맑은 고딕', 11, 'bold'), wraplength=w - 30, justify='center'
        ).pack(expand=True, fill='both', padx=10, pady=(12, 4))

        tk.Button(self, text="확인", command=self._safe_destroy).pack(pady=(0, 10))

        self.after(8000, self._safe_destroy)
        self.lift()
        self.focus_force()

    def _safe_destroy(self):
        try:
            self.destroy()
        except tk.TclError:
            pass
