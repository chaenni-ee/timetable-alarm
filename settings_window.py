import copy
import datetime
import tkinter as tk
import tkinter.font as tkfont
from tkinter import colorchooser, messagebox, ttk

import autostart
import storage

DAY_NAMES = ['월', '화', '수', '목', '금', '토', '일']

FONT_SIZE_CHOICES = [9, 10, 11, 12, 13, 14, 16, 18]

DEFAULT_APPEARANCE = {
    'font_family': storage.DEFAULT_SETTINGS['font_family'],
    'font_size': storage.DEFAULT_SETTINGS['font_size'],
    'bg_color': storage.DEFAULT_SETTINGS['bg_color'],
    'fg_color': storage.DEFAULT_SETTINGS['fg_color'],
}


class SettingsWindow(tk.Toplevel):
    def __init__(self, master, schedule, settings, on_save, on_appearance_save):
        super().__init__(master)
        self.title("설정 - 수업 시간 알리미")
        self.geometry("460x560")
        self.resizable(False, False)
        self.attributes('-topmost', True)

        self.on_save = on_save
        self.on_appearance_save = on_appearance_save
        self.schedule = copy.deepcopy(schedule)
        self.settings = copy.deepcopy(settings)
        self.current_day = DAY_NAMES[datetime.datetime.today().weekday()]

        self._build_ui()
        self._refresh_list()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- UI ----------

    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill='both', expand=True, padx=12, pady=(12, 6))

        schedule_tab = tk.Frame(notebook)
        appearance_tab = tk.Frame(notebook)
        notebook.add(schedule_tab, text='시간표')
        notebook.add(appearance_tab, text='화면 꾸미기')

        self._build_schedule_tab(schedule_tab)
        self._build_appearance_tab(appearance_tab)

        ttk.Separator(self, orient='horizontal').pack(fill='x', padx=12, pady=(4, 8))

        auto_frame = tk.Frame(self)
        auto_frame.pack(fill='x', padx=12)
        self.autostart_var = tk.BooleanVar(value=autostart.is_enabled())
        tk.Checkbutton(
            auto_frame, text="Windows 시작 시 자동 실행", variable=self.autostart_var
        ).pack(side='left')

        bottom = tk.Frame(self)
        bottom.pack(fill='x', padx=12, pady=14, side='bottom')
        tk.Button(bottom, text="저장", width=10, command=self._save).pack(side='right')
        tk.Button(bottom, text="취소", width=10, command=self._on_close).pack(side='right', padx=6)

    # ---------- schedule tab ----------

    def _build_schedule_tab(self, parent):
        top = tk.Frame(parent)
        top.pack(fill='x', pady=(10, 6))
        tk.Label(top, text="요일:").pack(side='left')
        self.day_var = tk.StringVar(value=self.current_day)
        day_combo = ttk.Combobox(
            top, textvariable=self.day_var, values=DAY_NAMES, width=5, state='readonly'
        )
        day_combo.pack(side='left', padx=6)
        day_combo.bind('<<ComboboxSelected>>', self._on_day_change)

        tk.Button(top, text="디스크에서 새로고침", command=self._reload_from_disk).pack(side='right')

        columns = ('period', 'subject', 'start', 'end')
        self.tree = ttk.Treeview(parent, columns=columns, show='headings', height=9)
        headers = [('period', '교시', 40), ('subject', '과목', 140), ('start', '시작', 80), ('end', '종료', 80)]
        for col, text, w in headers:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor='center')
        self.tree.pack(fill='x', pady=4)
        self.tree.bind('<<TreeviewSelect>>', self._on_select_row)

        form = tk.Frame(parent)
        form.pack(fill='x', pady=8)
        tk.Label(form, text="교시").grid(row=0, column=0, padx=2)
        tk.Label(form, text="과목").grid(row=0, column=1, padx=2)
        tk.Label(form, text="시작(HH:MM)").grid(row=0, column=2, padx=2)
        tk.Label(form, text="종료(HH:MM)").grid(row=0, column=3, padx=2)

        self.period_var = tk.StringVar()
        self.subject_var = tk.StringVar()
        self.start_var = tk.StringVar()
        self.end_var = tk.StringVar()

        tk.Entry(form, textvariable=self.period_var, width=5).grid(row=1, column=0, padx=2)
        tk.Entry(form, textvariable=self.subject_var, width=16).grid(row=1, column=1, padx=2)
        tk.Entry(form, textvariable=self.start_var, width=10).grid(row=1, column=2, padx=2)
        tk.Entry(form, textvariable=self.end_var, width=10).grid(row=1, column=3, padx=2)

        btn_frame = tk.Frame(parent)
        btn_frame.pack(fill='x', pady=4)
        tk.Button(btn_frame, text="추가 / 수정", command=self._add_or_update).pack(side='left')
        tk.Button(btn_frame, text="삭제", command=self._delete_selected).pack(side='left', padx=6)
        tk.Button(btn_frame, text="입력창 비우기", command=self._clear_form).pack(side='left')

    # ---------- appearance tab ----------

    def _build_appearance_tab(self, parent):
        self.appear_font_family = tk.StringVar(value=self.settings.get('font_family', DEFAULT_APPEARANCE['font_family']))
        self.appear_font_size = tk.IntVar(value=self.settings.get('font_size', DEFAULT_APPEARANCE['font_size']))
        self.appear_bg = self.settings.get('bg_color', DEFAULT_APPEARANCE['bg_color'])
        self.appear_fg = self.settings.get('fg_color', DEFAULT_APPEARANCE['fg_color'])

        font_frame = tk.Frame(parent)
        font_frame.pack(fill='x', pady=(14, 6))
        tk.Label(font_frame, text="글꼴", width=8, anchor='w').pack(side='left')
        families = sorted({f for f in tkfont.families() if not f.startswith('@')}, key=str.lower)
        font_combo = ttk.Combobox(
            font_frame, textvariable=self.appear_font_family, values=families, width=20, state='readonly'
        )
        font_combo.pack(side='left', padx=(0, 10))
        font_combo.bind('<<ComboboxSelected>>', lambda e: self._update_preview())

        size_frame = tk.Frame(parent)
        size_frame.pack(fill='x', pady=6)
        tk.Label(size_frame, text="글자 크기", width=8, anchor='w').pack(side='left')
        size_combo = ttk.Combobox(
            size_frame, textvariable=self.appear_font_size, values=FONT_SIZE_CHOICES, width=6, state='readonly'
        )
        size_combo.pack(side='left')
        size_combo.bind('<<ComboboxSelected>>', lambda e: self._update_preview())

        bg_frame = tk.Frame(parent)
        bg_frame.pack(fill='x', pady=6)
        tk.Label(bg_frame, text="배경색", width=8, anchor='w').pack(side='left')
        self.bg_swatch = tk.Label(bg_frame, bg=self.appear_bg, width=4, relief='solid', borderwidth=1)
        self.bg_swatch.pack(side='left', padx=(0, 8))
        tk.Button(bg_frame, text="색 선택...", command=self._pick_bg_color).pack(side='left')

        fg_frame = tk.Frame(parent)
        fg_frame.pack(fill='x', pady=6)
        tk.Label(fg_frame, text="글자색", width=8, anchor='w').pack(side='left')
        self.fg_swatch = tk.Label(fg_frame, bg=self.appear_fg, width=4, relief='solid', borderwidth=1)
        self.fg_swatch.pack(side='left', padx=(0, 8))
        tk.Button(fg_frame, text="색 선택...", command=self._pick_fg_color).pack(side='left')

        tk.Button(parent, text="기본값으로 초기화", command=self._reset_appearance).pack(anchor='w', pady=(6, 14))

        ttk.Separator(parent, orient='horizontal').pack(fill='x', pady=(0, 10))
        tk.Label(parent, text="미리보기").pack(anchor='w')

        self.preview_header = tk.Frame(parent, height=28)
        self.preview_header.pack(fill='x', pady=(4, 0))
        self.preview_title = tk.Label(self.preview_header, text="\U0001F550 수업 알리미", anchor='w')
        self.preview_title.pack(side='left', padx=8, pady=4)

        self.preview_body = tk.Frame(parent, height=70)
        self.preview_body.pack(fill='x')
        self.preview_status = tk.Label(self.preview_body, text="3교시 진행 중", anchor='w')
        self.preview_status.pack(fill='x', padx=10, pady=(8, 2), anchor='w')
        self.preview_sub = tk.Label(self.preview_body, text="수학  (10:00~10:50)", anchor='w')
        self.preview_sub.pack(fill='x', padx=10, anchor='w')

        self._update_preview()

    def _pick_bg_color(self):
        _, hex_color = colorchooser.askcolor(color=self.appear_bg, title="배경색 선택", parent=self)
        if hex_color:
            self.appear_bg = hex_color
            self.bg_swatch.configure(bg=hex_color)
            self._update_preview()

    def _pick_fg_color(self):
        _, hex_color = colorchooser.askcolor(color=self.appear_fg, title="글자색 선택", parent=self)
        if hex_color:
            self.appear_fg = hex_color
            self.fg_swatch.configure(bg=hex_color)
            self._update_preview()

    def _reset_appearance(self):
        self.appear_font_family.set(DEFAULT_APPEARANCE['font_family'])
        self.appear_font_size.set(DEFAULT_APPEARANCE['font_size'])
        self.appear_bg = DEFAULT_APPEARANCE['bg_color']
        self.appear_fg = DEFAULT_APPEARANCE['fg_color']
        self.bg_swatch.configure(bg=self.appear_bg)
        self.fg_swatch.configure(bg=self.appear_fg)
        self._update_preview()

    def _update_preview(self):
        from widget import _luminance, shade  # local import avoids a circular import at module load time

        family = self.appear_font_family.get()
        size = self.appear_font_size.get()
        bg = self.appear_bg
        fg = self.appear_fg
        is_dark = _luminance(bg) < 128
        header_bg = shade(bg, 0.12 if is_dark else -0.12)
        status_on = '#a6e3a1' if is_dark else '#2f7d32'
        sub_color = shade(fg, -0.2)

        self.preview_header.configure(bg=header_bg)
        self.preview_title.configure(bg=header_bg, fg=fg, font=(family, max(8, size - 2), 'bold'))
        self.preview_body.configure(bg=bg)
        self.preview_status.configure(bg=bg, fg=status_on, font=(family, size + 1, 'bold'))
        self.preview_sub.configure(bg=bg, fg=sub_color, font=(family, max(7, size - 2)))

    def _collect_appearance_settings(self):
        merged = dict(self.settings)
        merged['font_family'] = self.appear_font_family.get()
        merged['font_size'] = self.appear_font_size.get()
        merged['bg_color'] = self.appear_bg
        merged['fg_color'] = self.appear_fg
        return merged

    # ---------- day / list handling ----------

    def _reload_from_disk(self):
        if not messagebox.askyesno(
            "새로고침",
            "저장된 파일 내용을 다시 불러옵니다. 지금 화면에서 아직 저장하지 않은 변경 내용은 사라집니다. 계속할까요?",
            parent=self,
        ):
            return
        storage._log("SETTINGS: manual reload from disk requested")
        self.schedule = storage.load_schedule()
        self._refresh_list()
        self._clear_form()

    def _on_day_change(self, event=None):
        self.current_day = self.day_var.get()
        self._refresh_list()
        self._clear_form()

    def _refresh_list(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        periods = sorted(self.schedule.get(self.current_day, []), key=lambda p: p.get('start', ''))
        for p in periods:
            self.tree.insert('', 'end', values=(p.get('period'), p.get('subject'), p.get('start'), p.get('end')))

    def _on_select_row(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], 'values')
        self.period_var.set(vals[0])
        self.subject_var.set(vals[1])
        self.start_var.set(vals[2])
        self.end_var.set(vals[3])

    def _clear_form(self):
        self.period_var.set('')
        self.subject_var.set('')
        self.start_var.set('')
        self.end_var.set('')
        self.tree.selection_remove(self.tree.selection())

    # ---------- validation / CRUD ----------

    @staticmethod
    def _validate_time(s):
        try:
            datetime.datetime.strptime(s, '%H:%M')
            return True
        except ValueError:
            return False

    def _add_or_update(self):
        period = self.period_var.get().strip()
        subject = self.subject_var.get().strip()
        start = self.start_var.get().strip()
        end = self.end_var.get().strip()

        if not period or not period.isdigit():
            messagebox.showwarning("입력 오류", "교시는 숫자로 입력하세요.", parent=self)
            return
        if not subject:
            messagebox.showwarning("입력 오류", "과목명을 입력하세요.", parent=self)
            return
        if not self._validate_time(start) or not self._validate_time(end):
            messagebox.showwarning("입력 오류", "시간은 HH:MM 형식으로 입력하세요. (예: 09:00)", parent=self)
            return
        if start >= end:
            messagebox.showwarning("입력 오류", "종료 시간이 시작 시간보다 늦어야 합니다.", parent=self)
            return

        periods = self.schedule.setdefault(self.current_day, [])
        periods[:] = [p for p in periods if str(p.get('period')) != period]
        periods.append({'period': int(period), 'subject': subject, 'start': start, 'end': end})
        self._refresh_list()
        self._clear_form()

    def _delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("알림", "삭제할 항목을 목록에서 선택하세요.", parent=self)
            return
        vals = self.tree.item(sel[0], 'values')
        periods = self.schedule.get(self.current_day, [])
        periods[:] = [p for p in periods if str(p.get('period')) != str(vals[0])]
        self._refresh_list()
        self._clear_form()

    # ---------- save / close ----------

    def _save(self):
        storage._log(f"SETTINGS: Save clicked, current_day={self.current_day}")
        storage.save_schedule(self.schedule)
        new_settings = self._collect_appearance_settings()
        storage.save_settings(new_settings)
        autostart.set_enabled(self.autostart_var.get())
        self.on_save(self.schedule)
        self.on_appearance_save(new_settings)
        self.destroy()

    def _on_close(self):
        self.destroy()
