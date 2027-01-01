# yep it's literally all the widgets every textbox, menu, window, dropdown menu, everything bro
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import atomic
import hashlib
import io
import json
import paths
import re
import subprocess
import threading
import time
import webbrowser
import zipfile
from pathlib import Path
import fflags
import fonts
import fps
import cursors
import themes
import emoji
import emote_wheel
import mods
import sound_mods
import updater
import envvars
import bootstrapper
import backup
import log
import sober
import setup
import sys

BG = "#1e1e1e"
BG_SIDEBAR = "#161616"
BG_ACTIVE = "#2a2a2a"
FG = "#e0e0e0"
FG_DIM = "#888888"
ACCENT = "#8D7EDC"
ERROR = "#e06c75"
BORDER = "#161616"
INPUT_BG = "#1a1a1a"
INPUT_FG = "#e0e0e0"
INPUT_BORDER = "#161616"
BUTTON_BG = "#8D7EDC"
BUTTON_FG = "#0a0a0a"
SCROLLBAR = "#3a3a3a"
SCROLLBAR_HOVER = "#5a5a5a"
BODY_FONT = ("TkDefaultFont", 13)

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
_home_refreshors = []

USER_PRESETS_FILE = paths.STATE_DIR / "fflag_user_presets.json"
THEME_PRESETS_FILE = BASE / "theme_presets.json"
THEME_USER_PRESETS_FILE = paths.STATE_DIR / "theme_user_presets.json"

def _auto_resize(win):
    try:
        win.update_idletasks()
        rw, rh = win.winfo_reqwidth(), win.winfo_reqheight()
        win.minsize(min(rw, 380), min(rh, 320))
        win.resizable(True, True)
    except tk.TclError:
        pass

def _fit(win, w, h, ratio=0.85):
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w = max(260, min(w, sw))
    h = max(120, min(h, int(sh * ratio)))
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 3)
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.after(20, lambda: _auto_resize(win))


def _clear_all_fflags(app, reload_fn, status):
    win = tk.Toplevel(app, bg=BG)
    win.title("Delete all FFlags")
    _fit(win, 400, 120)
    win.configure(bg=BG)
    win.resizable(False, False)

    tk.Label(win, text="remove all your fflags?", bg=BG, fg=FG,
             font=BODY_FONT).pack(pady=(20, 14))

    btn_row = tk.Frame(win, bg=BG)
    btn_row.pack()

    def confirm():
        fflags.save_fflags({})
        reload_fn()
        status.configure(text="All fflags deleted", fg=FG_DIM)
        win.destroy()

    app.make_button(btn_row, "yes clear all", command=confirm,
                      bg=ERROR, fg="#0a0a0a", padx=12, pady=6
                      ).pack(side="left", padx=(0, 8))
    app.make_button(btn_row, "cancel", command=win.destroy,
                      padx=12, pady=6).pack(side="left")

def _export_fflags_json(app, status):
    path = filedialog.asksaveasfilename(
        title="Export FFlags",
        defaultextension=".json",
        filetypes=[("JSON files", "*.json")],
        initialfile="fflags.json"
    )
    if path:
        try:
            current = fflags.get_fflags()
            atomic.write_text(path, json.dumps(current, indent=4) + "\n")
            status.configure(text=f"Exported to {Path(path).name}", fg=FG_DIM)
        except Exception as e:
            status.configure(text=str(e), fg=ERROR)

def _clean_disallowed(app, reload_fn, status):
    _ok, bad = fflags.validate(fflags.get_fflags())
    if not bad:
        status.configure(text="every fflag is on the allowlist :D", fg=FG_DIM)
        return

    win = tk.Toplevel(app, bg=BG)
    win.title("Remove non-working fflags")
    _fit(win, 500, 240)
    win.configure(bg=BG)
    win.resizable(False, False)

    shown = ", ".join(bad[:8])
    more = f"\nand {len(bad) - 8} more" if len(bad) > 8 else ""
    tk.Label(win,
             text=(f"Remove {len(bad)} flag(s) that are not on Roblox's "
                   f"allowlist?\n\n{shown}{more}"),
             bg=BG, fg=FG, font=BODY_FONT, justify="left",
             wraplength=460).pack(anchor="w", padx=16, pady=(16, 14))

    btn_row2 = tk.Frame(win, bg=BG)
    btn_row2.pack(pady=(0, 16))

    def confirm():
        kept, removed = fflags.clean(fflags.get_fflags())
        fflags.save_fflags(kept)
        win.destroy()
        reload_fn()
        status.configure(text=f"Removed {len(removed)} flag(s) not on the "
                              f"allowlist.", fg=FG_DIM)

    app.make_button(btn_row2, "remove them", command=confirm,
                    bg=ERROR, fg="#0a0a0a", padx=12, pady=6
                    ).pack(side="left", padx=(0, 8))
    app.make_button(btn_row2, "cancel", command=win.destroy,
                    padx=12, pady=6).pack(side="left")

def _update_allowlist(app, reload_fn, status):
    import threading

    status.configure(text="Updating fflag allowlist...", fg=FG_DIM)

    def worker():
        ok, msg = fflags.refresh_allowlist()

        def done():
            if ok:
                status.configure(text=f"Allowlist updated: {msg}.", fg=FG_DIM)
            else:
                status.configure(text=f"Allowlist update failed: {msg}",
                                 fg=ERROR)
            reload_fn()

        app.after(0, done)

    threading.Thread(target=worker, daemon=True).start()

def _load_theme_presets():
    presets = {}
    if THEME_PRESETS_FILE.exists():
        try:
            data = json.loads(THEME_PRESETS_FILE.read_text())
            if isinstance(data, dict):
                presets = data
        except Exception:
            pass
    return presets


def _load_theme_user_presets():
    presets = {}
    if THEME_USER_PRESETS_FILE.exists():
        try:
            data = json.loads(THEME_USER_PRESETS_FILE.read_text())
            if isinstance(data, dict):
                presets = data
        except Exception:
            pass
    return presets


def _save_theme_user_presets(presets):
    THEME_USER_PRESETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(THEME_USER_PRESETS_FILE, json.dumps(presets, indent=2) + "\n")

def _load_fflag_presets():
    builtins = {}
    path = BASE / "fflag_presets.json"
    if path.exists():
        try:
            builtins = json.loads(path.read_text())
        except Exception:
            pass

    user = {}
    if USER_PRESETS_FILE.exists():
        try:
            user = json.loads(USER_PRESETS_FILE.read_text())
        except Exception:
            pass

    if not isinstance(builtins, dict):
        builtins = {}
    if not isinstance(user, dict):
        user = {}
    return builtins, user

def _save_user_presets(presets):
    USER_PRESETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(USER_PRESETS_FILE, json.dumps(presets, indent=2) + "\n")

def build_flaglist(app, parent, pad):
    search_row = tk.Frame(parent, bg=parent["bg"])
    search_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    tk.Label(search_row, text="Search", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(side="left", padx=(0, 8))

    search_var = tk.StringVar()
    search_entry = tk.Entry(search_row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                             font=BODY_FONT, relief="flat",
                             highlightthickness=1,
                             highlightbackground=INPUT_BORDER,
                             highlightcolor=ACCENT,
                             textvariable=search_var)
    search_entry.pack(side="left", fill="x", expand=True, ipady=6)

    count_label = tk.Label(search_row, text="", bg=parent["bg"], fg=FG_DIM,
                            font=("TkDefaultFont", 10))
    count_label.pack(side="left", padx=(8, 0))

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.columnconfigure(0, weight=1)
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    allow_label = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                           font=("TkDefaultFont", 10), anchor="w",
                           wraplength=500, justify="left")
    allow_label.pack(anchor="w", padx=pad, pady=(0, 6))

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))
    allow_row = tk.Frame(parent, bg=parent["bg"])
    allow_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 14))

    def apply_filter():
        query = search_var.get().strip().lower()
        shown = 0
        for key_entry, _, row in app.fflag_rows:
            matches = not query or query in key_entry.get().strip().lower()
            if matches:
                row.grid()
                shown += 1
            else:
                row.grid_remove()
        total = len(app.fflag_rows)
        count_label.configure(
            text=f"{shown}/{total} flags" if query else f"{total} flags")

    search_var.trace_add("write", lambda *_: apply_filter())

    def _update_warning(key_entry):
        warn = getattr(key_entry, "_warn_lbl", None)
        if warn is None:
            return
        name = key_entry.get().strip()
        denied = bool(name) and name not in fflags.allowlist()
        if denied:
            warn.pack(side="left", padx=(0, 6))
        else:
            warn.pack_forget()

    def refresh_warnings():
        denied = []
        for key_entry, _, _row in app.fflag_rows:
            name = key_entry.get().strip()
            if name and name not in fflags.allowlist():
                denied.append(name)
            _update_warning(key_entry)

        if not app.fflag_rows:
            allow_label.configure(text="", fg=FG_DIM)
        elif denied:
            shown = ", ".join(denied[:3])
            more = f" (+{len(denied) - 3} more)" if len(denied) > 3 else ""
            allow_label.configure(
                text=f"{len(denied)} flag(s) not on Roblox's allowlist and will "
                     f"be ignored: {shown}{more}",
                fg=ERROR)
        else:
            data = fflags.allowlist_file()
            updated = data.get("updated") or "bundled copy"
            allow_label.configure(
                text=f"All flags are on Roblox's allowlist "
                     f"({len(fflags.allowlist())} allowed, updated {updated}).",
                fg=FG_DIM)

    def add_row(key="", value=""):
        list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6),
                        before=status)
        row_index = len(app.fflag_rows)
        row = tk.Frame(list_frame, bg=parent["bg"])
        row.grid(row=row_index, column=0, sticky="ew", pady=3)

        key_entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, relief="flat", width=32,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        key_entry.insert(0, key)
        key_entry.pack(side="left", padx=(0, 6), ipady=6)

        value_entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                                font=BODY_FONT, relief="flat", width=16,
                                highlightthickness=1,
                                highlightbackground=INPUT_BORDER,
                                highlightcolor=ACCENT)
        value_entry.insert(0, value)
        value_entry.pack(side="left", padx=(0, 6), ipady=6)

        warn_lbl = tk.Label(row, text="not on allowlist", bg=parent["bg"],
                            fg=ERROR, font=("TkDefaultFont", 9))
        key_entry._warn_lbl = warn_lbl
        key_entry.bind("<KeyRelease>",
                       lambda e, ke=key_entry: _update_warning(ke))

        remove_btn = app.make_button(row, "x", command=lambda: remove_row(row),
                                      bg=BG_SIDEBAR, fg=FG_DIM,
                                      padx=10, pady=4)
        warn_lbl.pack(side="left", padx=(0, 6))
        remove_btn.pack(side="left")

        app.fflag_rows.append((key_entry, value_entry, row))
        _update_warning(key_entry)
        apply_filter()

    def open_add_flag():
        win = tk.Toplevel(app, bg=BG)
        win.title("Add FFlag")
        _fit(win, 500, 300)
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="Flag name:", bg=BG, fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=16, pady=(16, 2))
        key_entry = tk.Entry(win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, relief="flat", width=40,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        key_entry.pack(anchor="w", padx=16, ipady=6)
        key_entry.focus()

        tk.Label(win, text="Value:", bg=BG, fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=16, pady=(8, 2))
        val_entry = tk.Entry(win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, relief="flat", width=40,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        val_entry.pack(anchor="w", padx=16, ipady=6)

        def do_add():
            key = key_entry.get().strip()
            val = val_entry.get().strip()
            if key:
                add_row(key, val)
                refresh_warnings()
                win.destroy()

        key_entry.bind("<Return>", lambda e: do_add())
        val_entry.bind("<Return>", lambda e: do_add())

        app.make_button(win, "Add", command=do_add, padx=12, pady=6
                         ).pack(anchor="w", padx=16, pady=(12, 16))

    def remove_row(row):
        app.fflag_rows = [r for r in app.fflag_rows if r[2] is not row]
        row.destroy()
        for i, (_, _, r) in enumerate(app.fflag_rows):
            was_hidden = not r.winfo_manager()
            r.grid_configure(row=i)
            if was_hidden:
                r.grid_remove()
        apply_filter()

    def reload_rows():
        for w in list_frame.winfo_children():
            w.destroy()
        app.fflag_rows = []
        for key, value in fflags.get_fflags().items():
            add_row(key, str(value))
        if app.fflag_rows:
            list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6),
                            before=status)
        else:
            list_frame.pack_forget()
        apply_filter()
        refresh_warnings()
        parent.event_generate("<Configure>")

    def _confirm_disallowed(new_fflags, proceed):
        _ok, bad = fflags.validate(new_fflags)
        if not bad:
            proceed(list(bad))
            return

        win = tk.Toplevel(app, bg=BG)
        win.title("Flags not on the allowlist")
        _fit(win, 500, 240)
        win.configure(bg=BG)
        win.resizable(False, False)

        shown = ", ".join(bad[:8])
        more = f"\nand {len(bad) - 8} more" if len(bad) > 8 else ""
        tk.Label(
            win,
            text=(f"{len(bad)} of these flags are not on Roblox's allowlist "
                  f"and will be ignored by the client:\n\n{shown}{more}"),
            bg=BG, fg=FG, font=BODY_FONT, justify="left",
            wraplength=460).pack(anchor="w", padx=16, pady=(16, 14))

        btn_row2 = tk.Frame(win, bg=BG)
        btn_row2.pack(pady=(0, 16))

        def save_without_bad():
            kept, _removed = fflags.clean(new_fflags)
            win.destroy()
            proceed(list(_removed), saved=kept)

        app.make_button(btn_row2, "remove them & save",
                        command=save_without_bad, padx=12, pady=6
                        ).pack(side="left", padx=(0, 8))
        app.make_button(btn_row2, "save anyway",
                        command=lambda: (win.destroy(), proceed(list(bad))),
                        padx=12, pady=6).pack(side="left", padx=(0, 8))
        app.make_button(btn_row2, "cancel", command=win.destroy,
                        padx=12, pady=6).pack(side="left")

    def save_rows():
        new_fflags = {}
        for key_entry, value_entry, _ in app.fflag_rows:
            key = key_entry.get().strip()
            if not key:
                continue
            new_fflags[key] = fflags.parse_value(value_entry.get())

        def proceed(bad, saved=None):
            to_save = saved if saved is not None else new_fflags
            fflags.save_fflags(to_save)
            reload_rows()
            if saved is not None and bad:
                status.configure(
                    text=f"Flags saved — dropped {len(bad)} not on the "
                         f"allowlist.", fg=FG_DIM)
            elif bad:
                status.configure(
                    text=f"Flags saved — {len(bad)} of them will be ignored "
                         f"by roblox.", fg=ERROR)
            else:
                status.configure(text="Flags saved.", fg=FG_DIM)

        _confirm_disallowed(new_fflags, proceed)

    app.reload_fflags_ui = reload_rows

    app.make_button(btn_row, "Add Flag", command=open_add_flag
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Save Flags", command=save_rows
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Paste JSON",
                     command=lambda: _open_paste_json(app)
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Export JSON",
                     command=lambda: _export_fflags_json(app, status)
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Presets",
                     command=lambda: _open_presets_window(app, reload_rows, status)
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Clear All", command=lambda: _clear_all_fflags(app, reload_rows, status),
                      bg=ERROR, fg="#0a0a0a", padx=12
                      ).pack(side="left")

    app.make_button(allow_row, "Remove non-working fflags",
                     command=lambda: _clean_disallowed(app, reload_rows, status)
                     ).pack(side="left", padx=(0, 6))
    app.make_button(allow_row, "Update fflag allowlist",
                     command=lambda: _update_allowlist(app, reload_rows, status)
                     ).pack(side="left", padx=(0, 6))


    reload_rows()

def _open_presets_window(app, reload_fn, status):
    win = tk.Toplevel(app, bg=BG)
    win.title("FFlag Presets")
    _fit(win, 600, 500)
    win.configure(bg=BG)
    win.resizable(True, True)

    builtins, user_presets = _load_fflag_presets()

    def apply_preset(name, flags):
        current = fflags.get_fflags()
        current.update(flags)
        fflags.save_fflags(current)
        reload_fn()
        _ok, bad = fflags.validate(flags)
        note = (f" ({len(bad)} not on the allowlist)" if bad else "")
        status.configure(text=f"Applied preset: {name}{note}",
                         fg=ERROR if bad else FG_DIM)

    canvas = tk.Canvas(win, bg=BG, highlightthickness=0)
    scrollbar = tk.Scrollbar(win, orient="vertical",
                              command=canvas.yview,
                              bg=SCROLLBAR, troughcolor=SCROLLBAR,
                              activebackground=SCROLLBAR_HOVER, width=10)
    body = tk.Frame(canvas, bg=BG)
    body_window = canvas.create_window((0, 0), window=body, anchor="nw")

    canvas.configure(yscrollcommand=scrollbar.set)

    def on_body_configure(e):
        canvas.configure(scrollregion=canvas.bbox("all"))
    body.bind("<Configure>", on_body_configure)

    def on_canvas_configure(e):
        canvas.itemconfigure(body_window, width=e.width)
    canvas.bind("<Configure>", on_canvas_configure)

    def on_mousewheel(e):
        steps = int(-1 * (e.delta / 120))
        if steps == 0 and e.delta:
            steps = -1 if e.delta > 0 else 1
        canvas.yview_scroll(steps, "units")
    def on_scroll_up(e):
        canvas.yview_scroll(-1, "units")
    def on_scroll_down(e):
        canvas.yview_scroll(1, "units")

    win.bind("<MouseWheel>", on_mousewheel)
    win.bind("<Button-4>", on_scroll_up)
    win.bind("<Button-5>", on_scroll_down)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    if builtins:
        tk.Label(body, text="Built-in Presets", bg=BG, fg=FG,
                 font=("TkDefaultFont", 13, "bold"),
                 anchor="w").pack(anchor="w", padx=16, pady=(16, 6))

        bi_frame = tk.Frame(body, bg=BG_ACTIVE, highlightthickness=1,
                             highlightbackground=BORDER)
        bi_frame.pack(anchor="w", fill="x", padx=16, pady=(0, 12))

        for name, data in builtins.items():
            if not isinstance(data, dict) or not isinstance(
                    data.get("flags"), dict):
                continue
            row = tk.Frame(bi_frame, bg=BG_ACTIVE)
            row.pack(anchor="w", fill="x", padx=8, pady=4)

            info = tk.Frame(row, bg=BG_ACTIVE)
            info.pack(side="left", fill="x", expand=True)

            tk.Label(info, text=name, bg=BG_ACTIVE, fg=FG,
                     font=("TkDefaultFont", 11, "bold"),
                     anchor="w").pack(anchor="w")
            desc = data.get("description", "")
            if desc:
                tk.Label(info, text=desc, bg=BG_ACTIVE, fg=FG_DIM,
                         font=("TkDefaultFont", 9),
                         anchor="w").pack(anchor="w")

            app.make_button(row, "Apply", command=lambda n=name, f=data["flags"]: apply_preset(n, f),
                             padx=10, pady=4
                             ).pack(side="right")

    tk.Label(body, text="Your fflag presets", bg=BG, fg=FG,
             font=("TkDefaultFont", 13, "bold"),
             anchor="w").pack(anchor="w", padx=16, pady=(6, 6))

    user_frame = tk.Frame(body, bg=BG_ACTIVE, highlightthickness=1,
                           highlightbackground=BORDER)
    user_frame.pack(anchor="w", fill="x", padx=16, pady=(0, 12))

    def refresh_user():
        for w in user_frame.winfo_children():
            w.destroy()
        _, up = _load_fflag_presets()
        if not up:
            tk.Label(user_frame, text="no custom presets", bg=BG_ACTIVE, fg=FG_DIM,
                     font=("TkDefaultFont", 10)).pack(anchor="w", padx=8, pady=8)
            return
        for name, data in up.items():
            if not isinstance(data, dict) or not isinstance(
                    data.get("flags"), dict):
                continue
            row = tk.Frame(user_frame, bg=BG_ACTIVE)
            row.pack(anchor="w", fill="x", padx=8, pady=4)

            app.make_button(row, name,
                             command=lambda n=name, f=data["flags"]: apply_preset(n, f),
                             padx=10, pady=4
                             ).pack(side="left")

            def delete_preset(n=name):
                d = {}
                if USER_PRESETS_FILE.exists():
                    try:
                        d = json.loads(USER_PRESETS_FILE.read_text())
                    except Exception:
                        pass
                if not isinstance(d, dict):
                    d = {}
                d.pop(n, None)
                _save_user_presets(d)
                refresh_user()

            del_btn = tk.Label(row, text="x", bg=BG_ACTIVE, fg=ERROR,
                                font=("TkDefaultFont", 9), cursor="hand2", padx=4)
            del_btn.pack(side="right")
            del_btn.bind("<Button-1>", lambda e, n=name: delete_preset(n))

    refresh_user()

    def save_as_preset():
        save_win = tk.Toplevel(app, bg=BG)
        save_win.title("Save Preset")
        _fit(save_win, 400, 160)
        save_win.configure(bg=BG)
        save_win.resizable(False, False)

        tk.Label(save_win, text="Preset name:", bg=BG, fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=16, pady=(16, 4))

        name_entry = tk.Entry(save_win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                               font=BODY_FONT, relief="flat",
                               highlightthickness=1,
                               highlightbackground=INPUT_BORDER,
                               highlightcolor=ACCENT)
        name_entry.pack(fill="x", padx=16, pady=(0, 8), ipady=6)
        name_entry.focus()

        def save():
            name = name_entry.get().strip()
            if not name:
                return
            current = fflags.get_fflags()
            if not current:
                return
            d = {}
            if USER_PRESETS_FILE.exists():
                try:
                    d = json.loads(USER_PRESETS_FILE.read_text())
                except Exception:
                    pass
            if not isinstance(d, dict):
                d = {}
            d[name] = {"description": "", "flags": current}
            _save_user_presets(d)
            save_win.destroy()
            refresh_user()
            status.configure(text=f"Saved preset: {name}", fg=FG_DIM)

        name_entry.bind("<Return>", lambda e: save())
        app.make_button(save_win, "Save", command=save, padx=12, pady=6
                         ).pack(anchor="w", padx=16, pady=(0, 16))

    app.make_button(body, "save current as a preset", command=save_as_preset,
                     padx=12, pady=6
                     ).pack(anchor="w", padx=16, pady=(0, 16))

def _open_paste_json(app):
    win = tk.Toplevel(app, bg=BG)
    win.title("Paste FFlags JSON")
    win.configure(bg=BG)

    _fit(win, 600, 820)

    def apply_json():
        raw = text.get("1.0", "end").strip()
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as e:
            status.configure(text=f"Invalid JSON: {e}", fg=ERROR)
            return
        if not isinstance(parsed, dict):
            status.configure(text="JSON must be an object of flag: value pairs",
                             fg=ERROR)
            return
        current = fflags.get_fflags()
        current.update(parsed)
        fflags.save_fflags(current)
        app.reload_fflags_ui()
        win.destroy()

    btn_row = tk.Frame(win, bg=BG)
    btn_row.pack(side="bottom", fill="x", anchor="w", padx=16, pady=(0, 16))
    app.make_button(btn_row, "Apply", command=apply_json).pack(side="left")

    status = tk.Label(win, text="", bg=BG, fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w")
    status.pack(side="bottom", anchor="w", fill="x", padx=16, pady=(0, 8))

    tk.Label(win, text="Paste FFlags JSON", bg=BG, fg=FG,
             font=("TkDefaultFont", 14, "bold"), anchor="w"
             ).pack(anchor="w", padx=16, pady=(16, 8))

    text_frame = tk.Frame(win, bg=BG_ACTIVE)
    text_frame.pack(fill="both", expand=True, padx=16, pady=(0, 8))

    text = tk.Text(text_frame, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                    font=BODY_FONT, relief="flat", wrap="word",
                    highlightthickness=1, highlightbackground=BORDER,
                    height=12)
    text_scroll = tk.Scrollbar(text_frame, orient="vertical",
                                command=text.yview,
                                bg=SCROLLBAR, troughcolor=SCROLLBAR,
                                activebackground=SCROLLBAR_HOVER, width=10)
    text.configure(yscrollcommand=text_scroll.set)
    text_scroll.pack(side="right", fill="y")
    text.pack(side="left", fill="both", expand=True)
    text.focus_set()

    def apply_on_key(event):
        apply_json()
        return "break"

    text.bind("<Control-Return>", apply_on_key)
    text.bind("<Control-KP_Enter>", apply_on_key)

def build_fpsinput(app, parent, pad):
    tk.Label(parent, text="Framerate cap", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(anchor="w", padx=pad, pady=(0, 2))

    vcmd = (app.register(fps.validate_digits), "%P")
    entry = tk.Entry(parent, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                      font=BODY_FONT, relief="flat",
                      highlightthickness=1,
                      highlightbackground=INPUT_BORDER,
                      highlightcolor=ACCENT,
                      validate="key", validatecommand=vcmd)
    current = fps.load_framerate_cap()
    if current:
        entry.insert(0, current)
    entry.pack(anchor="w", fill="x", padx=pad, pady=(0, 6), ipady=8)

    tk.Label(parent,
             text=("Only applies after you open Roblox, set in-game cap to "
                   "default (60), close Roblox, then set it here and "
                   "relaunch. and yes this is true, Roblox is probably gonna be patching this so don't be surprised when this doesn't work anymore"),
             bg=parent["bg"], fg=FG_DIM, font=("TkDefaultFont", 10),
             anchor="w", wraplength=500, justify="left"
             ).pack(anchor="w", padx=pad, pady=(0, 6))

    def save():
        value = entry.get().strip()
        if not value:
            return
        try:
            fps.save_framerate_cap(value)
        except Exception as e:
            log.error(f"Could not save framerate cap: {e}")

    app.make_button(parent, "Save FPS Limit", command=save
                     ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_fontpicker(app, parent, pad):
    tk.Label(parent, text="Font file (.ttf / .otf)", bg=parent["bg"],
             fg=FG, font=BODY_FONT).pack(anchor="w", padx=pad, pady=(0, 2))

    row = tk.Frame(parent, bg=parent["bg"])
    row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    path_entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                           font=BODY_FONT, relief="flat",
                           highlightthickness=1,
                           highlightbackground=INPUT_BORDER,
                           highlightcolor=ACCENT)
    path_entry.pack(side="left", fill="x", expand=True, ipady=8,
                      padx=(0, 6))

    def browse():
        chosen = filedialog.askopenfilename(
            title="Choose a font file",
            filetypes=[("Font files", "*.ttf *.otf"), ("All files", "*.*")]
        )
        if chosen:
            path_entry.delete(0, "end")
            path_entry.insert(0, chosen)

    app.make_button(row, "browse", command=browse, padx=14, pady=8
                     ).pack(side="left")

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def apply_font():
        source = path_entry.get().strip()
        if not source:
            status.configure(text="js pick a font file first", fg=ERROR)
            return
        try:
            replaced = fonts.apply_font(source)
            fonts.save_installed_font(source)
        except FileNotFoundError as e:
            status.configure(text=str(e), fg=ERROR)
            return
        if not replaced:
            status.configure(
                text="no font files to replace",
                fg=ERROR)
            return
        status.configure(
            text=f"Replaced {len(replaced)} font file(s).", fg=FG_DIM)

    app.make_button(parent, "Apply font", command=apply_font
                     ).pack(anchor="w", padx=pad, pady=(0, 6))

    def restore_default():
        removed = fonts.restore_fonts()
        if removed:
            status.configure(text="default fonts restored", fg=FG_DIM)
        else:
            status.configure(text="no custom font to restore", fg=ERROR)

    app.make_button(parent, "Restore default fonts", command=restore_default,
                     bg=ERROR, fg="#0a0a0a"
                     ).pack(anchor="w", padx=pad, pady=(0, 6))

    tk.Label(parent,
             text=("NOTE: If Sober updates and removes your font, reopen Lution and we'll reapply it automatically"),
             bg=parent["bg"], fg=FG_DIM, font=("TkDefaultFont", 10),
             anchor="w", wraplength=500, justify="left"
             ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_envvars(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    rows = []

    def add_row(key="", value=""):
        row = tk.Frame(list_frame, bg=parent["bg"])
        row.pack(anchor="w", fill="x", pady=3)

        key_entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, relief="flat", width=22,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        key_entry.insert(0, key)
        key_entry.pack(side="left", padx=(0, 6), ipady=6)

        eq_label = tk.Label(row, text="=", bg=parent["bg"], fg=FG_DIM,
                             font=BODY_FONT)
        eq_label.pack(side="left", padx=(0, 6))

        value_entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                                font=BODY_FONT, relief="flat",
                                highlightthickness=1,
                                highlightbackground=INPUT_BORDER,
                                highlightcolor=ACCENT)
        value_entry.insert(0, value)
        value_entry.pack(side="left", fill="x", expand=True, ipady=6,
                          padx=(0, 6))

        def remove():
            row.destroy()
            for item in rows:
                if item[0] is key_entry:
                    rows.remove(item)
                    break

        app.make_button(row, "x", command=remove,
                         bg=BG_SIDEBAR, fg=FG_DIM, padx=10, pady=4
                         ).pack(side="left")

        rows.append((key_entry, value_entry))

    def open_add_var():
        win = tk.Toplevel(app, bg=BG)
        win.title("Add environment variable")
        _fit(win, 500, 300)
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="Variable name:", bg=BG, fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=16, pady=(16, 2))
        key_entry = tk.Entry(win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, width=40,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        key_entry.pack(anchor="w", padx=16, ipady=6)
        key_entry.focus()

        tk.Label(win, text="Value:", bg=BG, fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=16, pady=(8, 2))
        val_entry = tk.Entry(win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                              font=BODY_FONT, width=40,
                              highlightthickness=1,
                              highlightbackground=INPUT_BORDER,
                              highlightcolor=ACCENT)
        val_entry.pack(anchor="w", padx=16, ipady=6)

        hint = tk.Label(win, text="", bg=BG, fg=ERROR,
                         font=("TkDefaultFont", 10), anchor="w")
        hint.pack(anchor="w", padx=16, pady=(6, 0))

        def do_add():
            key = key_entry.get().strip()
            if not envvars.valid_key(key):
                hint.configure(
                    text="name cannot be empty or have spaces / '='.")
                return
            add_row(key, val_entry.get().strip())
            win.destroy()

        key_entry.bind("<Return>", lambda e: do_add())
        val_entry.bind("<Return>", lambda e: do_add())

        app.make_button(win, "Add", command=do_add, padx=12, pady=6
                         ).pack(anchor="w", padx=16, pady=(12, 16))

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 14))

    def save_vars_action():
        data = {}
        skipped = False
        for key_entry, value_entry in rows:
            key = key_entry.get().strip()
            if not envvars.valid_key(key):
                skipped = True
                continue
            data[key] = value_entry.get().strip()
        saved = envvars.save_vars(data)
        note = "Invalid names were skipped." if skipped else \
               "'Sober with Lution' shortcut is ready."
        status.configure(text=f"Saved {len(saved)} variable(s). {note}",
                          fg=ERROR if skipped else FG_DIM)

    for key, value in envvars.load_vars().items():
        add_row(str(key), str(value))

    app.make_button(btn_row, "Add variable", command=open_add_var
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Save variable", command=save_vars_action
                     ).pack(side="left")

def build_cursorpicker(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    preset_names = cursors.list_presets()
    cursor_entries = {}

    if preset_names:
        tk.Label(parent, text="Preset", bg=parent["bg"], fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=pad, pady=(6, 2))
        preset_combo = ttk.Combobox(parent, values=["Custom"] + preset_names,
                                     font=BODY_FONT, state="readonly")
        preset_combo.set("Custom")
        preset_combo.pack(anchor="w", padx=pad, pady=(0, 10), ipady=4)

        def on_preset_change(event=None):
            selection = preset_combo.get()
            if selection == "Custom":
                return
            preset_cursors = cursors.get_preset_cursors(selection)
            for name, entry in cursor_entries.items():
                entry.delete(0, "end")
                if name in preset_cursors:
                    entry.insert(0, preset_cursors[name])

        preset_combo.bind("<<ComboboxSelected>>", on_preset_change)
    else:
        preset_combo = None

    for state_name in cursors.CURSOR_STATES:
        label_text = state_name + ".png"
        tk.Label(parent, text=label_text, bg=parent["bg"], fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=pad, pady=(6, 2))

        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

        entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                          font=BODY_FONT, relief="flat",
                          highlightthickness=1,
                          highlightbackground=INPUT_BORDER,
                          highlightcolor=ACCENT)
        entry.pack(side="left", fill="x", expand=True, ipady=8,
                    padx=(0, 6))
        cursor_entries[state_name] = entry

        def browse_cursor(e=entry, s=state_name):
            chosen = filedialog.askopenfilename(
                title=f"Choose {s} cursor",
                filetypes=[("PNG images", "*.png"), ("All files", "*.*")]
            )
            if chosen:
                e.delete(0, "end")
                e.insert(0, chosen)
                if preset_combo is not None and preset_combo.get() != "Custom":
                    preset_combo.set("Custom")

        app.make_button(row, "browse", command=browse_cursor,
                          padx=14, pady=8).pack(side="left")

    def apply_cursors_action():
        cursors_dict = {}
        for name, entry in cursor_entries.items():
            path = entry.get().strip()
            if path:
                cursors_dict[name] = path
        if not cursors_dict:
            status.configure(text="select atleast one cursor file first", fg=ERROR)
            return
        applied = cursors.apply_cursors(cursors_dict)
        cursors.save_installed_cursors(cursors_dict)
        status.configure(text=f"Applied {len(applied)} cursor file(s).", fg=FG_DIM)

    app.make_button(parent, "Apply cursors", command=apply_cursors_action
                      ).pack(anchor="w", padx=pad, pady=(0, 6))

    def restore_default():
        removed = cursors.restore_cursors()
        if removed:
            status.configure(text="default cursors are restored", fg=FG_DIM)
        else:
            status.configure(text="no custom cursors to restore", fg=ERROR)

    app.make_button(parent, "Restore default cursors", command=restore_default,
                      bg=ERROR, fg="#0a0a0a"
                      ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_emotewheelpicker(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    tk.Label(parent,
             bg=parent["bg"], fg=FG_DIM, font=("TkDefaultFont", 10),
             anchor="w", wraplength=500, justify="left"
             ).pack(anchor="w", padx=pad, pady=(0, 8))

    preset_names = emote_wheel.list_presets()
    wheel_entries = {}

    if preset_names:
        tk.Label(parent, text="Preset", bg=parent["bg"], fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=pad, pady=(6, 2))
        preset_combo = ttk.Combobox(parent, values=["Custom"] + preset_names,
                                     font=BODY_FONT, state="readonly")
        preset_combo.set("Custom")
        preset_combo.pack(anchor="w", padx=pad, pady=(0, 10), ipady=4)

        def on_preset_change(event=None):
            selection = preset_combo.get()
            if selection == "Custom":
                return
            preset_wheel = emote_wheel.get_preset_wheel(selection)
            for name, entry in wheel_entries.items():
                entry.delete(0, "end")
                if name in preset_wheel:
                    entry.insert(0, preset_wheel[name])

        preset_combo.bind("<<ComboboxSelected>>", on_preset_change)
    else:
        preset_combo = None

    installed = {}
    for name in emote_wheel.WHEEL_PARTS:
        saved = emote_wheel.INSTALLED_EMOTE_DIR / f"{name}.png"
        if saved.exists():
            installed[name] = str(saved)

    for name in emote_wheel.WHEEL_PARTS:
        label_text = emote_wheel.PART_LABELS[name] + f"  ({name}.png)"
        tk.Label(parent, text=label_text, bg=parent["bg"], fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=pad, pady=(6, 2))

        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

        entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                          font=BODY_FONT, relief="flat",
                          highlightthickness=1,
                          highlightbackground=INPUT_BORDER,
                          highlightcolor=ACCENT)
        entry.pack(side="left", fill="x", expand=True, ipady=8,
                    padx=(0, 6))
        if name in installed:
            entry.insert(0, installed[name])
        wheel_entries[name] = entry

        def browse_wheel(e=entry, s=name):
            chosen = filedialog.askopenfilename(
                title=f"Choose {emote_wheel.PART_LABELS[s].lower()}",
                filetypes=[("PNG images", "*.png"), ("All files", "*.*")]
            )
            if chosen:
                e.delete(0, "end")
                e.insert(0, chosen)
                if preset_combo is not None and preset_combo.get() != "Custom":
                    preset_combo.set("Custom")

        app.make_button(row, "browse", command=browse_wheel,
                          padx=14, pady=8).pack(side="left")

    def apply_wheel_action():
        parts_dict = {}
        for name, entry in wheel_entries.items():
            path = entry.get().strip()
            if path:
                parts_dict[name] = path
        if not parts_dict:
            status.configure(text="select at least one image first", fg=ERROR)
            return
        applied = emote_wheel.apply_wheel(parts_dict)
        emote_wheel.save_installed_wheel(parts_dict)
        status.configure(
            text="Applied " + ", ".join(emote_wheel.PART_LABELS[n]
                                        for n in applied) + ".", fg=FG_DIM)

    app.make_button(parent, "Apply emote wheel", command=apply_wheel_action
                      ).pack(anchor="w", padx=pad, pady=(0, 6))

    def restore_default():
        removed = emote_wheel.restore_wheel()
        if removed:
            for name in removed:
                wheel_entries[name].delete(0, "end")
            status.configure(text="default emote wheel is restored", fg=FG_DIM)
        else:
            status.configure(text="no custom emote wheel to restore", fg=ERROR)

    app.make_button(parent, "Restore default emote wheel",
                      command=restore_default, bg=ERROR, fg="#0a0a0a"
                      ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_themepicker(app, parent, pad):
    current = themes.load_theme()

    color_labels = {
        "accent": "Accent",
        "bg": "Background",
        "bg_sidebar": "Sidebar",
        "bg_active": "Active BG",
        "fg": "Text",
        "fg_dim": "Dim Text",
        "error": "Error",
        "border": "Border",
        "input_bg": "Input BG",
        "input_fg": "Input Text",
        "input_border": "Input Border",
        "button_bg": "Button BG",
        "button_fg": "Button Text",
        "button_hover": "Button Hover",
        "scrollbar": "Scrollbar",
        "scrollbar_hover": "Scrollbar Hover",
    }

    def pick_color(key, entry, swatch):
        initial = entry.get().strip()
        if not (len(initial) == 7 and initial.startswith("#")):
            initial = None
        else:
            try:
                int(initial[1:], 16)
            except ValueError:
                initial = None
        color = colorchooser.askcolor(
            initialcolor=initial, parent=parent,
            title=f"Pick {color_labels[key]}")
        if color[1]:
            entry.delete(0, "end")
            entry.insert(0, color[1])
            swatch.configure(bg=color[1])

    entries = {}
    swatches = {}

    builtin_presets = _load_theme_presets()
    user_presets = _load_theme_user_presets()

    for key in themes.COLOR_KEYS:
        label = color_labels[key]
        tk.Label(parent, text=label, bg=parent["bg"], fg=FG,
                 font=BODY_FONT).pack(anchor="w", padx=pad, pady=(6, 2))

        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

        entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                          font=BODY_FONT, relief="flat",
                          highlightthickness=1,
                          highlightbackground=INPUT_BORDER,
                          highlightcolor=ACCENT)
        entry.insert(0, current[key])
        entry.pack(side="left", fill="x", expand=True, ipady=8,
                    padx=(0, 6))
        entries[key] = entry

        swatch = tk.Label(row, bg=current[key], width=3, height=1,
                           relief="flat", highlightthickness=1,
                           highlightbackground=BORDER, cursor="hand2")
        swatch.pack(side="left", padx=(0, 6))
        swatches[key] = swatch

        def update_swatch(event=None, ent=entry, s=swatch):
            val = ent.get().strip()
            if len(val) == 7 and val.startswith("#"):
                try:
                    int(val[1:], 16)
                    s.configure(bg=val)
                except ValueError:
                    pass

        entry.bind("<KeyRelease>", update_swatch)

        def open_picker(event=None, k=key, e=entry, s=swatch):
            pick_color(k, e, s)

        entry.bind("<Button-1>", open_picker)
        swatch.bind("<Button-1>", open_picker)

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def apply_colors(colors):
        merged = dict(themes.DEFAULTS)
        for key, val in colors.items():
            if key in themes.DEFAULTS and themes._valid_color(val):
                merged[key] = val.strip()
        themes.save_theme(merged)
        for key in themes.COLOR_KEYS:
            entries[key].delete(0, "end")
            entries[key].insert(0, merged[key])
            swatches[key].configure(bg=merged[key])
        try:
            status.configure(text="theme applied", fg=FG_DIM)
        except tk.TclError:
            pass
        app.reload_theme()

    def apply_preset(name, preset):
        colors = preset.get("colors", preset)
        if not isinstance(colors, dict):
            return
        apply_colors(colors)

    def open_preset_window():
        win = tk.Toplevel(parent)
        win.title("Theme Presets")
        win.configure(bg=BG)
        win.transient(parent)
        win.grab_set()

        container = tk.Frame(win, bg=BG)
        container.pack(fill="both", expand=True, padx=12, pady=12)

        tk.Label(container, text="Theme Presets", bg=BG, fg=FG,
                 font=("TkDefaultFont", 14, "bold")).pack(anchor="w", pady=(0, 8))

        canvas = tk.Canvas(container, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview,
                                  bg=SCROLLBAR, troughcolor=SCROLLBAR,
                                  activebackground=SCROLLBAR_HOVER, width=10)
        list_frame = tk.Frame(canvas, bg=BG)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def on_canvas_width(e):
            canvas.itemconfigure(canvas.find_all()[0], width=e.width)
        canvas.bind("<Configure>", on_canvas_width)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"
        def _on_mousewheel_linux(event):
            canvas.yview_scroll(-1 if event.num == 4 else 1, "units")
            return "break"
        canvas.bind("<MouseWheel>", _on_mousewheel)
        canvas.bind("<Button-4>", _on_mousewheel_linux)
        canvas.bind("<Button-5>", _on_mousewheel_linux)
        list_frame.bind("<MouseWheel>", _on_mousewheel)
        list_frame.bind("<Button-4>", _on_mousewheel_linux)
        list_frame.bind("<Button-5>", _on_mousewheel_linux)

        win.bind("<MouseWheel>", _on_mousewheel)
        win.bind("<Button-4>", _on_mousewheel_linux)
        win.bind("<Button-5>", _on_mousewheel_linux)
        container.bind("<MouseWheel>", _on_mousewheel)
        container.bind("<Button-4>", _on_mousewheel_linux)
        container.bind("<Button-5>", _on_mousewheel_linux)

        if user_presets:
            tk.Label(list_frame, text="Your Presets", bg=BG, fg=ACCENT,
                     font=("TkDefaultFont", 12, "bold")).pack(anchor="w", pady=(0, 4))
            for name in sorted(user_presets.keys()):
                preset = user_presets[name]
                row = tk.Frame(list_frame, bg=BG)
                row.pack(fill="x", pady=2)
                btn = tk.Button(row, text=name, bg=BG_ACTIVE, fg=FG,
                                font=BODY_FONT, relief="flat", anchor="w",
                                padx=12, pady=8, cursor="hand2",
                                command=lambda n=name, p=preset: apply_and_close(n, p))
                btn.pack(side="left", fill="x", expand=True)
                btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=BORDER))
                btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=BG_ACTIVE))
                del_btn = tk.Button(row, text="✕", bg=BG_ACTIVE, fg=FG,
                                    font=("TkDefaultFont", 10), relief="flat",
                                    padx=8, pady=4, cursor="hand2",
                                    command=lambda n=name: delete_preset(n, row))
                del_btn.pack(side="right", padx=(8, 0))
                del_btn.bind("<Enter>", lambda e, b=del_btn: b.configure(fg=ERROR))
                del_btn.bind("<Leave>", lambda e, b=del_btn: b.configure(fg=FG))

        def delete_preset(n, row):
            user_presets.pop(n, None)
            _save_theme_user_presets(user_presets)
            row.destroy()
            try:
                status.configure(text=f"Deleted preset '{n}'", fg=FG_DIM)
            except tk.TclError:
                pass

        def apply_and_close(n, p):
            apply_preset(n, p)
            win.destroy()

        if builtin_presets:
            separator = tk.Frame(list_frame, bg=BORDER, height=1)
            separator.pack(fill="x", pady=8)
            tk.Label(list_frame, text="Built-in Presets", bg=BG, fg=FG_DIM,
                     font=("TkDefaultFont", 12, "bold")).pack(anchor="w", pady=(0, 4))
            for name in sorted(builtin_presets.keys()):
                btn = tk.Button(list_frame, text=name, bg=BG_ACTIVE, fg=FG,
                                font=BODY_FONT, relief="flat", anchor="w",
                                padx=12, pady=8, cursor="hand2", wraplength=500, justify="left",
                                command=lambda n=name, p=builtin_presets[name]: apply_and_close(n, p))
                btn.pack(fill="x", pady=2)
                btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=BORDER))
                btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=BG_ACTIVE))

        _fit(win, 600, 500)

    def save_as_preset():
        name_win = tk.Toplevel(parent)
        name_win.title("Save as Preset")
        name_win.configure(bg=BG)
        name_win.transient(parent)
        name_win.grab_set()

        tk.Label(name_win, text="Preset name:", bg=BG, fg=FG, font=BODY_FONT).pack(anchor="w", padx=12, pady=(12, 4))
        name_var = tk.StringVar()
        name_entry = tk.Entry(name_win, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                               font=BODY_FONT, relief="flat", highlightthickness=1,
                               highlightbackground=INPUT_BORDER, highlightcolor=ACCENT,
                               textvariable=name_var)
        name_entry.pack(fill="x", padx=12, pady=(0, 12), ipady=6)
        name_entry.focus_set()

        def do_save():
            name = name_var.get().strip()
            if not name:
                return
            colors = {}
            for key in themes.COLOR_KEYS:
                val = entries[key].get().strip()
                if len(val) == 7 and val.startswith("#"):
                    try:
                        int(val[1:], 16)
                        colors[key] = val
                    except ValueError:
                        pass
            if not colors:
                return
            user_presets[name] = {"description": "Custom preset", "colors": colors}
            _save_theme_user_presets(user_presets)
            try:
                status.configure(text=f"Saved preset '{name}'", fg=FG_DIM)
            except tk.TclError:
                pass
            name_win.destroy()

        btn_row = tk.Frame(name_win, bg=BG)
        btn_row.pack(fill="x", padx=12, pady=(0, 12))
        app.make_button(btn_row, "Save", command=do_save).pack(side="right", padx=(8, 0))
        app.make_button(btn_row, "Cancel", command=name_win.destroy, bg=ERROR, fg="#0a0a0a").pack(side="right")

        _fit(name_win, 350, 150)

    def save_colors():
        colors = {}
        for key in themes.COLOR_KEYS:
            val = entries[key].get().strip()
            if themes._valid_color(val):
                colors[key] = val
        apply_colors(colors)

    def restore_default():
        themes.save_theme(dict(themes.DEFAULTS))
        for key in themes.COLOR_KEYS:
            entries[key].delete(0, "end")
            entries[key].insert(0, themes.DEFAULTS[key])
            swatches[key].configure(bg=themes.DEFAULTS[key])
        try:
            status.configure(text="default theme restored", fg=FG_DIM)
        except tk.TclError:
            pass
        app.reload_theme()

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", padx=pad, pady=(0, 6))

    app.make_button(btn_row, "Save", command=save_colors).pack(side="left", padx=(0, 8))
    app.make_button(btn_row, "Browse presets", command=open_preset_window).pack(side="left", padx=(0, 8))
    app.make_button(btn_row, "Save as preset", command=save_as_preset).pack(side="left", padx=(0, 8))
    app.make_button(btn_row, "Restore default", command=restore_default, bg=ERROR, fg="#0a0a0a").pack(side="left")

def build_emojipicker(app, parent, pad):
    tk.Label(parent, text="Emoji font", bg=parent["bg"],
             fg=FG, font=BODY_FONT).pack(anchor="w", padx=pad, pady=(0, 2))

    preset_names = emoji.list_presets()
    selected_font = tk.StringVar()

    list_frame = tk.Frame(parent, bg=BG, highlightthickness=1,
                           highlightbackground=BORDER)
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    canvas = tk.Canvas(list_frame, bg=BG, highlightthickness=0, height=200)
    scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=canvas.yview,
                              bg=SCROLLBAR, troughcolor=SCROLLBAR,
                              activebackground=SCROLLBAR_HOVER)
    inner = tk.Frame(canvas, bg=BG)

    inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def on_canvas_width(e):
        canvas.itemconfigure(canvas.find_all()[0], width=e.width)
    canvas.bind("<Configure>", on_canvas_width)

    font_buttons = []

    def select_font(name, path):
        selected_font.set(path)
        for btn, bname in font_buttons:
            if bname == name:
                btn.configure(bg=ACCENT, fg="#0a0a0a")
            else:
                btn.configure(bg=BG_ACTIVE, fg=FG)

    custom_row = tk.Frame(inner, bg=BG_ACTIVE, pady=6, padx=8)
    custom_row.pack(fill="x", padx=4, pady=2)

    tk.Label(custom_row, text="Custom file:", bg=BG_ACTIVE, fg=FG_DIM,
             font=("TkDefaultFont", 11)).pack(side="left", padx=(0, 6))

    custom_entry = tk.Entry(custom_row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                             font=("TkDefaultFont", 11), relief="flat",
                             highlightthickness=1,
                             highlightbackground=INPUT_BORDER,
                             highlightcolor=ACCENT)
    custom_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))

    def browse_custom(event=None):
        chosen = filedialog.askopenfilename(
            title="Choose an emoji font file",
            filetypes=[("Font files", "*.ttf"), ("All files", "*.*")]
        )
        if chosen:
            custom_entry.delete(0, "end")
            custom_entry.insert(0, chosen)
            select_font("", chosen)

    browse_btn = tk.Label(custom_row, text="browse", bg=ACCENT, fg="#0a0a0a",
                           font=("TkDefaultFont", 11), cursor="hand2",
                           padx=8, pady=2)
    browse_btn.pack(side="left")
    browse_btn.bind("<Button-1>", browse_custom)

    for name in preset_names:
        font_path = emoji.get_preset_path(name)
        if not font_path:
            continue

        row = tk.Frame(inner, bg=BG_ACTIVE, pady=6, padx=8)
        row.pack(fill="x", padx=4, pady=2)

        btn = tk.Label(row, text=name, bg=BG_ACTIVE, fg=FG,
                        font=("TkDefaultFont", 12), cursor="hand2",
                        anchor="w")
        btn.pack(side="left", fill="x", expand=True)

        font_buttons.append((btn, name))
        btn.bind("<Button-1>", lambda e, n=name, p=font_path: select_font(n, p))
        row.bind("<Button-1>", lambda e, n=name, p=font_path: select_font(n, p))

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def apply_emoji_font():
        path = selected_font.get()
        if not path:
            path = custom_entry.get().strip()
        if not path:
            status.configure(text="select an emoji font first", fg=ERROR)
            return
        try:
            replaced = emoji.apply_emoji(path)
        except FileNotFoundError as e:
            status.configure(text=str(e), fg=ERROR)
            return
        if not replaced:
            status.configure(text="no emoji font found to replace", fg=ERROR)
            return
        emoji.save_installed_emoji(path)
        status.configure(text=f"Replaced {len(replaced)} emoji file(s).", fg=FG_DIM)

    app.make_button(parent, "Apply emoji font", command=apply_emoji_font
                     ).pack(anchor="w", padx=pad, pady=(0, 6))

    def restore_default():
        removed = emoji.restore_emoji()
        if removed:
            status.configure(text="default emoji fonts are restored", fg=FG_DIM)
        else:
            status.configure(text="no custom emoji font to restore", fg=ERROR)

    app.make_button(parent, "Restore default emoji", command=restore_default,
                     bg=ERROR, fg="#0a0a0a"
                     ).pack(anchor="w", padx=pad, pady=(0, 6))

    tk.Label(parent,
             text=("NOTE: If Sober updates and removes your emoji font, reopen Lution and we'll reapply it automatically"),
             bg=parent["bg"], fg=FG_DIM, font=("TkDefaultFont", 10),
             anchor="w", wraplength=500, justify="left"
             ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_modmanager(app, parent, pad):
    mods.ensure_dirs()

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    mod_listbox = tk.Listbox(list_frame, bg=BG, fg=FG,
                               selectbackground=ACCENT, selectforeground="#0a0a0a",
                               font=BODY_FONT, relief="flat", height=8,
                               highlightthickness=1,
                               highlightbackground=INPUT_BORDER,
                               highlightcolor=ACCENT)
    mod_listbox.pack(fill="x", ipady=4)

    def refresh_list():
        mod_listbox.delete(0, tk.END)
        for mod in mods.list_mods():
            mod_listbox.insert(tk.END, mod.stem)

    def import_mod():
        chosen = filedialog.askopenfilename(
            title="Select Mod Archive",
            filetypes=[("ZIP Archives", "*.zip"), ("All Files", "*.*")]
        )
        if chosen:
            try:
                dest = mods.import_mod(chosen)
                status.configure(text=f"Imported: {dest.name}. Click install to make it work in Sober", fg=FG_DIM)
                refresh_list()
            except Exception as e:
                status.configure(text=str(e), fg=ERROR)

    def install_selected():
        sel = mod_listbox.curselection()
        if not sel:
            status.configure(text="select a mod by clicking on the mod's name or import one", fg=ERROR)
            return
        name = mod_listbox.get(sel[0])
        mod_path = mods.MODS_DIR / f"{name}.zip"
        conflicts = mods.check_mod_conflicts(mod_path)
        if conflicts:
            first = conflicts[0]
            msg = (f"Overlaps another mod on {len(conflicts)} file(s), "
                   f"e.g. {first}. ")
        else:
            msg = ""
        ok, result = mods.install_mod(mod_path)
        status.configure(text=msg + result,
                         fg=FG_DIM if ok else ERROR)

    def remove_selected():
        sel = mod_listbox.curselection()
        if not sel:
            status.configure(text="select a mod first by clicking on it (delete all mods clears the entire overlay)", fg=ERROR)
            return
        name = mod_listbox.get(sel[0])
        mod_path = mods.MODS_DIR / f"{name}.zip"
        mods.delete_mod(mod_path)
        status.configure(text=f"Deleted: {name} from mod manager. click delete all mods to fully remove the mod.", fg=FG_DIM)
        refresh_list()

    def cleanup_all():
        win = tk.Toplevel(app, bg=BG)
        win.title("Delete all mods")
        _fit(win, 440, 220)
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="Delete all mod content from Sober?",
                 bg=BG, fg=FG, font=BODY_FONT,
                 anchor="w").pack(anchor="w", padx=16, pady=(16, 8))

        tk.Label(win, text="this removes mod files from the overlay.\nyour custom cursors, fonts and emoji fonts won't be deleted",
                 bg=BG, fg=FG_DIM, font=("TkDefaultFont", 10),
                 anchor="w", justify="left", wraplength=380).pack(anchor="w", padx=16, pady=(0, 10))

        also_var = tk.BooleanVar(value=False)
        cb = tk.Checkbutton(win, text="also delete cursors, fonts and emoji fonts",
                             variable=also_var, bg=BG, fg=FG,
                             font=("TkDefaultFont", 10),
                             selectcolor=BG_ACTIVE, activebackground=BG,
                             activeforeground=FG, highlightthickness=0)
        cb.pack(anchor="w", padx=16, pady=(0, 10))

        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack(anchor="w", padx=16, pady=(0, 16))

        def confirm():
            include = also_var.get()
            removed = mods.remove_mod_content(include_custom=include)
            if removed:
                status.configure(
                    text=f"Removed: {', '.join(removed)} from overlay.", fg=FG_DIM)
            else:
                status.configure(text="Nothing to clean up vro", fg=FG_DIM)
            win.destroy()

        app.make_button(btn_row, "Delete", command=confirm,
                          bg=ERROR, fg="#0a0a0a", padx=12, pady=6
                          ).pack(side="left", padx=(0, 8))
        app.make_button(btn_row, "Cancel", command=win.destroy,
                          padx=12, pady=6).pack(side="left")

    app.make_button(btn_row, "Import mod", command=import_mod
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Install mod", command=install_selected
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Delete mod", command=remove_selected,
                     bg=ERROR, fg="#0a0a0a"
                     ).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Delete all mods from Sober", command=cleanup_all,
                     bg=BG_SIDEBAR, fg=FG_DIM
                     ).pack(side="left")

    def on_page_shown(page_name):
        if page_name == "Mods":
            refresh_list()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    refresh_list()

    def open_guide():
        win = tk.Toplevel(app, bg=BG)
        win.title("mods")
        _fit(win, 560, 460)
        win.configure(bg=BG)
        win.resizable(False, False)

        guide_frame = tk.Frame(win, bg=BG_SIDEBAR, highlightthickness=1,
                                highlightbackground=BORDER)
        guide_frame.pack(fill="both", expand=True, padx=0, pady=(0, 0))

        guide_box = tk.Text(guide_frame, bg=INPUT_BG, fg=INPUT_FG,
                         font=("TkDefaultFont", 11), relief="flat",
                         highlightthickness=0, wrap="word",
                         padx=10, pady=10,
                         width=64, height=20)
        guide_box.pack(side="left", fill="both", expand=True)

        guide_text = (
            "## HOW MODS WORK\n"
            "\n"
            "when importing a mod, you need to select a .zip file "
            "containing any of these folders:\n"
            "  * content\n"
            "  * ExtraContent\n"
            "  * PlatformContent\n"
            "  * android\n"
            "\n"
            "when installing a mod, you have to first select a mod in "
            "the mods list and then click install mod, which will be "
            "installed to sober\n"
            "\n"
            "when deleting a mod, you have to select a mod in the list "
            "and then click delete mod\n"
            "NOTE: it will only remove it from lution, NOT sober. "
            "click 'delete all mods from sober' to do so\n"
            "\n"
            "## CONFLICTS\n"
            "\n"
            "two mods clash when they change the SAME file. whoever you "
            "install LAST wins that file.\n"
            "\n"
            "example: mod 1 changes your cursor AND font, mod 2 only "
            "changes your cursor.\n"
            "install mod 1 first, then mod 2.\n"
            "now you have mod 2's cursor (it overwrote mod 1's) and "
            "mod 1's font (mod 2 doesn't touch fonts).\n"
            "\n"
            "in short: the mod you install LAST gets priority on any "
            "shared files.\n"
        )
        guide_box.insert("1.0", guide_text)
        guide_box.configure(state="disabled")


    app.make_button(parent, "What the fuck do I do?", command=open_guide,
                     bg=BG_SIDEBAR, fg=FG_DIM, padx=14, pady=8
                     ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_modconflicts(app, parent, pad):
    conflict_list = tk.Frame(parent, bg=parent["bg"])
    conflict_list.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def scan():
        for w in conflict_list.winfo_children():
            w.destroy()

        conflicts = mods.scan_all_conflicts()

        if not conflicts:
            tk.Label(conflict_list, text="no conflicts found",
                     bg=parent["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10)).pack(anchor="w")
            status.configure(text="", fg=FG_DIM)
            return

        total = sum(len(v) for v in conflicts.values())
        status.configure(
            text=f"{len(conflicts)} conflict(s) found ({total} file(s) overlapping)",
            fg=ERROR)

        for (a, b), files in conflicts.items():
            pair = tk.Frame(conflict_list, bg=BG_ACTIVE, highlightthickness=1,
                             highlightbackground=ERROR)
            pair.pack(anchor="w", fill="x", pady=(0, 6))

            tk.Label(pair, text=f"{a}  <->  {b}",
                     bg=BG_ACTIVE, fg=ERROR,
                     font=("TkDefaultFont", 11, "bold"),
                     anchor="w").pack(anchor="w", padx=8, pady=(6, 2))

            for f in files[:10]:
                tk.Label(pair, text=f"  {f}",
                         bg=BG_ACTIVE, fg=FG_DIM,
                         font=("TkDefaultFont", 9),
                         anchor="w").pack(anchor="w", padx=8)
            if len(files) > 10:
                tk.Label(pair, text=f"  ... and {len(files) - 10} more",
                         bg=BG_ACTIVE, fg=FG_DIM,
                         font=("TkDefaultFont", 9),
                         anchor="w").pack(anchor="w", padx=8, pady=(0, 4))

    app.make_button(parent, "Scan for conflicts", command=scan
                     ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_soundmods(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    sound_entries = {}

    for file_name in sound_mods.SOUND_STATES:
        tk.Label(parent, text=file_name, bg=parent["bg"],
                 fg=FG, font=BODY_FONT).pack(anchor="w", padx=pad,
                                              pady=(6, 2))

        row = tk.Frame(parent, bg=parent["bg"])
        row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

        entry = tk.Entry(row, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG,
                          font=BODY_FONT, relief="flat",
                          highlightthickness=1,
                          highlightbackground=INPUT_BORDER,
                          highlightcolor=ACCENT)
        entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 6))
        sound_entries[file_name] = entry

        def browse_sound(e=entry):
            chosen = filedialog.askopenfilename(
                title="Choose a sound file",
                filetypes=[("Audio files", "*.ogg *.mp3 *.wav *.flac"),
                           ("All files", "*.*")]
            )
            if chosen:
                e.delete(0, "end")
                e.insert(0, chosen)

        app.make_button(row, "browse", command=browse_sound,
                          padx=14, pady=8).pack(side="left")

    def apply_sounds_action():
        sounds_dict = {}
        for name, entry in sound_entries.items():
            path = entry.get().strip()
            if path:
                sounds_dict[name] = path
        if not sounds_dict:
            status.configure(text="pick atleast one sound file first", fg=ERROR)
            return
        applied = sound_mods.apply_sounds(sounds_dict)
        sound_mods.save_installed_sounds(sounds_dict)
        status.configure(text=f"Applied {len(applied)} sound file(s).",
                         fg=FG_DIM)

    app.make_button(parent, "Apply sounds", command=apply_sounds_action
                      ).pack(anchor="w", padx=pad, pady=(0, 6))

    def restore_default():
        removed = sound_mods.restore_sounds()
        if removed:
            status.configure(text="default sounds restored", fg=FG_DIM)
        else:
            status.configure(text="no custom sounds to restore", fg=ERROR)

    app.make_button(parent, "Restore default sounds", command=restore_default,
                      bg=ERROR, fg="#0a0a0a"
                      ).pack(anchor="w", padx=pad, pady=(0, 14))

def refresh_home_widgets():
    for loader in list(_home_refreshors):
        try:
            loader()
        except Exception as e:
            log.warning(f"Could not refresh home widget: {e}")


def _build_game_row(app, parent, pad, title, kind):
    import math
    import threading
    from tkinter import font as tkfont

    import accounts
    import bootstrapper
    import log

    def shade(color, delta):
        try:
            r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        except (TypeError, ValueError):
            return color
        lum = (r * 299 + g * 587 + b * 114) // 1000
        step = delta if lum < 128 else -delta
        return "#{:02x}{:02x}{:02x}".format(
            max(0, min(255, r + step)),
            max(0, min(255, g + step)),
            max(0, min(255, b + step)))

    ROW_BG = BG_ACTIVE
    TILE_BG = shade(BG_ACTIVE, 16)
    ROW_TEXT = FG
    ROW_DIM = FG_DIM
    PLAY_BG = ACCENT
    try:
        PLAY_HOVER = "#{:02x}{:02x}{:02x}".format(
            min(255, int(ACCENT[1:3], 16) + 24),
            min(255, int(ACCENT[3:5], 16) + 24),
            min(255, int(ACCENT[5:7], 16) + 24))
    except (TypeError, ValueError):
        PLAY_HOVER = ACCENT
    ARROW_BG = TILE_BG

    PAD_X = 18
    HEADER_H = 48
    ICON_W = 150
    NAME_Y = ICON_W + 8
    PLAY_Y = ICON_W + 44
    PLAY_H = 36
    TILE_H = PLAY_Y + PLAY_H + 8
    GAP = 14
    TILE_W = ICON_W
    COLLAPSED_H = HEADER_H + TILE_H + 14

    name_font = ("TkDefaultFont", 10)
    measure_font = tkfont.Font(font=name_font)

    holder = {"photos": {}, "labels": {}}
    state = {"games": [], "loading": True, "error": None,
             "offset": 0, "hover": -1, "expanded": False,
             "height": COLLAPSED_H, "width": 0,
             "tile_boxes": [], "arrows": [], "hover_items": {},
             "icon_items": {}, "icon_after": None, "requested": set(),
             "see_all_box": None, "refresh_box": None, "press": None,
             "dragged": False, "load_id": 0, "retry_button": None}

    canvas = tk.Canvas(parent, bg=parent["bg"], highlightthickness=0,
                       height=COLLAPSED_H)
    canvas.pack(anchor="w", fill="x", padx=pad, pady=(0, 14))

    def get_label(uid, name):
        if uid not in holder["labels"]:
            holder["labels"][uid] = "\n".join(wrap_lines(name, ICON_W))
        return holder["labels"][uid]

    def fit_line(text):
        while text and measure_font.measure(text + "…") > ICON_W:
            text = text[:-1]
        return text.rstrip() + "…" if text else "…"

    def wrap_lines(text, width, max_lines=2):
        words = str(text or "Experience").split()
        lines, cur, truncated = [], "", False
        for word in words:
            trial = f"{cur} {word}".strip()
            if not cur or measure_font.measure(trial) <= width:
                cur = trial
            elif len(lines) + 1 < max_lines:
                lines.append(cur)
                cur = word
            else:
                truncated = True
                break
        if cur:
            lines.append(fit_line(cur)
                         if truncated or measure_font.measure(cur) > width else cur)
        return lines or ["Experience"]

    def draw_tile(x, y, game, hovered, idx):
        uid = game.get("universe_id")
        bg_id = canvas.create_rectangle(x - 4, y - 4, x + ICON_W + 4,
                                        y + TILE_H + 2,
                                        fill=TILE_BG if hovered else ROW_BG,
                                        outline="")
        canvas.create_rectangle(x, y, x + ICON_W, y + ICON_W,
                                fill=TILE_BG, outline="")

        initial = str(game.get("name") or "?")[:1].upper()
        canvas.create_text(x + ICON_W // 2, y + ICON_W // 2,
                           text=initial, fill=ROW_DIM,
                           font=("TkDefaultFont", 36, "bold"),
                           tags="tile")
        img = holder["photos"].get(uid)
        img_id = canvas.create_image(x, y, anchor="nw", tags="tile")
        if img:
            canvas.itemconfigure(img_id, image=img)
        state["icon_items"].setdefault(uid, []).append(img_id)

        canvas.create_text(x, y + NAME_Y, anchor="nw", tags="tile",
                           fill=ROW_TEXT, font=name_font,
                           text=get_label(uid, game.get("name")))

        bx0, by0 = x, y + PLAY_Y
        play_id = canvas.create_rectangle(bx0, by0, bx0 + ICON_W,
                                          by0 + PLAY_H,
                                          fill=PLAY_HOVER if hovered else PLAY_BG,
                                          outline="", tags="tile")
        px, py = bx0 + ICON_W // 2, by0 + PLAY_H // 2
        canvas.create_polygon(px - 7, py - 10, px - 7, py + 10,
                              px + 11, py, fill=BUTTON_FG, outline="",
                              tags="tile")
        state["hover_items"][idx] = (bg_id, play_id)

    def draw():
        if not canvas.winfo_exists():
            return
        state["tile_boxes"] = []
        state["arrows"] = []
        state["hover_items"] = {}
        state["icon_items"] = {}
        state["see_all_box"] = None
        state["refresh_box"] = None
        canvas.delete("all")
        old_retry = state.get("retry_button")
        if old_retry is not None and old_retry.winfo_exists():
            if state["games"] or state["loading"]:
                old_retry.destroy()
                state["retry_button"] = None

        real_w = canvas.winfo_width()
        state["width"] = real_w
        w = max(real_w, 420)
        games = state["games"]
        expanded = state["expanded"]
        if not games and not state["loading"]:
            height = HEADER_H + 112
        else:
            rows = 1
            cols = 1
            if expanded and games:
                cols = max(1, (w - 2 * PAD_X + GAP) // (TILE_W + GAP))
                rows = max(1, math.ceil(len(games) / cols))
            height = HEADER_H + rows * (TILE_H + 6) + 8
        if height != state["height"]:
            state["height"] = height
            canvas.configure(height=height)

        canvas.create_rectangle(0, 0, w, height, fill=ROW_BG, outline="")
        canvas.create_text(PAD_X, 20, anchor="nw", text=title,
                           fill=ROW_TEXT,
                           font=("TkDefaultFont", 16, "bold"))

        if games and state["error"]:
            canvas.create_text(PAD_X + 100, 25, anchor="nw",
                               text=state["error"][:64],
                               fill=ROW_DIM,
                               font=("TkDefaultFont", 10))

        if games:
            see_all = "Show Less" if expanded else "See All  ›"
            canvas.create_text(w - 18, 24, anchor="ne", text=see_all,
                               fill=ROW_DIM,
                               font=("TkDefaultFont", 11, "bold"),
                               tags="see_all")
            state["see_all_box"] = (w - 110, 6, w - 8, 40)

        y = HEADER_H
        if state["loading"]:
            for i in range(6):
                x = PAD_X - state["offset"] + i * (TILE_W + GAP)
                if x > w or x + ICON_W < 0:
                    continue
                canvas.create_rectangle(x, y, x + ICON_W, y + ICON_W,
                                        fill=TILE_BG, outline="")
                canvas.create_rectangle(x, y + NAME_Y,
                                        x + ICON_W - 24, y + NAME_Y + 10,
                                        fill=TILE_BG, outline="")
                canvas.create_rectangle(x, y + PLAY_Y, x + ICON_W,
                                        y + PLAY_Y + PLAY_H,
                                        fill=PLAY_BG, outline="")
            return

        if not games:
            msg = state["error"] or f"No {title} games yet"
            canvas.create_text(PAD_X, y + 16, anchor="nw", text=msg,
                               fill=ROW_DIM, font=("TkDefaultFont", 11),
                               width=max(200, w - 2 * PAD_X),
                               justify="left")
            retry = state.get("retry_button")
            if retry is None or not retry.winfo_exists():
                retry = app.make_button(canvas, "Retry",
                                       command=lambda: load(refresh=True),
                                       padx=8, pady=2)
                state["retry_button"] = retry
            retry.place(in_=canvas, x=PAD_X - 8, y=y + 70)
            state["hover"] = -1
            return

        total_w = 2 * PAD_X + len(games) * TILE_W + (len(games) - 1) * GAP
        max_offset = max(0, total_w - w)
        state["offset"] = max(0, min(state["offset"], max_offset))

        for idx, game in enumerate(games):
            if expanded:
                x = PAD_X + (idx % cols) * (TILE_W + GAP)
                ty = y + (idx // cols) * (TILE_H + 6)
            else:
                x = PAD_X - state["offset"] + idx * (TILE_W + GAP)
                ty = y
                if x > w or x + ICON_W < 0:
                    continue
            draw_tile(x, ty, game, hovered=(idx == state["hover"]), idx=idx)
            state["tile_boxes"].append(
                (x - 4, ty - 4, x + ICON_W + 4, ty + TILE_H + 2, idx))

        if not expanded and max_offset > 0:
            arrow_y = HEADER_H + TILE_H // 2
            if state["offset"] > 0:
                _draw_arrow("left", 26, arrow_y)
            if state["offset"] < max_offset:
                _draw_arrow("right", w - 26, arrow_y)
        schedule_icons()

    def _draw_arrow(side, cx, cy):
        r = 18
        canvas.create_rectangle(cx - r, cy - r, cx + r, cy + r,
                                fill=ARROW_BG, outline="", tags="arrow")
        canvas.create_text(cx, cy - 1,
                           text="‹" if side == "left" else "›",
                           fill=ROW_TEXT,
                           font=("TkDefaultFont", 20, "bold"),
                           tags="arrow")
        state["arrows"].append((side, cx - r, cy - r, cx + r, cy + r))

    def hit(box, x, y):
        return box is not None and box[0] <= x <= box[2] and box[1] <= y <= box[3]

    def tile_at(x, y):
        for bx0, by0, bx1, by1, idx in state["tile_boxes"]:
            if bx0 <= x <= bx1 and by0 <= y <= by1:
                return idx
        return -1

    def set_hover(hover):
        old = state["hover"]
        if old == hover:
            return
        items = state["hover_items"]
        if old in items:
            bg_id, play_id = items[old]
            canvas.itemconfigure(bg_id, fill=ROW_BG)
            canvas.itemconfigure(play_id, fill=PLAY_BG)
        if hover in items:
            bg_id, play_id = items[hover]
            canvas.itemconfigure(bg_id, fill=TILE_BG)
            canvas.itemconfigure(play_id, fill=PLAY_HOVER)
        state["hover"] = hover

    def on_motion(e):
        hover = tile_at(e.x, e.y)
        interactive = hover >= 0 or any(hit(a[1:], e.x, e.y)
                                        for a in state["arrows"]) \
            or hit(state["see_all_box"], e.x, e.y) \
            or hit(state["refresh_box"], e.x, e.y)
        canvas.configure(cursor="hand2" if interactive else "")
        set_hover(hover)

    def on_press(e):
        state["press"] = (e.x, e.y, state["offset"])
        state["dragged"] = False

    def on_drag(e):
        press = state["press"]
        if not press or state["expanded"] or not state["games"]:
            return
        dx = e.x - press[0]
        if abs(dx) > 6:
            state["dragged"] = True
            state["offset"] = max(0, press[2] - dx)
            state["hover"] = -1
            draw()

    def on_release(e):
        press = state["press"]
        state["press"] = None
        dragged = state["dragged"]
        state["dragged"] = False
        if dragged:
            return

        for side, x0, y0, x1, y1 in state["arrows"]:
            if hit((x0, y0, x1, y1), e.x, e.y):
                step = 2 * (TILE_W + GAP)
                state["offset"] += -step if side == "left" else step
                state["hover"] = -1
                draw()
                return

        if hit(state["see_all_box"], e.x, e.y):
            state["expanded"] = not state["expanded"]
            state["offset"] = 0
            state["hover"] = -1
            draw()
            return

        if hit(state["refresh_box"], e.x, e.y):
            load(refresh=True)
            return

        idx = tile_at(e.x, e.y)
        if idx < 0:
            return
        game = state["games"][idx]
        place_id = game.get("place_id")
        if not place_id:
            return
        log.info(f"{title}: launching {game.get('name')} ({place_id})")
        bootstrapper.open_in(
            app, url=f"roblox://experiences/start?placeId={place_id}")

    def on_configure(e):
        if e.width != state["width"]:
            draw()

    canvas.bind("<Configure>", on_configure)
    canvas.bind("<Motion>", on_motion)
    canvas.bind("<Leave>", lambda e: set_hover(-1))
    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        canvas.bind(event, lambda e: schedule_icons(250))

    def visible_uids():
        w = canvas.winfo_width() or 420
        uids = []
        for bx0, by0, bx1, by1, idx in state["tile_boxes"]:
            if bx1 < -ICON_W or bx0 > w + ICON_W:
                continue
            game = state["games"][idx]
            uid = game.get("universe_id")
            if uid and uid not in holder["photos"] \
                    and uid not in state["requested"]:
                uids.append(uid)
        return uids

    def load_visible_icons():
        state["icon_after"] = None
        uids = visible_uids()
        if not uids:
            return
        state["requested"].update(uids)
        load_icons(uids, state["load_id"])

    def schedule_icons(delay=700):
        if state["icon_after"] is not None:
            try:
                app.after_cancel(state["icon_after"])
            except tk.TclError:
                pass
        state["icon_after"] = app.after(delay, load_visible_icons)

    def load_icons(uids, load_id):
        uids = [u for u in uids if u and u not in holder["photos"]]
        if not uids:
            return

        def on_batch(batch):
            def apply():
                if load_id != state["load_id"] or not canvas.winfo_exists():
                    return
                changed = []
                for uid, path in batch.items():
                    uid = int(uid)
                    if not path:
                        continue
                    for game in state["games"]:
                        if game.get("universe_id") == uid \
                                and not game.get("icon"):
                            game["icon"] = path
                    try:
                        img = tk.PhotoImage(file=path)
                        if img.width() != ICON_W or img.height() != ICON_W:
                            factor = max(1, (max(img.width(), img.height())
                                             + ICON_W - 1) // ICON_W)
                            img = img.subsample(factor, factor)
                    except (tk.TclError, OSError):
                        continue
                    holder["photos"][uid] = img
                    changed.append((uid, img))
                for uid, img in changed:
                    for item_id in state["icon_items"].get(uid, ()):
                        canvas.itemconfigure(item_id, image=img)
            app.after(0, apply)

        try:
            accounts.download_game_icons(uids, on_batch=on_batch)
        except Exception as e:
            log.debug(f"{title} icon download failed: {e}")

    def load(refresh=False):
        state["loading"] = True
        state["error"] = None
        state["requested"].clear()
        state["load_id"] += 1
        load_id = state["load_id"]
        draw()

        def worker():
            try:
                games = accounts.omni_games(kind, refresh=refresh)
                err = None
            except Exception as e:
                log.warning(f"{title} row failed: {e}")
                games, err = [], str(e)

            def done():
                if load_id != state["load_id"] or not canvas.winfo_exists():
                    return
                state.update(loading=False, games=games, error=err,
                             offset=0, hover=-1)
                draw()

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def refresh_row():
        if canvas.winfo_exists():
            load(refresh=True)

    _home_refreshors.append(refresh_row)

    def _on_destroy(event):
        if event.widget is canvas:
            try:
                _home_refreshors.remove(refresh_row)
            except ValueError:
                pass

    canvas.bind("<Destroy>", _on_destroy, add="+")

    def on_page_shown(page_name):
        if page_name == "Home" and not state["games"] and not state["loading"]:
            load()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    load()


def build_continuerow(app, parent, pad):
    _build_game_row(app, parent, pad, "Continue", "continue")


def build_favouritesrow(app, parent, pad):
    _build_game_row(app, parent, pad, "Favourites", "favourites")


def build_recommendedrow(app, parent, pad):
    _build_game_row(app, parent, pad, "Recommended for You", "recommended")


def build_friends(app, parent, pad):
    import threading
    import accounts
    import log

    holder = {"images": []}
    frame = tk.Frame(parent, bg=parent["bg"])
    frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))
    body = tk.Frame(frame, bg=parent["bg"])
    body.pack(anchor="w", fill="x")

    def clear(target):
        for w in target.winfo_children():
            w.destroy()

    def friend_avatar(path):
        if not path:
            return None
        try:
            img = tk.PhotoImage(file=path)
        except tk.TclError:
            return None
        return _fit_icon(img, 75)

    from tkinter import font as tkfont

    base_font = tkfont.nametofont("TkDefaultFont")
    name_font = base_font.copy()
    name_font.configure(size=10, weight="bold")
    status_font = base_font.copy()
    status_font.configure(size=9)

    def fit_text(text, font, max_px):
        text = str(text)
        if font.measure(text) <= max_px:
            return text
        while text and font.measure(text + "…") > max_px:
            text = text[:-1]
        return text + "…"

    def confirm_join(name, game, url):
        win = tk.Toplevel(app, bg=BG)
        win.title("Join friend")
        win.transient(app)
        tk.Label(win, text=f"{name} is playing {game}, join them?",
                 bg=BG, fg=FG, font=BODY_FONT, wraplength=340,
                 justify="center").pack(anchor="n", padx=20, pady=(20, 16))
        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=20, pady=(0, 18))

        def yes():
            win.destroy()
            if url:
                bootstrapper.open_in(app, url=url)

        def no():
            win.destroy()

        app.make_button(row, "Yes", command=yes, padx=16, pady=6
                        ).pack(side="right", padx=(8, 0))
        app.make_button(row, "No", command=no, padx=16, pady=6
                        ).pack(side="right")
        _fit(win, 380, 150)
        win.resizable(False, False)
        win.update_idletasks()
        try:
            win.grab_set()
        except tk.TclError:
            pass

    def render_loading():
        clear(body)
        header = tk.Frame(body, bg=body["bg"])
        header.pack(anchor="w", fill="x", pady=(0, 4))
        tk.Label(header, text="Friends", bg=body["bg"], fg=FG,
                 font=("TkDefaultFont", 13, "bold"), anchor="w"
                 ).pack(side="left")
        tk.Label(body, text="loading friends...", bg=body["bg"],
                 fg=FG_DIM, font=("TkDefaultFont", 10)
                 ).pack(anchor="w", padx=4, pady=(0, 4))

    def render_friends(data):
        clear(body)
        friends = list(data.get("friends") or [])
        presence = data.get("presence") or {}
        avatars = data.get("avatars") or {}

        def rank(friend):
            kind = (presence.get(friend["id"]) or {}).get(
                "type", accounts.OFFLINE)
            return {accounts.IN_GAME: 0, accounts.ONLINE: 1}.get(kind, 2)

        friends.sort(key=lambda f: (rank(f), f["display_name"].lower()))

        header = tk.Frame(body, bg=body["bg"])
        header.pack(anchor="w", fill="x", pady=(0, 4))
        tk.Label(header, text=f"Friends ({len(friends)})", bg=body["bg"],
                 fg=FG, font=("TkDefaultFont", 13, "bold"), anchor="w"
                 ).pack(side="left")
        app.make_button(header, "Refresh",
                        command=refresh_home_widgets,
                        padx=8, pady=2).pack(side="right")

        if not friends:
            tk.Label(body, text="haha you have no friends L bozo",
                     bg=body["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10)).pack(anchor="w", padx=4)
            return

        rail_state = {"offset": 0, "max_offset": 0, "press": None,
                      "drag": False, "images": [], "cards": [],
                      "arrows": []}
        canvas = tk.Canvas(body, bg=body["bg"], highlightthickness=0,
                          height=150)
        canvas.pack(anchor="w", fill="x", pady=(2, 0))

        card_w = 128
        gap = 8
        avatar_size = 75
        rail_y = 4

        def draw_arrows():
            for item in canvas.find_withtag("arrow"):
                canvas.delete(item)
            rail_state["arrows"] = []
            if rail_state["max_offset"] <= 0:
                return
            w = max(canvas.winfo_width(), 420)
            arrow_y = 75
            if rail_state["offset"] > 0:
                canvas.create_rectangle(8, arrow_y - 18, 44, arrow_y + 18,
                                        fill=BG_ACTIVE, outline="",
                                        tags="arrow")
                canvas.create_text(26, arrow_y - 1, text="‹", fill=FG,
                                  font=("TkDefaultFont", 20, "bold"),
                                  tags="arrow")
                rail_state["arrows"].append((8, arrow_y - 18, 44,
                                            arrow_y + 18, "left"))
            if rail_state["offset"] < rail_state["max_offset"]:
                canvas.create_rectangle(w - 44, arrow_y - 18, w - 8,
                                        arrow_y + 18, fill=BG_ACTIVE,
                                        outline="", tags="arrow")
                canvas.create_text(w - 26, arrow_y - 1, text="›",
                                  fill=FG,
                                  font=("TkDefaultFont", 20, "bold"),
                                  tags="arrow")
                rail_state["arrows"].append((w - 44, arrow_y - 18, w - 8,
                                            arrow_y + 18, "right"))

        def draw():
            if not canvas.winfo_exists():
                return
            canvas.delete("all")
            rail_state["images"].clear()
            rail_state["cards"] = []
            rail_state["arrows"] = []
            w = max(canvas.winfo_width(), 420)
            total = len(friends) * card_w + max(0, len(friends) - 1) * gap
            rail_state["max_offset"] = max(0, total - w)
            rail_state["offset"] = max(0, min(rail_state["offset"],
                                             rail_state["max_offset"]))

            for idx, friend in enumerate(friends):
                x = 12 - rail_state["offset"] + idx * (card_w + gap)
                here = presence.get(friend["id"]) or {}
                label, kind = accounts.status_text(here)
                avatar_path = avatars.get(str(friend["id"]))
                avatar = friend_avatar(avatar_path) if avatar_path else None
                if avatar:
                    rail_state["images"].append(avatar)
                    canvas.create_image(
                        x + (card_w - avatar_size) // 2, rail_y,
                        image=avatar, anchor="nw", tags=("rail",))
                else:
                    ax = x + (card_w - avatar_size) // 2
                    canvas.create_text(ax + avatar_size // 2,
                                      rail_y + avatar_size // 2,
                                      text="?", fill=FG_DIM,
                                      font=("TkDefaultFont", 20, "bold"),
                                      tags=("rail",))

                location = here.get("location") or ""
                game_name = location or "Unknown game"
                name = fit_text(friend["display_name"] or friend["name"]
                                or "Friend", name_font, 120)
                if kind == accounts.IN_GAME:
                    status = fit_text(game_name, status_font, 120)
                else:
                    status = fit_text(label, status_font, 120)
                canvas.create_text(
                    x + card_w // 2, rail_y + avatar_size + 8,
                    text=name, fill=FG, font=name_font,
                    justify="center", tags=("rail",))
                canvas.create_text(
                    x + card_w // 2, rail_y + avatar_size + 32,
                    text=status,
                    fill=ACCENT if kind in (accounts.IN_GAME, accounts.ONLINE) else FG_DIM,
                    font=status_font, justify="center", tags=("rail",))

                if kind == accounts.IN_GAME:
                    url = accounts.join_url(here)

                    def join(target=url, who=friend["display_name"]):
                        if not target:
                            return
                        log.info(f"Friends: joining {who}")
                        bootstrapper.open_in(app, url=target)

                    rail_state["cards"].append(
                        (x, rail_y - 2, x + card_w, rail_y + 140,
                         url, friend["display_name"], game_name))

            draw_arrows()

        def on_configure(event):
            if event.width != rail_state.get("width"):
                rail_state["width"] = event.width
                draw()

        def hit(box, x, y):
            return box is not None and box[0] <= x <= box[2] \
                and box[1] <= y <= box[3]

        def on_motion(e):
            interactive = any(hit(b[0:4], e.x, e.y)
                              for b in rail_state["cards"] + rail_state["arrows"])
            canvas.configure(cursor="hand2" if interactive else "")

        def on_press(e):
            rail_state["press"] = (e.x, e.y, rail_state["offset"])
            rail_state["drag"] = False

        def on_drag(e):
            press = rail_state["press"]
            if not press:
                return
            dx = e.x - press[0]
            if abs(dx) <= 6:
                return
            rail_state["drag"] = True
            new_offset = max(0, min(press[2] - dx,
                                   rail_state["max_offset"]))
            delta = rail_state["offset"] - new_offset
            if delta:
                canvas.move("rail", delta, 0)
                rail_state["offset"] = new_offset
            draw_arrows()

        def on_release(e):
            rail_state["press"] = None
            dragged = rail_state["drag"]
            rail_state["drag"] = False
            if dragged:
                draw()
                return
            for box in rail_state["arrows"]:
                if hit(box[0:4], e.x, e.y):
                    step = 2 * (card_w + gap)
                    rail_state["offset"] = max(0, min(
                        rail_state["offset"] - step if box[4] == "left"
                        else rail_state["offset"] + step,
                        rail_state["max_offset"]))
                    draw()
                    return
            for box in rail_state["cards"]:
                if hit(box[0:4], e.x, e.y):
                    log.info(f"Friends: join requested for {box[5]}")
                    confirm_join(box[5], box[6], box[4])
                    return

        canvas.bind("<Configure>", on_configure)
        canvas.bind("<Motion>", on_motion)
        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        draw()

    state = {"loaded": False, "loading": False, "load_id": 0}

    def load(refresh=False):
        if state["loading"]:
            return
        state["loading"] = True
        load_id = state["load_id"] + 1
        state["load_id"] = load_id

        def worker():
            try:
                data = accounts.fetch_all(refresh=refresh)
                err = None
            except Exception as e:
                log.warning(f"Friends widget failed: {e}")
                data, err = None, str(e)

            def done():
                if load_id != state["load_id"] or not body.winfo_exists():
                    return
                state["loading"] = False
                if err:
                    state["loaded"] = False
                    clear(body)
                    row = tk.Frame(body, bg=body["bg"])
                    row.pack(anchor="w", fill="x", padx=4, pady=4)
                    tk.Label(row, text=f"Could not load friends: {err}",
                             bg=body["bg"], fg=ERROR,
                             font=("TkDefaultFont", 10), wraplength=560,
                             justify="left").pack(side="left", anchor="w")
                    app.make_button(row, "Retry",
                                    command=lambda: load(refresh=True),
                                    bg=BUTTON_BG, fg=BUTTON_FG,
                                    padx=8, pady=2).pack(side="right",
                                                         padx=(8, 0))
                    return
                state["loaded"] = True
                render_friends(data)

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def refresh():
        if body.winfo_exists():
            load(refresh=True)

    _home_refreshors.append(refresh)

    def _on_destroy(event):
        if event.widget is body:
            try:
                _home_refreshors.remove(refresh)
            except ValueError:
                pass

    body.bind("<Destroy>", _on_destroy, add="+")

    def on_page_shown(page_name):
        if page_name == "Home" and not state["loaded"] \
                and not state["loading"]:
            load()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    render_loading()
    load()


def build_friendsrow(app, parent, pad):
    build_friends(app, parent, pad)


def build_gamesbrowser(app, parent, pad):
    import math
    import threading
    from tkinter import font as tkfont

    import accounts
    import bootstrapper
    import log

    ALL_GENRES = "All Genres"
    ALL_MATURITY = "All Maturity"
    MIN_PLAYERS = {"Any Players": 0, "100+ Players": 100,
                   "1,000+ Players": 1000, "10,000+ Players": 10000,
                   "100,000+ Players": 100000}
    ORDERS = ("Default Order", "Most Playing", "Top Rated")
    COMMON_GENRES = ("Action", "Adventure", "Building", "Fighting", "Horror",
                     "Obby & Platformer", "Party & Casual", "RPG",
                     "Roleplay & Avatar Sim", "Shooter", "Shopping",
                     "Simulation", "Sports & Racing", "Strategy", "Survival",
                     "Town and City")

    def lighten(color, delta):
        try:
            r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        except (TypeError, ValueError):
            return color
        return "#{:02x}{:02x}{:02x}".format(
            min(255, r + delta), min(255, g + delta), min(255, b + delta))

    ROW_BG = BG_ACTIVE
    TILE_BG = lighten(BG_ACTIVE, 16)
    PLAY_BG = ACCENT
    PLAY_HOVER = lighten(ACCENT, 24)

    ICON_W = 150
    GAP = 14
    PAD_X = 14
    NAME_Y = ICON_W + 6
    PLAY_Y = ICON_W + 38
    PLAY_H = 34
    TILE_H = PLAY_Y + PLAY_H + 6

    name_font = ("TkDefaultFont", 10, "bold")
    measure_font = tkfont.Font(font=name_font)

    search_row = tk.Frame(parent, bg=parent["bg"])
    search_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))
    tk.Label(search_row, text="Search", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(side="left", padx=(0, 8))
    search_var = tk.StringVar()
    search_entry = tk.Entry(search_row, bg=INPUT_BG, fg=INPUT_FG,
                            insertbackground=INPUT_FG, font=BODY_FONT,
                            relief="flat", highlightthickness=1,
                            highlightbackground=INPUT_BORDER,
                            highlightcolor=ACCENT,
                            textvariable=search_var)
    search_entry.pack(side="left", fill="x", expand=True, ipady=6)
    app.make_button(search_row, "Search",
                    command=lambda: load(refresh=True),
                    padx=16, pady=6).pack(side="left", padx=(8, 0))

    filter_row = tk.Frame(parent, bg=parent["bg"])
    filter_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))
    sort_lookup = {label: key for key, label in accounts.GAME_SORTS}
    sort_var = tk.StringVar(value=accounts.GAME_SORTS[0][1])
    tk.Label(filter_row, text="Browse", bg=parent["bg"], fg=FG,
             font=("TkDefaultFont", 10)).pack(side="left", padx=(0, 6))
    sort_box = ttk.Combobox(filter_row, state="readonly",
                            font=("TkDefaultFont", 10), width=18,
                            values=[label for _key, label in accounts.GAME_SORTS],
                            textvariable=sort_var)
    sort_box.pack(side="left", padx=(0, 12))
    tk.Label(filter_row, text="Order", bg=parent["bg"], fg=FG,
             font=("TkDefaultFont", 10)).pack(side="left", padx=(0, 6))
    order_var = tk.StringVar(value=ORDERS[0])
    order_box = ttk.Combobox(filter_row, state="readonly",
                             font=("TkDefaultFont", 10), width=16,
                             values=ORDERS, textvariable=order_var)
    order_box.pack(side="left")

    filter_row2 = tk.Frame(parent, bg=parent["bg"])
    filter_row2.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))
    genre_var = tk.StringVar(value=ALL_GENRES)
    maturity_var = tk.StringVar(value=ALL_MATURITY)
    players_var = tk.StringVar(value="Any Players")
    tk.Label(filter_row2, text="Genre", bg=parent["bg"], fg=FG,
             font=("TkDefaultFont", 10)).pack(side="left", padx=(0, 6))
    genre_box = ttk.Combobox(filter_row2, state="readonly",
                             font=("TkDefaultFont", 10), width=22,
                             values=[ALL_GENRES] + list(COMMON_GENRES),
                             textvariable=genre_var)
    genre_box.pack(side="left", padx=(0, 12))
    tk.Label(filter_row2, text="Maturity", bg=parent["bg"], fg=FG,
             font=("TkDefaultFont", 10)).pack(side="left", padx=(0, 6))
    maturity_box = ttk.Combobox(
        filter_row2, state="readonly", font=("TkDefaultFont", 10), width=12,
        values=[ALL_MATURITY, "Minimal", "Mild", "Moderate", "Restricted"],
        textvariable=maturity_var)
    maturity_box.pack(side="left", padx=(0, 12))
    tk.Label(filter_row2, text="Players", bg=parent["bg"], fg=FG,
             font=("TkDefaultFont", 10)).pack(side="left", padx=(0, 6))
    players_box = ttk.Combobox(filter_row2, state="readonly",
                               font=("TkDefaultFont", 10), width=16,
                               values=list(MIN_PLAYERS),
                               textvariable=players_var)
    players_box.pack(side="left")

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                      font=("TkDefaultFont", 10), anchor="w",
                      wraplength=520, justify="left")
    status.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    load_more_btn = app.make_button(
        parent, "Load More", command=lambda: on_more(),
        padx=14, pady=6)

    canvas = tk.Canvas(parent, bg=ROW_BG, highlightthickness=0,
                       height=260)
    canvas.pack(anchor="w", fill="x", padx=pad, pady=(0, 10))

    holder = {"photos": {}}
    state = {"games": [], "rows": [], "tiles": [], "hover": -1,
             "hover_items": {}, "icon_items": {}, "width": 0, "height": 260,
             "load_id": 0, "next": None, "limit": 30, "error": None,
             "loading": False, "loaded": False, "debounce": None,
             "icon_after": None, "requested": set()}

    def fit_line(text):
        while text and measure_font.measure(text + "…") > ICON_W:
            text = text[:-1]
        return text.rstrip() + "…" if text else "…"

    def wrap_name(text, max_lines=2):
        words = str(text or "Experience").split()
        lines, cur, truncated = [], "", False
        for word in words:
            trial = f"{cur} {word}".strip()
            if not cur or measure_font.measure(trial) <= ICON_W:
                cur = trial
            elif len(lines) + 1 < max_lines:
                lines.append(cur)
                cur = word
            else:
                truncated = True
                break
        if cur:
            lines.append(fit_line(cur)
                         if truncated or measure_font.measure(cur) > ICON_W
                         else cur)
        return lines or ["Experience"]

    def filtered():
        query = search_var.get().strip().lower()
        genre = genre_var.get()
        maturity = maturity_var.get().lower()
        min_players = MIN_PLAYERS.get(players_var.get(), 0)
        rows = []
        for game in state["games"]:
            if query and query not in game["name"].lower() \
                    and query not in game["creator"].lower():
                continue
            if genre != ALL_GENRES \
                    and (game["genre"] or "Unspecified") != genre:
                continue
            if maturity != ALL_MATURITY.lower() \
                    and (game["maturity"] or "unknown") != maturity:
                continue
            if game["players"] < min_players:
                continue
            rows.append(game)
        order = order_var.get()
        if order == "Most Playing":
            rows.sort(key=lambda g: g["players"], reverse=True)
        elif order == "Top Rated":
            rows.sort(key=lambda g: g["upvotes"] - g["downvotes"],
                      reverse=True)
        return rows

    def update_genre_options():
        seen = set(COMMON_GENRES)
        for game in state["games"]:
            if game["genre"]:
                seen.add(game["genre"])
        if genre_var.get() not in (ALL_GENRES,) and genre_var.get() not in seen:
            genre_var.set(ALL_GENRES)
        genre_box.configure(values=[ALL_GENRES] + sorted(seen))

    def draw():
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        rows = filtered()[:state["limit"]]
        state["rows"] = rows
        state["tiles"] = []
        state["hover_items"] = {}
        state["icon_items"] = {}
        real_w = canvas.winfo_width()
        state["width"] = real_w
        w = max(real_w, 420)
        cols = max(1, (w - 2 * PAD_X + GAP) // (ICON_W + GAP))
        col_w = max(ICON_W, (w - 2 * PAD_X + GAP) // cols - GAP)
        tile_rows = max(1, math.ceil(len(rows) / cols)) if rows else 1
        height = tile_rows * (TILE_H + GAP) + 4
        if height != state["height"]:
            state["height"] = height
            canvas.configure(height=height)
        if state["error"]:
            status.configure(text=state["error"], fg=ERROR)
        elif not state["games"] and not state["loading"]:
            status.configure(text="no games found", fg=FG_DIM)
        else:
            status.configure(text="", fg=FG_DIM)
        if not rows:
            return

        for idx, game in enumerate(rows):
            x = PAD_X + (idx % cols) * (col_w + GAP)
            y = (idx // cols) * (TILE_H + GAP) + 4
            hovered = idx == state["hover"]
            bg_id = canvas.create_rectangle(
                x - 3, y - 3, x + col_w + 3, y + TILE_H + 1,
                fill=TILE_BG if hovered else ROW_BG, outline="")
            canvas.create_rectangle(x, y, x + ICON_W, y + ICON_W,
                                    fill=TILE_BG, outline="")
            canvas.create_text(x + ICON_W // 2, y + ICON_W // 2,
                               text=str(game["name"])[:1].upper(),
                               fill=FG_DIM,
                               font=("TkDefaultFont", 36, "bold"))
            img = holder["photos"].get(game["universe_id"])
            img_id = canvas.create_image(x, y, anchor="nw")
            if img:
                canvas.itemconfigure(img_id, image=img)
            state["icon_items"].setdefault(game["universe_id"], []).append(img_id)
            canvas.create_text(x, y + NAME_Y, anchor="nw", tags="tile",
                               fill=FG, font=name_font,
                               text="\n".join(wrap_name(game["name"])))
            play_id = canvas.create_rectangle(
                x, y + PLAY_Y, x + col_w, y + PLAY_Y + PLAY_H,
                fill=PLAY_HOVER if hovered else PLAY_BG, outline="",
                tags="tile")
            px, py = x + col_w // 2, y + PLAY_Y + PLAY_H // 2
            canvas.create_polygon(px - 7, py - 9, px - 7, py + 9, px + 10, py,
                                  fill=BUTTON_FG, outline="", tags="tile")
            state["hover_items"][idx] = (bg_id, play_id)
            state["tiles"].append(
                (x - 3, y - 3, x + col_w + 3, y + TILE_H + 1, idx))
        schedule_icons()

    def tile_at(x, y):
        for bx0, by0, bx1, by1, idx in state["tiles"]:
            if bx0 <= x <= bx1 and by0 <= y <= by1:
                return idx
        return -1

    def set_hover(hover):
        old = state["hover"]
        if old == hover:
            return
        items = state["hover_items"]
        if old in items:
            bg_id, play_id = items[old]
            canvas.itemconfigure(bg_id, fill=ROW_BG)
            canvas.itemconfigure(play_id, fill=PLAY_BG)
        if hover in items:
            bg_id, play_id = items[hover]
            canvas.itemconfigure(bg_id, fill=TILE_BG)
            canvas.itemconfigure(play_id, fill=PLAY_HOVER)
        state["hover"] = hover
        canvas.configure(cursor="hand2" if hover >= 0 else "")

    def on_motion(e):
        set_hover(tile_at(e.x, e.y))

    def on_release(e):
        idx = tile_at(e.x, e.y)
        if idx < 0:
            return
        game = state["rows"][idx]
        place_id = game.get("place_id")
        if not place_id:
            return
        log.info(f"games: launching {game['name']} ({place_id})")
        bootstrapper.open_in(
            app, url=f"roblox://experiences/start?placeId={place_id}")

    canvas.bind("<Configure>", lambda e: draw() if e.width != state["width"] else None)
    canvas.bind("<Motion>", on_motion)
    canvas.bind("<Leave>", lambda e: set_hover(-1))
    canvas.bind("<ButtonRelease-1>", on_release)
    for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        canvas.bind(event, lambda e: schedule_icons(250))

    def visible_uids():
        outer = None
        w = canvas.master
        while w is not None:
            if isinstance(w, tk.Canvas) and getattr(
                    w, "_lution_scrollable", False):
                outer = w
                break
            w = w.master
        if outer is not None and not getattr(
                outer, "_games_icons_bound", False):
            outer.bind("<Configure>",
                       lambda e: schedule_icons(300), add="+")
            outer._games_icons_bound = True
        if outer is None:
            return [g["universe_id"] for g in state["rows"]
                    if g["universe_id"] not in holder["photos"]
                    and g["universe_id"] not in state["requested"]]
        sr = outer.cget("scrollregion")
        try:
            y1 = float(sr.split()[3])
        except (AttributeError, IndexError, ValueError):
            y1 = outer.winfo_height()
        top, bottom = outer.yview()
        pad = outer.winfo_height()
        vy0 = top * y1 - pad
        vy1 = bottom * y1 + pad
        offset = canvas.winfo_y()
        uids = []
        for bx0, by0, bx1, by1, idx in state["tiles"]:
            gy0 = offset + by0
            gy1 = offset + by1
            if gy1 >= vy0 and gy0 <= vy1:
                uid = state["rows"][idx]["universe_id"]
                if uid and uid not in holder["photos"] \
                        and uid not in state["requested"]:
                    uids.append(uid)
        return uids

    def load_visible_icons():
        state["icon_after"] = None
        uids = visible_uids()
        if not uids:
            return
        state["requested"].update(uids)
        load_icons(uids, state["load_id"])

    def schedule_icons(delay=700):
        if state["icon_after"] is not None:
            try:
                app.after_cancel(state["icon_after"])
            except tk.TclError:
                pass
        state["icon_after"] = app.after(delay, load_visible_icons)

    def load_icons(uids, load_id):
        uids = [u for u in uids if u and u not in holder["photos"]]
        if not uids:
            return

        def on_batch(batch):
            def apply():
                if load_id != state["load_id"] or not canvas.winfo_exists():
                    return
                changed = []
                for uid, path in batch.items():
                    uid = int(uid)
                    if not path or uid in holder["photos"]:
                        continue
                    try:
                        img = _fit_icon(tk.PhotoImage(file=str(path)), ICON_W)
                    except (tk.TclError, OSError, ValueError):
                        continue
                    holder["photos"][uid] = img
                    changed.append((uid, img))
                for uid, img in changed:
                    for item_id in state["icon_items"].get(uid, ()):
                        canvas.itemconfigure(item_id, image=img)
            app.after(0, apply)

        try:
            accounts.download_game_icons(uids, on_batch=on_batch)
        except Exception as e:
            log.debug(f"games: icon download failed: {e}")

    def update_more_button():
        if state["next"]:
            load_more_btn.configure(text="Load More")
            load_more_btn.pack(anchor="w", padx=pad, pady=(0, 8))
        elif len(filtered()) > state["limit"]:
            load_more_btn.configure(text="Show More")
            load_more_btn.pack(anchor="w", padx=pad, pady=(0, 8))
        else:
            load_more_btn.pack_forget()

    def on_more():
        if state["next"]:
            load(page_token=state["next"])
        else:
            state["limit"] += 30
            update_more_button()
            draw()

    def load(refresh=False, page_token=""):
        state["load_id"] += 1
        load_id = state["load_id"]
        query = search_var.get().strip()
        sort_id = sort_lookup.get(sort_var.get(), accounts.GAME_SORTS[0][0])
        state["error"] = None
        state["loading"] = True
        status.configure(text="", fg=FG_DIM)
        if not page_token:
            state["limit"] = 30
            load_more_btn.pack_forget()

        def worker():
            try:
                if query:
                    games, next_token = accounts.search_games(
                        query, page_token=page_token, refresh=refresh)
                else:
                    games, next_token = accounts.discover_games(
                        sort=sort_id, refresh=refresh)
                err = None
            except Exception as e:
                log.warning(f"games browser failed: {e}")
                games, next_token, err = [], None, str(e)

            def done():
                if load_id != state["load_id"] or not canvas.winfo_exists():
                    return
                if page_token:
                    existing = {g["universe_id"] for g in state["games"]}
                    state["games"].extend(g for g in games
                                          if g["universe_id"] not in existing)
                else:
                    state["games"] = games
                state["next"] = next_token
                state["error"] = err
                state["loading"] = False
                state["hover"] = -1
                update_genre_options()
                draw()
                update_more_button()
            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def on_search_change(*_args):
        if state["debounce"] is not None:
            try:
                app.after_cancel(state["debounce"])
            except tk.TclError:
                pass
        state["debounce"] = app.after(400, lambda: load())

    search_var.trace_add("write", on_search_change)
    search_entry.bind("<Return>", lambda e: load())
    sort_box.bind("<<ComboboxSelected>>", lambda e: load())
    def on_filter_change(_event=None):
        draw()
        update_more_button()

    for box in (genre_box, maturity_box, players_box, order_box):
        box.bind("<<ComboboxSelected>>", on_filter_change)

    def on_page_shown(page_name):
        if page_name == "Games" and not state["loaded"]:
            state["loaded"] = True
            load()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass


def build_playhistory(app, parent, pad):
    import threading

    import history
    import log
    import playtime

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    summary = tk.Label(parent, text="Counting playtime...", bg=parent["bg"],
                       fg=FG_DIM, font=("TkDefaultFont", 11, "bold"),
                       anchor="w")
    summary.pack(anchor="w", padx=pad, pady=(0, 6))

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    def render(entries, names, times=None, total=None):
        if not list_frame.winfo_exists():
            return
        times = times or {}
        for w in list_frame.winfo_children():
            w.destroy()

        if not total or not total[2]:
            summary.configure(
                text="i can't see playtime from sober's logs :(", fg=ERROR)
        else:
            summary.configure(
                text=f"Total {playtime.format_duration(total[1])} in "
                     f"{total[2]} sessions", fg=FG_DIM)

        if not entries:
            tk.Label(list_frame,
                     text="no games played",
                     bg=parent["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10)).pack(anchor="w", padx=4,
                                                       pady=8)
            return

        for place_id, ts in entries:
            row = tk.Frame(list_frame, bg=parent["bg"])
            row.pack(anchor="w", fill="x", pady=2)

            name_text = names.get(place_id, f"Place {place_id}")
            name_lbl = tk.Label(row, text=name_text,
                                 bg=BG_ACTIVE, fg=FG,
                                 font=("TkDefaultFont", 11, "bold"),
                                 anchor="w", padx=12)
            name_lbl.pack(side="left", fill="x", expand=True, ipady=6)

            played = times.get(place_id)
            
            def play(p=place_id, n=name_text):
                log.info(f"play history: launching place {p}")
                bootstrapper.open_in(app,
                                      url=f"roblox://experiences/start?placeId={p}")

            app.make_button(row, "Play", command=play,
                              padx=16, pady=7).pack(side="right",
                                                     padx=(0, 10))

            if played:
                time_lbl = tk.Label(row,
                                     text=f"{history.rel_time(ts)} · "
                                          f"{playtime.format_duration(played)} played",
                                     bg=BG_ACTIVE, fg=FG_DIM,
                                     font=("TkDefaultFont", 10), padx=10)
                time_lbl.pack(side="right")
            else:
                time_lbl = tk.Label(row, text=history.rel_time(ts),
                                     bg=BG_ACTIVE, fg=FG_DIM,
                                     font=("TkDefaultFont", 10), padx=10)
                time_lbl.pack(side="right")

    def refresh():
        entries = history.get_history()
        ids = [pid for pid, _ts in entries]

        render(entries, history.load_name_cache())

        def worker():
            ev = getattr(app, "mainloop_started", None)
            if ev is not None:
                ev.wait(timeout=10)
            try:
                total = playtime.scan()
                times = total[0]
            except Exception as e:
                log.warning(f"i can't scan your playtime: {e}")
                times, total = None, None
            names = history.resolve_names(ids)
            app.after(0, lambda: render(entries, names, times, total))

        threading.Thread(target=worker, daemon=True).start()

    def on_page_shown(page_name):
        if page_name == "Launcher":
            refresh()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    refresh()

def _fit_icon(img, target=128):
    
    def steps(src):
        if src == target:
            return (1, 1)
        best_z, best_s, best_err = 1, 1, abs(src - target)
        for s in range(1, 33):
            for z in range(1, 33):
                err = abs(round(src * z / s) - target)
                if err < best_err:
                    best_err, best_z, best_s = err, z, s
                    if err == 0:
                        break
            if best_err == 0:
                break
        return best_z, best_s

    if img.width() == target and img.height() == target:
        return img
    zx, sx = steps(img.width())
    zy, sy = steps(img.height())
    if (zx, sx) != (1, 1):
        img = img.zoom(zx, zy)
    if (sx, sy) != (1, 1):
        img = img.subsample(sx, sy)
    return img

def build_marketplace(app, parent, pad):
    import threading

    import marketplace as mkt
    import mods as mods_mod
    import log

    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    placeholder_file = base_dir / "placeholder.png"

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    progress_area = tk.Frame(parent, bg=parent["bg"])
    progress_label = tk.Label(progress_area, text="", bg=parent["bg"],
                               fg=FG_DIM, font=("TkDefaultFont", 10))
    progress_bar = ttk.Progressbar(progress_area, orient="horizontal",
                                    length=420, maximum=1.0)
    progress_bar.pack(side="left")
    progress_label.pack(side="left", padx=(8, 0))

    def show_progress():
        progress_bar.stop()
        progress_bar.configure(mode="determinate", value=0.0)
        progress_label.configure(text="Downloading...")
        progress_area.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))

    def hide_progress():
        progress_bar.stop()
        progress_area.pack_forget()

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))
    icon_refs = []

    def _show_installed_info(itype, name):
        win = tk.Toplevel(app, bg=BG)
        win.title("Installed")
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text=f"'{name}' installed.",
                 bg=BG, fg=FG, font=BODY_FONT,
                 anchor="w").pack(anchor="w", padx=16, pady=(16, 6))

        if itype == "mod":
            msg = "you can now apply this mod in the mods section!"
        else:
            msg = ("you can apply this fflag by going in fflags presets and clicking the one you installed!")
        tk.Label(win, text=msg, bg=BG, fg=FG_DIM,
                 font=("TkDefaultFont", 10), anchor="w", justify="left",
                 wraplength=430).pack(anchor="w", padx=16, pady=(0, 12))

        _fit(win, 480, 170)
        app.make_button(win, "OK", command=win.destroy,
                         padx=14, pady=6).pack(anchor="e", padx=16,
                                                pady=(0, 14))

    def set_status(text, error=False):
        app.after(0, lambda: status.configure(
            text=text, fg=ERROR if error else FG_DIM))

    def render(items, icons):
        for w in list_frame.winfo_children():
            w.destroy()
        icon_refs.clear()

        placeholder_img = None
        if placeholder_file.exists():
            try:
                placeholder_img = _fit_icon(
                    tk.PhotoImage(file=str(placeholder_file)))
                icon_refs.append(placeholder_img)
            except Exception as e:
                log.warning(f"placeholder.png load failed: {e}")
                placeholder_img = None

        if not items:
            tk.Label(list_frame,
                     text="marketplace is unreachable and there is no cached copy",
                     bg=parent["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10)).pack(anchor="w", pady=8)
            return

        for item in items:
            row = tk.Frame(list_frame, bg=BG_ACTIVE,
                            highlightthickness=1,
                            highlightbackground=BORDER)
            row.pack(anchor="w", fill="x", pady=2)

            icon_path = icons.get(item.get("name"))
            if icon_path:
                try:
                    img = _fit_icon(tk.PhotoImage(file=str(icon_path)))
                    icon_refs.append(img)
                    tk.Label(row, image=img, bg=BG_ACTIVE
                             ).pack(side="left", padx=(8, 6), pady=4)
                except Exception as e:
                    log.warning(f"Store icon load failed: {e}")
                    icon_path = None
            if not icon_path:
                if placeholder_img is not None:
                    placeholder_copy = _fit_icon(
                        tk.PhotoImage(file=str(placeholder_file)))
                    icon_refs.append(placeholder_copy)
                    tk.Label(row, image=placeholder_copy, bg=BG_ACTIVE
                             ).pack(side="left", padx=(8, 6), pady=4)
                else:
                    badge = "FF" if item.get("type") == "fflags" else "MOD"
                    tk.Label(row, text=badge, bg=BG_SIDEBAR, fg=FG_DIM,
                             font=("TkDefaultFont", 11, "bold"),
                             width=7).pack(side="left", padx=(8, 6),
                                            pady=16, fill="y")

            info = tk.Frame(row, bg=BG_ACTIVE)
            info.pack(side="left", fill="x", expand=True, padx=6, pady=6)

            tk.Label(info, text=item.get("name", "?"), bg=BG_ACTIVE, fg=FG,
                     font=("TkDefaultFont", 13, "bold"),
                     anchor="w").pack(anchor="w")

            desc_bits = []
            if item.get("description"):
                desc_bits.append(item["description"])
            if item.get("author"):
                desc_bits.append(f"by {item['author']}")
            tk.Label(info, text="  ·  ".join(desc_bits), bg=BG_ACTIVE,
                      fg=FG_DIM, font=("TkDefaultFont", 10),
                      anchor="w").pack(anchor="w")

            def do_install(item=item):
                itype = item.get("type")
                digest = None
                try:
                    if itype == "mod":
                        app.after(0, show_progress)

                        def report(frac, label):
                            def update():
                                if frac is None:
                                    progress_bar.configure(mode="indeterminate")
                                    progress_bar.start(10)
                                else:
                                    progress_bar.stop()
                                    progress_bar.configure(
                                        mode="determinate", value=frac)
                                progress_label.configure(text=label)
                            app.after(0, update)

                        data = mkt.download_progress(item["url"], report)
                        digest = hashlib.sha256(data).hexdigest()
                        expected = item.get("sha256") or item.get("checksum")
                        if expected and digest.lower() != str(expected).lower():
                            raise ValueError("Download checksum did not match")
                        if not zipfile.is_zipfile(io.BytesIO(data)):
                            raise ValueError("Downloaded mod is not a ZIP archive")

                        mdir = mods_mod.MODS_DIR
                        mdir.mkdir(parents=True, exist_ok=True)
                        raw_name = str(item.get("name", "mod")).replace(" ", "_")
                        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_",
                                           raw_name).strip("._") or "mod"
                        zip_path = mdir / (safe_name[:80] + ".zip")
                        if zip_path.exists():
                            raise FileExistsError(
                                f"A mod named {safe_name} already exists. "
                                "Remove it before installing this item.")
                        atomic.write_bytes(zip_path, data)
                        ok, msg = mods_mod.install_mod(zip_path)
                        if not ok:
                            app.after(0, hide_progress)
                            app.after(0, lambda: set_status(msg, error=True))
                            return
                    else:
                        data = mkt.download(item["url"])
                        digest = hashlib.sha256(data).hexdigest()
                        expected = item.get("sha256") or item.get("checksum")
                        if expected and digest.lower() != str(expected).lower():
                            raise ValueError("Download checksum did not match")
                        parsed = json.loads(data)
                        if isinstance(parsed, dict) \
                                and isinstance(parsed.get("flags"), dict):
                            flags = parsed["flags"]
                            desc = parsed.get("description", "")
                        elif isinstance(parsed, dict):
                            flags = parsed
                            desc = ""
                        else:
                            raise ValueError("not a valid FFlags JSON")
                        presets = {}
                        if USER_PRESETS_FILE.exists():
                            try:
                                presets = json.loads(
                                    USER_PRESETS_FILE.read_text())
                            except Exception:
                                presets = {}
                        key = item.get("name", "?")
                        presets[key] = {
                            "description": desc or item.get("description", ""),
                            "flags": flags}
                        _save_user_presets(presets)

                    if itype == "mod":
                        app.after(0, hide_progress)

                    item_name = item.get("name", "?")
                    mkt.mark_installed(item_name, digest)
                    log.info(f"Marketplace: installed '{item_name}' ({itype})")
                    app.after(0, lambda: set_status(
                        f"Installed: {item_name}"))
                    app.after(0, lambda: _show_installed_info(itype,
                                                              item_name))
                    app.after(0, lambda: refresh_list())
                except Exception as e:
                    error_text = str(e)
                    app.after(0, hide_progress)
                    log.error(f"Marketplace install failed: {error_text}")
                    app.after(0, lambda: set_status(
                        f"Install failed: {error_text}", error=True))

            def on_click(_e=None, do=do_install):
                threading.Thread(target=lambda: _safe_install(do),
                                  daemon=True).start()

            def _safe_install(fn):
                try:
                    fn()
                except Exception as e:
                    error_text = str(e)
                    app.after(0, lambda: set_status(
                        f"Install failed: {error_text}", error=True))

            btn = app.make_button(row, "Install", command=on_click,
                                   padx=14, pady=7)
            btn.pack(side="right", padx=10)

    fetching = {"on": False}

    def refresh_list():
        if fetching["on"]:
            return
        fetching["on"] = True

        def worker():
            try:
                ev = getattr(app, "mainloop_started", None)
                if ev is not None:
                    ev.wait(timeout=10)
                items, from_cache = mkt.fetch_store()
                icons = {}
                for item in items:
                    if item.get("type") == "mod" and item.get("icon"):
                        path = mkt.fetch_icon(item.get("name", ""),
                                               item["icon"])
                        if path:
                            icons[item["name"]] = str(path)
                if from_cache:
                    app.after(0, lambda: set_status(
                        "can't fetch marketplace, using cached copy",
                        error=True))
                app.after(0, lambda: render(items, icons))
            finally:
                app.after(0, lambda: fetching.update(on=False))
        threading.Thread(target=worker, daemon=True).start()

    def on_page_shown(page_name):
        if page_name == "Marketplace":
            refresh_list()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 14))
    app.make_button(btn_row, "Refresh", command=refresh_list,
                      padx=12, pady=6).pack(side="left")

    refresh_list()

def build_versionlabel(app, parent, pad):
    tk.Label(parent, text=f"Lution v{updater.VERSION}",
             bg=parent["bg"], fg=ACCENT,
             font=("TkDefaultFont", 16, "bold"),
             anchor="w").pack(anchor="w", padx=pad, pady=(0, 4))

    status = tk.Label(parent, text="Checking for updates...",
                       bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def check():
        def worker():
            outdated, latest, url = updater.check_for_update()

            def done():
                if outdated:
                    status.configure(text=f"Update available: v{latest}", fg=ACCENT)

                    def open_url():
                        webbrowser.open(url)

                    app.make_button(parent, "see the new lution update", command=open_url,
                                      padx=14, pady=6).pack(anchor="w", padx=pad, pady=(0, 6))
                else:
                    status.configure(text="Up to date", fg=FG_DIM)

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    app.after(100, check)

def build_soberversion(app, parent, pad):
    version_lbl = tk.Label(parent, text="Sober version: Checking...",
                           bg=parent["bg"], fg=FG_DIM,
                           font=("TkDefaultFont", 11), anchor="w")
    version_lbl.pack(anchor="w", padx=pad, pady=(0, 6))

    def fetch(attempt=0):
        def worker():
            try:
                flag = sober.installed_flag()
                result = subprocess.run(
                    ["flatpak", "info"] + ([flag] if flag else []) + ["org.vinegarhq.Sober"],
                    capture_output=True, text=True, timeout=8,
                    env=sober.clean_env()
                )
                version = "Unknown"
                for line in result.stdout.splitlines():
                    log.debug(f"flatpak info: {line}")
                    if line.strip().startswith("Version:"):
                        version = line.split(":", 1)[1].strip()
                        break
                for line in result.stderr.splitlines():
                    log.debug(f"flatpak info stderr: {line}")
                if version != "Unknown":
                    log.info(f"Sober version: {version}")
                    app.after(0, lambda v=version: version_lbl.configure(text=f"Sober version: {v}"))
                    return
                log.warning(f"Sober version not in flatpak output (rc={result.returncode})")
                if attempt < 2:
                    app.after(0, lambda: version_lbl.configure(text="Sober version: ... (retrying)"))
                    app.after(1500, lambda: fetch(attempt + 1))
                else:
                    app.after(0, lambda: version_lbl.configure(text="Sober version: idk bro"))
            except Exception as e:
                log.error(f"i can't see sober's version :(: {e}")
                if attempt < 2:
                    app.after(0, lambda: version_lbl.configure(text="Sober version: ... (retrying)"))
                    app.after(1500, lambda: fetch(attempt + 1))
                else:
                    app.after(0, lambda: version_lbl.configure(text="Sober version: idk bro"))

        threading.Thread(target=worker, daemon=True).start()

    app.after(300, fetch)

def build_restartsetup(app, parent, pad):
    app.make_button(parent, "Restart setup",
                    command=lambda: setup.restart(app)
                    ).pack(anchor="w", padx=pad, pady=(4, 4))

def _darken(color, amount):
    try:
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    except (TypeError, ValueError):
        return color
    return "#{:02x}{:02x}{:02x}".format(
        max(0, r - amount), max(0, g - amount), max(0, b - amount))


def _pack_row_button(btn, parent, pad):
    if getattr(parent, "_lution_row", False):
        btn.pack(side="left", padx=(pad, pad + 10), pady=(4, 4))
    else:
        btn.pack(anchor="w", padx=pad, pady=(4, 4))

def build_soberlauncher(app, parent, pad):
    import log

    def run():
        log.info("Launch Sober clicked")
        bootstrapper.open_in(app)

    _pack_row_button(app.make_button(parent, "Launch Sober", command=run),
                     parent, pad)

def build_sobersettings(app, parent, pad):
    import log

    def open_settings():
        log.info("Opening Sober settings")
        flag = sober.installed_flag()
        cmd = ["flatpak", "run"] + ([flag] if flag else []) + ["org.vinegarhq.Sober", "config"]
        subprocess.Popen(cmd, env=sober.clean_env())

    _pack_row_button(app.make_button(parent, "Open Sober Settings",
                                     command=open_settings), parent, pad)

def build_bootstrapper(app, parent, pad):
    cfg = bootstrapper.get_config()

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    form = tk.Frame(parent, bg=parent["bg"])
    form.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))
    form.columnconfigure(1, weight=1)

    row = [0]
    def add_field(label):
        r = row[0]; row[0] += 1
        tk.Label(form, text=label, bg=parent["bg"], fg=FG,
                 font=BODY_FONT).grid(row=r, column=0, sticky="w",
                                       padx=(0, 10), pady=3)
        holder = tk.Frame(form, bg=parent["bg"])
        holder.grid(row=r, column=1, sticky="ew", pady=2)
        return holder

    def add_combo(holder, values, initial):
        var = tk.StringVar(value=initial)
        ttk.Combobox(holder, values=values, textvariable=var,
                      font=("TkDefaultFont", 11), state="readonly",
                      width=12).pack(side="left")
        return var

    def add_spin(holder, frm, to, initial):
        var = tk.IntVar(value=int(initial))
        tk.Spinbox(holder, from_=frm, to=to, textvariable=var, width=6,
                    font=("TkDefaultFont", 11), bg=INPUT_BG, fg=INPUT_FG,
                    buttonbackground=BG_SIDEBAR, highlightthickness=0,
                    insertbackground=INPUT_FG, relief="flat").pack(side="left")
        return var

    def add_color(holder, initial):
        var = tk.StringVar(value=initial)
        e = tk.Entry(holder, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG, width=10,
                      font=("TkDefaultFont", 11), relief="flat",
                      highlightthickness=1,
                      highlightbackground=INPUT_BORDER,
                      highlightcolor=ACCENT, textvariable=var)
        e.pack(side="left", ipady=4, padx=(0, 8))

        swatch = tk.Label(holder, bg=initial, width=3)
        swatch.pack(side="left")

        def sync(*_):
            val = var.get().strip()
            if len(val) == 7 and val.startswith("#"):
                try:
                    int(val[1:], 16)
                    swatch.configure(bg=val)
                    return
                except ValueError:
                    pass
            swatch.configure(bg=BG_SIDEBAR)
        var.trace_add("write", sync)
        return var

    def browse_image(var):
        chosen = filedialog.askopenfilename(
            title="Choose an image",
            filetypes=[("Images", "*.png *.gif *.jpg *.jpeg *.bmp"),
                       ("All files", "*.*")])
        if chosen:
            var.set(chosen)

    h = add_field("Theme")
    theme_var = add_combo(h, ["dark", "light"], cfg.get("theme", "dark"))

    def on_theme(*_):
        base = bootstrapper.apply_theme_defaults(theme_var.get())
        for var, key in ((bg_type_var, "bg_type"), (bg_color_var, "bg_color"),
                          (text_color_var, "text_color"), (bar_color_var, "bar_color"),
                          (bar_track_var, "bar_track_color")):
            var.set(str(base[key]))
    theme_var.trace_add("write", on_theme)

    h = add_field("Background")
    bg_type_var = add_combo(h, ["color", "image"], cfg.get("bg_type", "color"))
    bg_color_var = add_color(h, cfg.get("bg_color", "#232527"))

    h = add_field("BG Image")
    bg_image_var = tk.StringVar(value=cfg.get("bg_image", ""))
    tk.Entry(h, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG, width=32,
              font=("TkDefaultFont", 11), relief="flat",
              highlightthickness=1, highlightbackground=INPUT_BORDER,
              highlightcolor=ACCENT,
              textvariable=bg_image_var).pack(side="left", fill="x",
                                               expand=True, ipady=4,
                                               padx=(0, 6))
    app.make_button(h, "browse", command=lambda: browse_image(bg_image_var),
                     padx=10, pady=5).pack(side="left", padx=(0, 6))
    app.make_button(h, "Clear", command=lambda: bg_image_var.set(""),
                     padx=10, pady=5, bg=BG_SIDEBAR, fg=FG_DIM
                     ).pack(side="left")

    h = add_field("Logo Image")
    logo_var = tk.StringVar(value=cfg.get("logo_path", ""))
    tk.Entry(h, bg=INPUT_BG, fg=INPUT_FG, insertbackground=INPUT_FG, width=32,
              font=("TkDefaultFont", 11), relief="flat",
              highlightthickness=1, highlightbackground=INPUT_BORDER,
              highlightcolor=ACCENT,
              textvariable=logo_var).pack(side="left", fill="x",
                                           expand=True, ipady=4,
                                           padx=(0, 6))
    app.make_button(h, "browse", command=lambda: browse_image(logo_var),
                     padx=10, pady=5).pack(side="left", padx=(0, 6))
    app.make_button(h, "Default", command=lambda: logo_var.set(""),
                     padx=10, pady=5, bg=BG_SIDEBAR, fg=FG_DIM
                     ).pack(side="left")

    h = add_field("Logo Size")
    logo_size_var = add_spin(h, 48, 420, cfg.get("logo_size", 200))
    h = add_field("Logo Align")
    logo_align_var = add_combo(h, ["left", "center", "right"],
                                cfg.get("logo_align", "center"))
    h = add_field("Logo Position")
    logo_pos_var = add_combo(h, ["top", "middle", "bottom"],
                              cfg.get("logo_pos_y", "middle"))

    h = add_field("Text Color")
    text_color_var = add_color(h, cfg.get("text_color", "#ffffff"))
    h = add_field("Text Size")
    text_size_var = add_spin(h, 8, 24, cfg.get("text_size", 11))
    h = add_field("Text Align")
    text_align_var = add_combo(h, ["left", "center", "right"],
                                cfg.get("text_align", "center"))

    h = add_field("Bar Color")
    bar_color_var = add_color(h, cfg.get("bar_color", "#ffffff"))
    h = add_field("Bar Track")
    bar_track_var = add_color(h, cfg.get("bar_track_color", "#3c3f41"))
    h = add_field("Bar Width")
    bar_width_var = add_spin(h, 120, 520, cfg.get("bar_width", 280))
    h = add_field("Bar Height")
    bar_height_var = add_spin(h, 3, 30, cfg.get("bar_height", 7))
    h = add_field("Bar Shape")
    rounded_var = tk.BooleanVar(value=bool(cfg.get("bar_rounded", True)))
    tk.Checkbutton(h, text="Rounded", variable=rounded_var, bg=parent["bg"],
                    fg=FG, activebackground=parent["bg"],
                    activeforeground=FG, selectcolor=BG_ACTIVE,
                    highlightthickness=0,
                    font=("TkDefaultFont", 11)).pack(side="left")
    h = add_field("Bar Align")
    bar_align_var = add_combo(h, ["left", "center", "right"],
                               cfg.get("bar_align", "center"))
    h = add_field("Bar Mode")
    mode_var = add_combo(h, ["auto", "bounce", "progress"],
                          cfg.get("progress_mode", "auto"))

    h = add_field("Updates")
    updates_var = tk.BooleanVar(value=bool(cfg.get("check_updates", True)))
    tk.Checkbutton(h, text="Check for Sober updates before launching",
                    variable=updates_var, bg=parent["bg"], fg=FG,
                    activebackground=parent["bg"], activeforeground=FG,
                    selectcolor=BG_ACTIVE, highlightthickness=0,
                    font=("TkDefaultFont", 11)).pack(side="left")

    def collect():
        return {
            "theme": theme_var.get(),
            "bg_type": bg_type_var.get(),
            "bg_color": bg_color_var.get().strip(),
            "bg_image": bg_image_var.get().strip(),
            "logo_path": logo_var.get().strip(),
            "logo_size": logo_size_var.get(),
            "logo_align": logo_align_var.get(),
            "logo_pos_y": logo_pos_var.get(),
            "text_color": text_color_var.get().strip(),
            "text_size": text_size_var.get(),
            "text_align": text_align_var.get(),
            "bar_color": bar_color_var.get().strip(),
            "bar_track_color": bar_track_var.get().strip(),
            "bar_width": bar_width_var.get(),
            "bar_height": bar_height_var.get(),
            "bar_rounded": rounded_var.get(),
            "bar_align": bar_align_var.get(),
            "progress_mode": mode_var.get(),
            "check_updates": updates_var.get(),
        }

    def do_preview():
        c = collect()
        bootstrapper._ensure_default_logo(c)
        win = tk.Toplevel(app, bg=c.get("bg_color", "#232527"))
        win.title("Launcher Preview")
        _fit(win, 680, 520)
        win.configure(bg=c.get("bg_color", "#232527"))

        import threading
        import time
        ui = bootstrapper.BootstrapperWindow(win, win, c, menu=True)
        ui.pack(fill="both", expand=True)

        def demo():
            steps = [(0.08, "Checking for updates..."),
                     (0.35, "Preparing Roblox..."),
                     (0.62, "Loading assets..."),
                     (1.0, "Started!")]
            for frac, text in steps:
                if ui.closed:
                    return
                time.sleep(0.9)
                ui.progress(frac)
                ui.status(text)
            time.sleep(1.4)
            ui.run_on_ui(ui.close)

        def on_play():
            ui.start_progress()
            threading.Thread(target=demo, daemon=True).start()

        ui.on_play = on_play
        ui.on_configure = lambda: ui.close()

    def do_save():
        c = collect()
        try:
            bootstrapper.save_config(c)
            status.configure(
                text="saved",
                fg=FG_DIM)
        except Exception as e:
            status.configure(text=f"Save failed: {e}", fg=ERROR)

    btn_row = tk.Frame(parent, bg=parent["bg"])
    btn_row.pack(anchor="w", fill="x", padx=pad, pady=(6, 14))
    app.make_button(btn_row, "Preview", command=do_preview, padx=14,
                     pady=8).pack(side="left", padx=(0, 6))
    app.make_button(btn_row, "Save", command=do_save
                     ).pack(side="left")

def build_soberguide(app, parent, pad):
    GUIDE = (
        "Sober is installed and managed via Flatpak.\n\n"
        "Lution writes its customizations directly into Sober's\n"
        "asset_overlay and config, so they apply whenever Sober runs.\n\n"
        "how to install sober:\n"
        "$ flatpak install flathub org.vinegarhq.Sober\n\n"
        "how to uninstall sober:\n"
        "$ flatpak uninstall org.vinegarhq.Sober\n\n"
        "how to fully uninstall sober:\n"
        "$ flatpak uninstall --delete-data org.vinegarhq.Sober\n\n"
        "how to delete sober's data:\n"
        "$ rm -rf ~/.var/app/org.vinegarhq.Sober/\n\n"
        "how to delete lution's customizations:\n"
        "use Reset All on the Backup page, or\n"
        "$ rm -rf ~/.local/share/Lution\n\n"
        "how to update sober:\n"
        "$ flatpak update org.vinegarhq.Sober\n\n"
        "you also might aswell run flatpak update if sober is not using your dedicated graphics card or it feels laggy "
    )

    def open_guide():
        win = tk.Toplevel(app, bg=BG)
        win.title("Sober Guide")
        _fit(win, 520, 440)
        win.configure(bg=BG)
        win.resizable(False, False)

        txt = tk.Text(win, bg=INPUT_BG, fg=INPUT_FG,
                       font=("TkDefaultFont", 12), relief="flat",
                       highlightthickness=0, wrap="word",
                       padx=16, pady=16, cursor="xterm")
        txt.insert("1.0", GUIDE)
        txt.configure(state="normal")
        txt.pack(fill="both", expand=True)

    btn = app.make_button(parent, "How to uninstall / update / install Sober",
                          command=open_guide)
    _pack_row_button(btn, parent, pad)

def build_resetall(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def do_reset():
        win = tk.Toplevel(app, bg=BG)
        win.title("Confirm Reset")
        _fit(win, 400, 160)
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="this WILL remove all lution customizations.\nare you sure?",
                 bg=BG, fg=FG, font=BODY_FONT,
                 justify="center").pack(pady=(20, 14))

        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack()

        def confirm():
            removed = backup.reset_all()
            text = (f"Removed: {', '.join(removed)}" if removed
                    else "Nothing to reset")
            status.configure(text=text, fg=FG_DIM)
            win.destroy()

        app.make_button(btn_row, "yes pls", command=confirm,
                          bg=ERROR, fg="#0a0a0a", padx=12, pady=6
                          ).pack(side="left", padx=(0, 8))
        app.make_button(btn_row, "Cancel", command=win.destroy,
                          padx=12, pady=6).pack(side="left")

    app.make_button(parent, "Reset everything", command=do_reset,
                      bg=ERROR, fg="#0a0a0a"
                      ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_backupmanager(app, parent, pad):
    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                       font=("TkDefaultFont", 10), anchor="w",
                       wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    def do_export():
        path = filedialog.asksaveasfilename(
            title="Save Backup",
            defaultextension=".zip",
            filetypes=[("ZIP Archives", "*.zip")],
            initialfile="lution_backup.zip"
        )
        if path:
            try:
                backup.export_backup(path)
                status.configure(text=f"Backup saved to {path.split('/')[-1]}", fg=FG_DIM)
            except Exception as e:
                status.configure(text=str(e), fg=ERROR)

    app.make_button(parent, "Export Backup", command=do_export
                     ).pack(anchor="w", padx=pad, pady=(0, 6))

    def do_import():
        path = filedialog.askopenfilename(
            title="Open Backup",
            filetypes=[("ZIP Archives", "*.zip")]
        )
        if path:
            try:
                restored = backup.import_backup(path)
                status.configure(text=f"Restored {len(restored)} file(s). Restart Lution.", fg=FG_DIM)
            except Exception as e:
                status.configure(text=str(e), fg=ERROR)

    app.make_button(parent, "Import Backup", command=do_import
                     ).pack(anchor="w", padx=pad, pady=(0, 14))

def build_serversel(app, parent, pad):
    import threading

    import accounts
    import bootstrapper
    import regions

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                      font=("TkDefaultFont", 10), anchor="w",
                      wraplength=560, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    place_row = tk.Frame(parent, bg=parent["bg"])
    place_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    tk.Label(place_row, text="Place ID", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(side="left", padx=(0, 8))

    place_var = tk.StringVar()
    place_entry = tk.Entry(place_row, textvariable=place_var, bg=INPUT_BG, fg=INPUT_FG,
                           insertbackground=INPUT_FG, font=BODY_FONT, relief="flat",
                           highlightthickness=1,
                           highlightbackground=INPUT_BORDER,
                           highlightcolor=ACCENT)
    place_entry.pack(side="left", fill="x", expand=True, ipady=6)

    continue_map = {}
    continue_box = ttk.Combobox(place_row, values=[], state="readonly",
                               font=BODY_FONT, width=28)
    continue_box.pack(side="left", padx=(8, 0))

    def on_continue_pick(_event):
        pid = continue_map.get(continue_box.get())
        if pid:
            place_var.set(pid)
            refresh_regions()

    continue_box.bind("<<ComboboxSelected>>", on_continue_pick)

    region_row = tk.Frame(parent, bg=parent["bg"])
    region_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 6))

    tk.Label(region_row, text="Region", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(side="left", padx=(0, 8))

    region_box = ttk.Combobox(region_row, state="readonly", font=BODY_FONT,
                              width=32,
                              values=[regions.ANY_REGION, regions.AUTO_REGION])
    region_box.set(regions.ANY_REGION)
    region_box.pack(side="left")

    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(6, 6))

    busy = {"find": False}

    continue_req = {"id": 0}

    def render_continue():
        req = continue_req["id"] + 1
        continue_req["id"] = req

        def worker():
            try:
                rows = accounts.continue_games("continue")
                err = None
            except Exception as e:
                log.warning(f"Servers: continue games failed: {e}")
                rows, err = [], str(e)

            def done():
                if req != continue_req["id"]:
                    return
                continue_map.clear()
                labels = []
                if err:
                    status.configure(text=f"Could not load continue games: {err}",
                                     fg=ERROR)
                    continue_box.configure(values=[])
                    return
                for row in rows:
                    pid = row.get("place_id")
                    if pid is None or not str(pid).isdigit():
                        continue
                    label = f"{row.get('name') or f'Place {pid}'} ({pid})"
                    labels.append(label)
                    continue_map[label] = str(pid)
                continue_box.configure(values=labels)

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def clear_rows():
        for w in list_frame.winfo_children():
            w.destroy()

    def render(place, rows):
        clear_rows()

        header = tk.Frame(list_frame, bg=parent["bg"])
        header.pack(anchor="w", fill="x", pady=(0, 2))
        for text, width in (("Region", 26), ("Players", 9), ("Ping", 8),
                            ("Uptime", 10)):
            tk.Label(header, text=text, bg=parent["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10, "bold"), width=width,
                     anchor="w").pack(side="left", padx=(0, 6))

        for row in rows:
            frame = tk.Frame(list_frame, bg=BG_ACTIVE, highlightthickness=1,
                             highlightbackground=BORDER)
            frame.pack(anchor="w", fill="x", pady=2)

            tk.Label(frame, text=row["region"], bg=BG_ACTIVE, fg=FG,
                     font=("TkDefaultFont", 11), width=26, anchor="w",
                     padx=10).pack(side="left", ipady=5)

            players = ("-" if row["playing"] is None
                       else f"{row['playing']}/{row['max']}")
            ping = "-" if row["ping"] is None else f"{row['ping']} ms"
            for text, width in ((players, 9), (ping, 8),
                                (regions.age_text(row["first_seen"]), 10)):
                tk.Label(frame, text=text, bg=BG_ACTIVE,
                         fg=ERROR if text.endswith("ms") and row["ping"] and row["ping"] > 200 else FG_DIM,
                         font=("TkDefaultFont", 10), width=width,
                         anchor="w").pack(side="left", padx=(0, 6))

            def join(p=place, job=row["id"], r=row["region"]):
                log.info(f"Servers: joining place {p} in {r} ({job})")
                bootstrapper.open_in(app, url=regions.join_url(p, job))

            app.make_button(frame, "Join", command=join, padx=14, pady=5
                            ).pack(side="right", padx=(0, 8))

    def find():
        if busy["find"]:
            return
        place = place_var.get().strip()
        if not place.isdigit():
            status.configure(text="enter a place id or pick from your play history to the right", fg=ERROR)
            return

        region = regions.strip_count(region_box.get() or regions.ANY_REGION)
        busy["find"] = True
        clear_rows()
        status.configure(text="Looking for servers...", fg=FG_DIM)

        def worker():
            try:
                rows = regions.find_servers(place, region)
                err = None
            except Exception as e:
                log.warning(f"Servers: lookup failed: {e}")
                rows, err = [], str(e)

            def done():
                busy["find"] = False
                if err:
                    status.configure(text=f"Could not fetch servers: {err}",
                                     fg=ERROR)
                    return
                if not rows:
                    status.configure(
                        text="no servers found for that place and region, game is probably deleted or inactive in some way",
                        fg=FG_DIM)
                    return
                render(place, rows)
                where = region if region != regions.ANY_REGION else "everywhere"
                status.configure(
                    text=f"{len(rows)} servers from {where} best ping "
                         f"first", fg=FG_DIM)

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def refresh_regions():
        place = place_var.get().strip()
        place = place if place.isdigit() else ""
        current = region_box.get()

        def worker():
            try:
                options = regions.region_options(place)
                err = None
            except Exception as e:
                log.debug(f"Servers: region list failed: {e}")
                options, err = None, str(e)

            def done():
                if options is None:
                    status.configure(text=f"Could not load regions: {err}",
                                     fg=ERROR)
                    return
                region_box.configure(values=options)
                if current in options:
                    region_box.set(current)
                elif options:
                    region_box.set(options[0])

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def on_page_shown(page_name):
        if page_name == "Servers":
            render_continue()
            refresh_regions()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    app.make_button(region_row, "Find servers", command=find
                    ).pack(side="left", padx=(10, 0))

    render_continue()
    status.configure(text="choose a game and region", fg=FG_DIM)


def build_shortcuts(app, parent, pad):
    import threading

    import accounts
    import shortcuts as game_shortcuts

    status = tk.Label(parent, text="", bg=parent["bg"], fg=FG_DIM,
                      font=("TkDefaultFont", 10), anchor="w",
                      wraplength=500, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    create_row = tk.Frame(parent, bg=parent["bg"])
    create_row.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))

    tk.Label(create_row, text="Place ID", bg=parent["bg"], fg=FG,
             font=BODY_FONT).pack(side="left", padx=(0, 8))

    place_var = tk.StringVar()
    entry = tk.Entry(create_row, textvariable=place_var, bg=INPUT_BG, fg=INPUT_FG,
                     insertbackground=INPUT_FG, font=BODY_FONT, relief="flat",
                     highlightthickness=1,
                     highlightbackground=INPUT_BORDER,
                     highlightcolor=ACCENT)
    entry.pack(side="left", fill="x", expand=True, ipady=6)

    busy = {"on": False}
    list_frame = tk.Frame(parent, bg=parent["bg"])
    list_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))
    continue_frame = tk.Frame(parent, bg=parent["bg"])
    continue_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))

    def create(place_id, name=None):
        if busy["on"]:
            return
        place_id = str(place_id).strip()
        if not place_id.isdigit():
            status.configure(text="letters found!!!! the id must be all numbers", fg=ERROR)
            return
        if game_shortcuts.exists(place_id):
            status.configure(text="that game already has a shortcut", fg=FG_DIM)
            render_all()
            return

        busy["on"] = True
        status.configure(text="Creating shortcut...", fg=FG_DIM)

        def worker():
            try:
                made = game_shortcuts.create(place_id, name=name)
                err = None
            except Exception as e:
                log.warning(f"Shortcuts: create failed: {e}")
                made, err = None, str(e)

            def done():
                busy["on"] = False
                if err:
                    status.configure(text=f"Could not create shortcut: {err}",
                                     fg=ERROR)
                else:
                    status.configure(
                        text=f'Created "{made["name"]} (Sober)" in your '
                             f"applications menu.", fg=FG_DIM)
                    render_all()

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def remove(place_id):
        try:
            game_shortcuts.remove(place_id)
            status.configure(text="shortcut removed", fg=FG_DIM)
        except OSError as e:
            status.configure(text=str(e), fg=ERROR)
        render_all()

    def render_shortcuts():
        for w in list_frame.winfo_children():
            w.destroy()

        rows = game_shortcuts.list_shortcuts()
        tk.Label(list_frame, text="Your shortcuts", bg=parent["bg"], fg=FG,
                 font=("TkDefaultFont", 13, "bold"), anchor="w"
                 ).pack(anchor="w", pady=(0, 4))

        if not rows:
            tk.Label(list_frame,
                     text="no shortcuts.",
                     bg=parent["bg"], fg=FG_DIM,
                     font=("TkDefaultFont", 10)
                     ).pack(anchor="w", padx=4, pady=(0, 6))
            return

        for row in rows:
            frame = tk.Frame(list_frame, bg=BG_ACTIVE, highlightthickness=1,
                             highlightbackground=BORDER)
            frame.pack(anchor="w", fill="x", pady=2)

            tk.Label(frame, text=f'{row["name"]} (Sober)', bg=BG_ACTIVE, fg=FG,
                     font=("TkDefaultFont", 11, "bold"), anchor="w",
                     padx=12).pack(side="left", fill="x", expand=True,
                                   ipady=6)

            tk.Label(frame, text=row["place_id"], bg=BG_ACTIVE, fg=FG_DIM,
                     font=("TkDefaultFont", 10), padx=10
                     ).pack(side="right")

            app.make_button(frame, "Remove",
                            command=lambda p=row["place_id"]: remove(p),
                            bg=BG_SIDEBAR, fg=ERROR, padx=12, pady=5
                            ).pack(side="right", padx=(0, 8))

    continue_req = {"id": 0}

    def render_continue():
        req = continue_req["id"] + 1
        continue_req["id"] = req

        def worker():
            try:
                rows = accounts.continue_games("continue")
                err = None
            except Exception as e:
                log.warning(f"Shortcuts: continue games failed: {e}")
                rows, err = [], str(e)

            def done():
                if req != continue_req["id"]:
                    return
                for w in continue_frame.winfo_children():
                    w.destroy()
                if err:
                    tk.Label(continue_frame,
                             text=f"Could not load continue games: {err}",
                             bg=parent["bg"], fg=ERROR,
                             font=("TkDefaultFont", 10), wraplength=500,
                             justify="left").pack(anchor="w", padx=4, pady=4)
                    return
                have = {str(row["place_id"])
                        for row in game_shortcuts.list_shortcuts()}
                missing = [row for row in rows
                           if row.get("place_id") is not None
                           and str(row.get("place_id")).isdigit()
                           and str(row.get("place_id")) not in have]
                if not missing:
                    return
                tk.Label(continue_frame, text="From continue",
                         bg=parent["bg"], fg=FG,
                         font=("TkDefaultFont", 13, "bold"), anchor="w"
                         ).pack(anchor="w", pady=(6, 4))
                for row in missing:
                    pid = str(row["place_id"])
                    name = row.get("name") or f"Place {pid}"
                    frame = tk.Frame(continue_frame, bg=BG_ACTIVE,
                                     highlightthickness=1,
                                     highlightbackground=BORDER)
                    frame.pack(anchor="w", fill="x", pady=2)
                    tk.Label(frame, text=name, bg=BG_ACTIVE, fg=FG,
                             font=("TkDefaultFont", 11), anchor="w",
                             padx=12).pack(side="left", fill="x", expand=True,
                                           ipady=5)

                    def add(p=pid, n=name):
                        create(p, name=n)

                    app.make_button(frame, "Add", command=add, padx=12, pady=5
                                    ).pack(side="right", padx=(0, 8))

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def render_all():
        render_shortcuts()
        render_continue()

    def on_page_shown(page_name):
        if page_name in ("Config", "Home"):
            render_all()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    def create_from_entry():
        create(place_var.get())
        place_var.set("")

    entry.bind("<Return>", lambda e: create_from_entry())
    app.make_button(create_row, "Create shortcut", command=create_from_entry
                    ).pack(side="left", padx=(8, 0))

    render_all()

def _load_avatar(path, size=48):
    if not path:
        return None
    try:
        img = tk.PhotoImage(file=path)
    except tk.TclError:
        return None
    factor = max(1, (img.width() + size - 1) // size)
    img = img.subsample(factor, factor)
    return img

def build_account(app, parent, pad):
    import threading

    import accounts
    import bootstrapper
    import log

    status = tk.Label(parent, text="reading account...", bg=parent["bg"],
                      fg=FG_DIM, font=("TkDefaultFont", 10), anchor="w",
                      wraplength=560, justify="left")
    status.pack(anchor="w", padx=pad, pady=(0, 6))

    holder = {"images": []}

    card = tk.Frame(parent, bg=BG_ACTIVE, highlightthickness=1,
                    highlightbackground=BORDER)
    card.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))

    accounts_frame = tk.Frame(parent, bg=parent["bg"])
    accounts_frame.pack(anchor="w", fill="x", padx=pad, pady=(0, 8))

    def clear(widget):
        for w in widget.winfo_children():
            w.destroy()

    def show_relogin(account):
        win = tk.Toplevel(app, bg=BG)
        win.title("Sign in required")
        win.configure(bg=BG)
        win.transient(app)
        win.grab_set()
        name = account.get("display_name") or account.get("name") or "this account"
        tk.Label(win, text=f"You have to login to {name} again inside Sober.",
                 bg=BG, fg=FG, font=BODY_FONT, wraplength=360,
                 justify="left").pack(anchor="w", padx=18, pady=(18, 14))
        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack(fill="x", padx=18, pady=(0, 16))
        app.make_button(btn_row, "OK", command=win.destroy,
                        padx=16, pady=6).pack(side="right", padx=(8, 0))
        app.make_button(btn_row, "Launch Sober",
                        command=lambda: (win.destroy(), bootstrapper.open_in(app)),
                        padx=14, pady=6).pack(side="right")
        _fit(win, 420, 160)

    def monitor_switch(account):
        target = account.get("name") or ""
        for _ in range(30):
            time.sleep(2)
            try:
                user = accounts.current_user()
            except Exception:
                continue
            if user.get("name") == target:
                def apply():
                    refresh_home_widgets()
                    try:
                        if not card.winfo_exists():
                            return
                    except tk.TclError:
                        return
                    status.configure(
                        text=f"Switched to {target}. Press Play to launch.",
                        fg=ACCENT)
                    load(refresh=True)
                app.after(0, apply)
                return

        def fallback():
            try:
                if not card.winfo_exists():
                    return
            except tk.TclError:
                return
            status.configure(
                text=f"Couldn't confirm the switch to {target}. "
                     f"Check Sober and try again.",
                fg=FG_DIM)

        app.after(0, fallback)

    def do_switch(account):
        def worker():
            try:
                accounts.switch_account(account)
                err = None
            except Exception as e:
                err = str(e)

            def done():
                if err:
                    status.configure(text=err, fg=ERROR)
                else:
                    status.configure(
                        text=f"Switching to {account.get('name')}...",
                        fg=FG_DIM)
                    threading.Thread(target=monitor_switch,
                                     args=(account,), daemon=True).start()

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def render(data):
        holder["images"].clear()
        user = data["user"]
        avatars = data.get("avatars") or {}

        clear(card)
        inner = tk.Frame(card, bg=BG_ACTIVE)
        inner.pack(anchor="w", fill="x", padx=14, pady=12)

        avatar = _load_avatar(avatars.get(str(user["id"])), size=64)
        if avatar:
            holder["images"].append(avatar)
            tk.Label(inner, image=avatar, bg=BG_ACTIVE).pack(side="left",
                                                              padx=(0, 12))
        info = tk.Frame(inner, bg=BG_ACTIVE)
        info.pack(side="left", anchor="w")
        tk.Label(info, text=user["display_name"] or user["name"],
                 bg=BG_ACTIVE, fg=FG,
                 font=("TkDefaultFont", 15, "bold"), anchor="w"
                 ).pack(anchor="w")
        tk.Label(info, text=f"@{user['name']} · signed in",
                 bg=BG_ACTIVE, fg=ACCENT, font=("TkDefaultFont", 11),
                 anchor="w").pack(anchor="w")
        tk.Label(info, text=f"user id {user['id']}", bg=BG_ACTIVE, fg=FG_DIM,
                 font=("TkDefaultFont", 10), anchor="w").pack(anchor="w")

        clear(accounts_frame)
        rows = data.get("accounts") or []
        if rows:
            tk.Label(accounts_frame, text="Saved accounts",
                     bg=parent["bg"], fg=FG,
                     font=("TkDefaultFont", 13, "bold"), anchor="w"
                     ).pack(anchor="w", pady=(0, 4))
            box = tk.Frame(accounts_frame, bg=BG_ACTIVE, highlightthickness=1,
                           highlightbackground=BORDER)
            box.pack(anchor="w", fill="x", pady=(0, 4))

            for account in rows:
                row = tk.Frame(box, bg=BG_ACTIVE)
                row.pack(anchor="w", fill="x", padx=10, pady=3)

                avatar = _load_avatar(avatars.get(str(account["id"])), size=36)
                if avatar:
                    holder["images"].append(avatar)
                    tk.Label(row, image=avatar, bg=BG_ACTIVE).pack(
                        side="left", padx=(0, 10))

                name = account["display_name"] or account["name"]
                text = name if name == account["name"] \
                    else f"{name} (@{account['name']})"
                tk.Label(row, text=text, bg=BG_ACTIVE, fg=FG,
                         font=("TkDefaultFont", 11, "bold"), anchor="w"
                         ).pack(side="left", anchor="w", ipady=4)

                if account.get("active"):
                    tk.Label(row, text="in use", bg=BG_ACTIVE, fg=ACCENT,
                             font=("TkDefaultFont", 10, "bold"),
                             padx=8).pack(side="right")
                else:
                    quick = accounts.can_quick_switch(account)
                    action = (lambda a=account: do_switch(a)) if quick \
                        else (lambda a=account: show_relogin(a))
                    app.make_button(
                        row, "Switch",
                        command=action,
                        bg=BUTTON_BG if quick else _darken(BUTTON_BG, 55),
                        fg=BUTTON_FG, padx=12, pady=5
                    ).pack(side="right", padx=(0, 4))


    loading = {"busy": False}

    def load(refresh=False):
        if loading["busy"]:
            return
        loading["busy"] = True
        status.configure(text="fetching account...", fg=FG_DIM)

        def worker():
            try:
                data = accounts.fetch_all(refresh=refresh)
                err = None
            except Exception as e:
                log.warning(f"Account page failed: {e}")
                data, err = None, str(e)

            def done():
                loading["busy"] = False
                if err:
                    status.configure(text=err, fg=ERROR)
                    clear(card)
                    clear(accounts_frame)
                    return
                status.configure(text="", fg=FG_DIM)
                render(data)

            app.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    app.make_button(parent, "Refresh", command=lambda: load(refresh=True),
                     padx=14, pady=6).pack(anchor="w", padx=pad, pady=(0, 8))

    def on_page_shown(page_name):
        if page_name == "Account":
            load()

    try:
        app.page_shown_listeners.append(on_page_shown)
    except AttributeError:
        pass

    load()

