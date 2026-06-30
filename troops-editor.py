
import customtkinter as ctk
import tkinter as tk
import json
import os
import subprocess
import threading
import time
try:
    import win32gui
    import win32con
    import win32api
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

C = {
    "bg":      "#0d0f14",
    "surf":    "#13161e",
    "surf2":   "#1a1e2a",
    "border":  "#252a38",
    "gold":    "#f5c842",
    "elixir":  "#b85ef7",
    "dark":    "#3ad6a4",
    "accent":  "#4f8ef7",
    "text":    "#e8eaf0",
    "muted":   "#6b7594",
    "danger":  "#f75a5a",
    "success": "#3ad67a",
    "orange":  "#f5a623",
}

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_FILE  = os.path.join(SCRIPT_DIR, "troops.json")
CC_PY_FILE = os.path.join(SCRIPT_DIR, "cc.py")
TAP_REPORT_FILE = os.path.join(SCRIPT_DIR, "last_tap.json")

HERO_LABELS = {
    "king":          ("👑", "Barbarian King"),
    "queen":         ("🏹", "Archer Queen"),
    "warden":        ("📖", "Grand Warden"),
    "champion":      ("🛡️", "Royal Champion"),
    "minion_prince": ("👿", "Minion Prince"),
    "dragon_duke":   ("🐉", "Dragon Duke"),
}
SPELL_ICONS = {
    "clone": "🔮", "rage": "🔴", "freeze": "❄️", "totem": "🗿", "jump": "🟢"
}


# ══════════════════════════════════════════════════════
# REUSABLE WIDGETS
# ══════════════════════════════════════════════════════
class TroopRow(ctk.CTkFrame):
    """Slot number + toggle + slider + number"""
    def __init__(self, parent, idx, default_count, default_on, cb):
        super().__init__(parent, fg_color=C["surf2"], corner_radius=8,
                         border_width=1, border_color=C["border"])
        self._cb = cb
        self._upd = False

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=7)

        ctk.CTkLabel(row, text=str(idx), font=("Consolas",11),
                     text_color=C["muted"], width=18).pack(side="left")
        ctk.CTkLabel(row, text=f"Troop {idx}", font=("Segoe UI",12,"bold"),
                     text_color=C["text"]).pack(side="left", padx=(4,8))

        self.sl = ctk.CTkSlider(row, from_=0, to=40, number_of_steps=40,
                                progress_color=C["accent"], button_color=C["accent"],
                                height=14, command=self._sl_cb)
        self.sl.set(default_count)
        self.sl.pack(side="left", fill="x", expand=True, padx=(0,8))

        self.sv = ctk.StringVar(value=str(default_count))
        self.ent = ctk.CTkEntry(row, textvariable=self.sv, width=50,
                                font=("Consolas",12,"bold"), fg_color=C["bg"],
                                border_color=C["border"], text_color=C["text"],
                                justify="center")
        self.ent.pack(side="left", padx=(0,8))
        self.sv.trace_add("write", self._num_cb)

        self.sw = ctk.BooleanVar(value=default_on)
        ctk.CTkSwitch(row, text="", variable=self.sw, width=34, height=18,
                      progress_color=C["success"], button_color="#fff",
                      command=self._tog).pack(side="left")

        self._apply_enabled_style(default_on)

    def _tog(self):
        on = self.sw.get()
        self._apply_enabled_style(on)
        self._cb()

    def _apply_enabled_style(self, on):
        self.sl.configure(state="normal" if on else "disabled")
        self.ent.configure(state="normal" if on else "disabled")
        self.configure(border_color=C["border"] if on else "#1a1c24")

    def _sl_cb(self, v):
        if self._upd: return
        self._upd = True
        self.sv.set(str(int(v)))
        self._upd = False
        self._cb()

    def _num_cb(self, *_):
        if self._upd: return
        try:
            v = max(0, min(40, int(self.sv.get())))
            self._upd = True
            self.sl.set(v)
            self._upd = False
            self._cb()
        except: pass

    def get_count(self):
        try: return int(self.sv.get())
        except: return 0
    def get_on(self): return self.sw.get()

    def set_val(self, count, on):
        self._upd = True
        self.sl.set(count); self.sv.set(str(count)); self.sw.set(on)
        self._apply_enabled_style(on)
        self._upd = False


class HeroRow(ctk.CTkFrame):
    """Icon + label + slider + number + seconds label"""
    def __init__(self, parent, icon, label, default_delay, cb):
        super().__init__(parent, fg_color=C["surf2"], corner_radius=8,
                         border_width=1, border_color=C["border"])
        self._cb = cb
        self._upd = False

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=7)

        ctk.CTkLabel(row, text=icon, font=("Segoe UI",15), width=22).pack(side="left")
        ctk.CTkLabel(row, text=label, font=("Segoe UI",12,"bold"),
                     text_color=C["text"], width=120, anchor="w").pack(side="left", padx=(2,6))

        self.sl = ctk.CTkSlider(row, from_=0, to=60, number_of_steps=60,
                                progress_color=C["gold"], button_color=C["gold"],
                                height=14, command=self._sl_cb)
        self.sl.set(default_delay)
        self.sl.pack(side="left", fill="x", expand=True, padx=(0,8))

        self.sv = ctk.StringVar(value=str(default_delay))
        self.ent = ctk.CTkEntry(row, textvariable=self.sv, width=46,
                                font=("Consolas",12,"bold"), fg_color=C["bg"],
                                border_color=C["border"], text_color=C["text"],
                                justify="center")
        self.ent.pack(side="left", padx=(0,6))
        self.sv.trace_add("write", self._num_cb)

        self.lbl = ctk.CTkLabel(row, text=f"{default_delay}s", font=("Consolas",11,"bold"),
                                text_color=C["gold"], width=28)
        self.lbl.pack(side="left")

    def _sl_cb(self, v):
        if self._upd: return
        self._upd = True
        v = int(v)
        self.sv.set(str(v))
        self.lbl.configure(text=f"{v}s")
        self._upd = False
        self._cb()

    def _num_cb(self, *_):
        if self._upd: return
        try:
            v = max(0, min(60, int(self.sv.get())))
            self._upd = True
            self.sl.set(v)
            self.lbl.configure(text=f"{v}s")
            self._upd = False
            self._cb()
        except: pass

    def get_delay(self):
        try: return int(self.sv.get())
        except: return 0

    def set_val(self, v):
        self._upd = True
        self.sl.set(v); self.sv.set(str(v)); self.lbl.configure(text=f"{v}s")
        self._upd = False


class SpellRow(ctk.CTkFrame):
    """Icon + label, then COUNT row, then DELAY row"""
    def __init__(self, parent, icon, label, default_count, default_delay, cb):
        super().__init__(parent, fg_color=C["surf2"], corner_radius=8,
                         border_width=1, border_color=C["border"])
        self._cb = cb
        self._upd = False

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(8,4))
        ctk.CTkLabel(top, text=icon, font=("Segoe UI",15)).pack(side="left")
        ctk.CTkLabel(top, text=label, font=("Segoe UI",12,"bold"),
                     text_color=C["text"]).pack(side="left", padx=(6,0))

        # Count row
        cr = ctk.CTkFrame(self, fg_color="transparent")
        cr.pack(fill="x", padx=10, pady=2)
        ctk.CTkLabel(cr, text="COUNT", font=("Segoe UI",9,"bold"),
                     text_color=C["elixir"], width=44, anchor="w").pack(side="left")
        self.csl = ctk.CTkSlider(cr, from_=0, to=10, number_of_steps=10,
                                 progress_color=C["elixir"], button_color=C["elixir"],
                                 height=12, command=self._csl_cb)
        self.csl.set(default_count)
        self.csl.pack(side="left", fill="x", expand=True, padx=(4,8))
        self.csv = ctk.StringVar(value=str(default_count))
        ctk.CTkEntry(cr, textvariable=self.csv, width=44,
                     font=("Consolas",11,"bold"), fg_color=C["bg"],
                     border_color=C["border"], text_color=C["text"],
                     justify="center").pack(side="left")
        self.csv.trace_add("write", self._cnum_cb)

        # Delay row
        dr = ctk.CTkFrame(self, fg_color="transparent")
        dr.pack(fill="x", padx=10, pady=(2,8))
        ctk.CTkLabel(dr, text="DELAY", font=("Segoe UI",9,"bold"),
                     text_color=C["dark"], width=44, anchor="w").pack(side="left")
        self.dsl = ctk.CTkSlider(dr, from_=0, to=120, number_of_steps=24,
                                 progress_color=C["dark"], button_color=C["dark"],
                                 height=12, command=self._dsl_cb)
        self.dsl.set(default_delay)
        self.dsl.pack(side="left", fill="x", expand=True, padx=(4,8))
        self.dsv = ctk.StringVar(value=str(default_delay))
        ctk.CTkEntry(dr, textvariable=self.dsv, width=44,
                     font=("Consolas",11,"bold"), fg_color=C["bg"],
                     border_color="rgba" if False else C["border"], text_color=C["dark"],
                     justify="center").pack(side="left")
        self.dsv.trace_add("write", self._dnum_cb)

    def _csl_cb(self, v):
        if self._upd: return
        self._upd = True; self.csv.set(str(int(v))); self._upd = False
        self._cb()
    def _cnum_cb(self, *_):
        if self._upd: return
        try:
            v = max(0, min(10, int(self.csv.get())))
            self._upd = True; self.csl.set(v); self._upd = False
            self._cb()
        except: pass

    def _dsl_cb(self, v):
        if self._upd: return
        self._upd = True; self.dsv.set(str(int(v))); self._upd = False
        self._cb()
    def _dnum_cb(self, *_):
        if self._upd: return
        try:
            v = max(0, min(120, int(self.dsv.get())))
            self._upd = True; self.dsl.set(v); self._upd = False
            self._cb()
        except: pass

    def get_count(self):
        try: return int(self.csv.get())
        except: return 0
    def get_delay(self):
        try: return int(self.dsv.get())
        except: return 0

    def set_val(self, count, delay):
        self._upd = True
        self.csl.set(count); self.csv.set(str(count))
        self.dsl.set(delay); self.dsv.set(str(delay))
        self._upd = False


# ══════════════════════════════════════════════════════
# MAIN APP
# ══════════════════════════════════════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Troops Config Editor")
        self.geometry("520x820")
        self.minsize(480, 700)
        self.configure(fg_color=C["bg"])
        self.troop_rows = []
        self.hero_rows = {}
        self.spell_rows = {}
        self.bot_process = None
        self.log_lines = []
        self.overlay = None
        self.overlay_running = False
        self._build_bottom_bar()
        self._build_tabs()
        self._build()
        self._build_logs()
        self._load()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self.overlay_running = False
        if self.overlay is not None:
            try: self.overlay.destroy()
            except Exception: pass
        if self.bot_process is not None:
            try: self.bot_process.terminate()
            except Exception: pass
        self.destroy()

    # ── Tab view (Config / Logs) ──
    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, fg_color=C["bg"],
                                   segmented_button_fg_color=C["surf"],
                                   segmented_button_selected_color=C["accent"],
                                   segmented_button_selected_hover_color="#6aa0f8",
                                   segmented_button_unselected_color=C["surf"],
                                   text_color=C["text"],
                                   corner_radius=0)
        self.tabs.pack(fill="both", expand=True)
        self.tabs.add("⚙ Config")
        self.tabs.add("📋 Logs")

    # ── Fixed bottom control bar (Start/Stop/LED) ──
    def _build_bottom_bar(self):
        bar = ctk.CTkFrame(self, fg_color=C["surf"], corner_radius=0,
                           border_width=1, border_color=C["border"], height=64)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)

        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=14, pady=10)

        # LED + status text
        led_box = ctk.CTkFrame(inner, fg_color="transparent")
        led_box.pack(side="left", padx=(0,12))
        self.led = ctk.CTkLabel(led_box, text="●", font=("Segoe UI",20),
                                text_color=C["danger"])
        self.led.pack()
        self.led_text = ctk.CTkLabel(led_box, text="Stopped", font=("Segoe UI",9,"bold"),
                                     text_color=C["muted"])
        self.led_text.pack()

        # Start / Stop buttons
        self.start_btn = ctk.CTkButton(inner, text="▶  Start", width=120, height=42,
                                       fg_color=C["success"], hover_color="#2fb868",
                                       text_color="#06210f",
                                       font=("Segoe UI",14,"bold"),
                                       corner_radius=10,
                                       command=self._start_bot)
        self.start_btn.pack(side="left", padx=(0,8), fill="y")

        self.stop_btn = ctk.CTkButton(inner, text="⏹  Stop", width=120, height=42,
                                      fg_color=C["danger"], hover_color="#d44747",
                                      text_color="#220505",
                                      font=("Segoe UI",14,"bold"),
                                      corner_radius=10,
                                      state="disabled",
                                      command=self._stop_bot)
        self.stop_btn.pack(side="left", fill="y")

        # Quick save reminder (right side)
        self.bar_hint = ctk.CTkLabel(inner, text="cc.py", font=("Consolas",10),
                                     text_color=C["muted"])
        self.bar_hint.pack(side="right")

    # ── Logs tab UI ──
    def _build_logs(self):
        lp = self.tabs.tab("📋 Logs")

        top = ctk.CTkFrame(lp, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12,6))
        ctk.CTkLabel(top, text="📋  Live Logs", font=("Segoe UI",14,"bold"),
                     text_color=C["text"]).pack(side="left")

        # Show Taps toggle
        taps_box = ctk.CTkFrame(top, fg_color="transparent")
        taps_box.pack(side="right", padx=(0,10))
        ctk.CTkLabel(taps_box, text="👆 Show Taps", font=("Segoe UI",11,"bold"),
                     text_color=C["muted"]).pack(side="left", padx=(0,6))
        self.show_taps_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(taps_box, text="", variable=self.show_taps_var,
                      width=36, height=18, progress_color=C["accent"],
                      button_color="#fff", command=self._toggle_show_taps).pack(side="left")

        ctk.CTkButton(top, text="🧹 Clear", width=80, height=28,
                      fg_color=C["surf2"], hover_color=C["border"],
                      border_width=1, border_color=C["border"],
                      font=("Segoe UI",11,"bold"),
                      command=self._clear_logs).pack(side="right")

        self.log_box = ctk.CTkTextbox(lp, fg_color=C["bg"], text_color="#8fa3cc",
                                      font=("Consolas",11), border_width=1,
                                      border_color=C["border"], corner_radius=8,
                                      state="disabled", wrap="word")
        self.log_box.pack(fill="both", expand=True, padx=12, pady=(0,12))
        self._append_log("Waiting for cc.py to start...", color=C["muted"])

    def _toggle_show_taps(self):
        """Start/stop a transparent overlay window over LDPlayer that draws
        a big red pulsing circle wherever cc.py taps."""
        on = self.show_taps_var.get()
        if on:
            self._start_tap_overlay()
        else:
            self._stop_tap_overlay()

    def _find_ldplayer_rect(self):
        """Locate the LDPlayer window and return its screen rect (left, top, right, bottom)."""
        if not HAS_WIN32:
            return None
        result = {"hwnd": None, "title": None}
        all_titles = []
        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title.strip():
                    all_titles.append(title)
                lt = title.lower()
                if "ldplayer" in lt or "ld player" in lt or lt.startswith("ldplayer"):
                    rect = win32gui.GetWindowRect(hwnd)
                    w = rect[2]-rect[0]; h = rect[3]-rect[1]
                    if w > 100 and h > 100:  # skip tiny tray/helper windows
                        result["hwnd"] = hwnd
                        result["title"] = title
        win32gui.EnumWindows(cb, None)
        if result["hwnd"]:
            self._append_log(f"👆 Matched window: '{result['title']}'", color=C["muted"])
            return win32gui.GetWindowRect(result["hwnd"])
        # Nothing matched — show what windows ARE open, to help debug
        self._append_log("⚠ No LDPlayer window matched. Open windows: " +
                         ", ".join(all_titles[:15]), color=C["gold"])
        return None

    def _start_tap_overlay(self):
        if not HAS_WIN32:
            self._append_log("⚠ pywin32 not installed — cannot show overlay.", color=C["danger"])
            self.show_taps_var.set(False)
            return

        rect = self._find_ldplayer_rect()
        if not rect:
            self._append_log("⚠ LDPlayer window not found. Make sure it's open.", color=C["danger"])
            self.show_taps_var.set(False)
            return

        left, top, right, bottom = rect
        width, height = right - left, bottom - top
        self._append_log(f"👆 LDPlayer found at ({left},{top}) size {width}x{height}", color=C["muted"])

        MAGENTA = "#ff00ff"  # key color treated as transparent
        self.overlay = tk.Toplevel(self)
        self.overlay.config(bg=MAGENTA)
        self.overlay.overrideredirect(True)
        self.overlay.geometry(f"{width}x{height}+{left}+{top}")
        self.overlay.lift()
        self.overlay.wm_attributes("-topmost", True)
        self.overlay.wm_attributes("-disabled", True)
        self.overlay.wm_attributes("-transparentcolor", MAGENTA)

        self.overlay_canvas = tk.Canvas(self.overlay, bg=MAGENTA, highlightthickness=0,
                                        width=width, height=height)
        self.overlay_canvas.pack(fill="both", expand=True)
        self.overlay.update()

        try:
            # frame() returns the real top-level HWND as a hex string — this is
            # the verified way to get the correct handle for an overrideredirect
            # Toplevel (winfo_id() alone can return the wrong/child id).
            hwnd = int(self.overlay.frame(), 16)
            ex_style = (win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT |
                       win32con.WS_EX_NOACTIVATE | win32con.WS_EX_TOPMOST)
            win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
            self._append_log(f"👆 Overlay hwnd={hwnd} click-through enabled.", color=C["muted"])
        except Exception as ex:
            self._append_log(f"⚠ Could not set click-through: {ex}", color=C["gold"])

        self.overlay_rect = rect
        self.overlay_running = True
        self._last_tap_ts = 0
        self._append_log("👆 Show Taps enabled — watch LDPlayer for red circles.", color=C["accent"])
        self._poll_tap_file()

    def _stop_tap_overlay(self):
        self.overlay_running = False
        if hasattr(self, "overlay") and self.overlay is not None:
            try:
                self.overlay.destroy()
            except Exception:
                pass
            self.overlay = None
        self._append_log("👆 Show Taps disabled.", color=C["muted"])

    def _poll_tap_file(self):
        """Watch last_tap.json for new coordinates and draw a marker when it changes."""
        if not getattr(self, "overlay_running", False):
            return
        try:
            if os.path.exists(TAP_REPORT_FILE):
                mtime = os.path.getmtime(TAP_REPORT_FILE)
                if mtime != self._last_tap_ts:
                    self._last_tap_ts = mtime
                    with open(TAP_REPORT_FILE, "r") as f:
                        data = json.load(f)
                    kind = data.get("type", "tap")
                    if kind == "swipe":
                        self._draw_swipe_marker(data["x1"], data["y1"], data["x2"], data["y2"])
                    else:
                        self._draw_tap_marker(data["x"], data["y"])
        except Exception:
            pass
        self.after(80, self._poll_tap_file)

    def _scale_point(self, game_x, game_y):
        left, top, right, bottom = self.overlay_rect
        win_w, win_h = right - left, bottom - top
        GAME_W, GAME_H = 1600, 900  # LDPlayer default resolution
        return (game_x / GAME_W) * win_w, (game_y / GAME_H) * win_h

    def _draw_tap_marker(self, game_x, game_y):
        """Draw a fading red circle at the tap coordinate, scaled to the overlay window."""
        if not hasattr(self, "overlay_canvas"):
            return
        sx, sy = self._scale_point(game_x, game_y)

        R = 28  # big visible circle radius
        circle = self.overlay_canvas.create_oval(sx-R, sy-R, sx+R, sy+R,
                                                  outline="#ff3b3b", width=5)
        dot = self.overlay_canvas.create_oval(sx-6, sy-6, sx+6, sy+6,
                                              fill="#ff3b3b", outline="")
        self._animate_pulse(circle, dot, R, 0)

    def _draw_swipe_marker(self, gx1, gy1, gx2, gy2):
        """Draw a line + arrowhead from start to end for swipe/drag/hold gestures,
        plus pulsing circles at both ends so direction is obvious."""
        if not hasattr(self, "overlay_canvas"):
            return
        sx1, sy1 = self._scale_point(gx1, gy1)
        sx2, sy2 = self._scale_point(gx2, gy2)

        line = self.overlay_canvas.create_line(sx1, sy1, sx2, sy2,
                                               fill="#ff9b3b", width=5,
                                               arrow="last", arrowshape=(20,24,8))
        start_dot = self.overlay_canvas.create_oval(sx1-10, sy1-10, sx1+10, sy1+10,
                                                     fill="#3ad67a", outline="")
        end_circle = self.overlay_canvas.create_oval(sx2-24, sy2-24, sx2+24, sy2+24,
                                                      outline="#ff3b3b", width=5)
        self._animate_fade_then_delete([line, start_dot, end_circle], delay_ms=600)

    def _animate_fade_then_delete(self, items, delay_ms=600):
        """Simple timed cleanup for swipe markers (line doesn't need pulse growth)."""
        def cleanup():
            if not getattr(self, "overlay_running", False):
                return
            for item in items:
                try: self.overlay_canvas.delete(item)
                except Exception: pass
        self.after(delay_ms, cleanup)

    def _animate_pulse(self, circle, dot, base_r, step):
        """Expanding-fade animation so the circle is easy to spot, then disappears."""
        if not getattr(self, "overlay_running", False):
            try:
                self.overlay_canvas.delete(circle); self.overlay_canvas.delete(dot)
            except Exception: pass
            return
        steps = 10
        if step > steps:
            try:
                self.overlay_canvas.delete(circle); self.overlay_canvas.delete(dot)
            except Exception: pass
            return
        try:
            grow = step * 4
            coords = self.overlay_canvas.coords(circle)
            cx = (coords[0]+coords[2])/2
            cy = (coords[1]+coords[3])/2
            r = base_r + grow
            self.overlay_canvas.coords(circle, cx-r, cy-r, cx+r, cy+r)
            self.after(40, lambda: self._animate_pulse(circle, dot, base_r, step+1))
        except Exception:
            pass

    def _append_log(self, text, color=None):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", text + "\n")
        if color:
            # tag the just-inserted line with a color
            line_start = self.log_box.index("end-2l")
            line_end = self.log_box.index("end-1l")
            tag = f"c{len(self.log_lines)}"
            self.log_box.tag_config(tag, foreground=color)
            self.log_box.tag_add(tag, line_start, line_end)
        self.log_box.configure(state="disabled")
        self.log_box.see("end")
        self.log_lines.append(text)

    def _clear_logs(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.log_lines = []

    def _start_bot(self):
        if self.bot_process is not None and self.bot_process.poll() is None:
            return  # already running
        if not os.path.exists(CC_PY_FILE):
            self.led_text.configure(text="cc.py not found", text_color=C["danger"])
            self._append_log("⚠ cc.py not found in this folder.", color=C["danger"])
            return
        try:
            self._clear_logs()
            self._append_log("▶ Starting cc.py ...", color=C["success"])
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            self.bot_process = subprocess.Popen(
                ["python", "-u", CC_PY_FILE],
                cwd=SCRIPT_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            self.led.configure(text_color=C["success"])
            self.led_text.configure(text="Running", text_color=C["success"])
            self.start_btn.configure(state="disabled")
            self.stop_btn.configure(state="normal")
            self._stream_logs()
            self._watch_process()
        except Exception as ex:
            self.led_text.configure(text=f"Error: {ex}", text_color=C["danger"])
            self._append_log(f"⚠ Failed to start: {ex}", color=C["danger"])

    def _stream_logs(self):
        """Read cc.py's stdout line by line in a background thread."""
        def reader():
            proc = self.bot_process
            if not proc or not proc.stdout:
                return
            for line in proc.stdout:
                line = line.rstrip("\n")
                if line:
                    color = None
                    low = line.lower()
                    if "error" in low or "fail" in low:
                        color = C["danger"]
                    elif "warn" in low:
                        color = C["gold"]
                    elif "[attack]" in low or "[info]" in low:
                        color = C["accent"]
                    self.after(0, lambda l=line, c=color: self._append_log(l, color=c))
        threading.Thread(target=reader, daemon=True).start()

    def _watch_process(self):
        """Poll in background; if process ends on its own, reset buttons."""
        def watch():
            if self.bot_process:
                self.bot_process.wait()
            self.after(0, self._on_process_ended)
        threading.Thread(target=watch, daemon=True).start()

    def _on_process_ended(self):
        self.led.configure(text_color=C["danger"])
        self.led_text.configure(text="Stopped", text_color=C["muted"])
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._append_log("⏹ cc.py has stopped.", color=C["muted"])
        self.bot_process = None

    def _stop_bot(self):
        if self.bot_process is not None:
            try:
                self.bot_process.terminate()
            except Exception:
                pass
        self.led.configure(text_color=C["danger"])
        self.led_text.configure(text="Stopped", text_color=C["muted"])
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._append_log("⏹ Stopped by user.", color=C["muted"])
        self.bot_process = None

    def _bind_fast_scroll(self, scroll_frame):
        """Speed up mouse wheel scrolling — CTk default is very slow."""
        canvas = scroll_frame._parent_canvas
        SPEED = 6  # higher = faster scroll per wheel tick

        def _active_tab_is_config():
            try:
                return self.tabs.get() == "⚙ Config"
            except Exception:
                return True

        def _on_wheel(event):
            if not _active_tab_is_config():
                return  # let Logs textbox handle its own scrolling
            canvas.yview_scroll(int(-1 * (event.delta / 120) * SPEED), "units")
            return "break"

        def _on_wheel_linux_up(event):
            if not _active_tab_is_config():
                return
            canvas.yview_scroll(-SPEED, "units")
            return "break"

        def _on_wheel_linux_down(event):
            if not _active_tab_is_config():
                return
            canvas.yview_scroll(SPEED, "units")
            return "break"

        # bind_all overrides any widget-level bindings app-wide while this
        # tab/frame is active, which is what actually beats CTk's internal handler
        self.bind_all("<MouseWheel>", _on_wheel)
        self.bind_all("<Button-4>", _on_wheel_linux_up)
        self.bind_all("<Button-5>", _on_wheel_linux_down)

    def _build(self):
        config_tab = self.tabs.tab("⚙ Config")
        sf = ctk.CTkScrollableFrame(config_tab, fg_color=C["bg"],
                                    scrollbar_button_color=C["border"])
        sf.pack(fill="both", expand=True)
        p = sf
        self.scroll_frame = sf
        self._bind_fast_scroll(sf)

        # Header
        hdr = ctk.CTkFrame(p, fg_color=C["surf"], corner_radius=10,
                            border_width=1, border_color=C["border"])
        hdr.pack(fill="x", padx=14, pady=(14,0))
        inner = ctk.CTkFrame(hdr, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)
        ico = ctk.CTkFrame(inner, fg_color=C["danger"], corner_radius=8, width=38, height=38)
        ico.pack(side="left"); ico.pack_propagate(False)
        ctk.CTkLabel(ico, text="⚔", font=("Segoe UI",16), text_color="white").pack(expand=True)
        tb = ctk.CTkFrame(inner, fg_color="transparent")
        tb.pack(side="left", padx=(10,0))
        ctk.CTkLabel(tb, text="Troops Config", font=("Segoe UI",15,"bold"),
                     text_color=C["text"]).pack(anchor="w")
        ctk.CTkLabel(tb, text=JSON_FILE, font=("Segoe UI",9),
                     text_color=C["muted"]).pack(anchor="w")
        self.stat = ctk.CTkLabel(inner, text="● Loading",
                                 font=("Segoe UI",11,"bold"), text_color=C["success"])
        self.stat.pack(side="right")

        # Attack mode
        self._sec(p, "⚡", C["accent"], "ATTACK MODE")
        mc = self._card(p)
        ctk.CTkFrame(mc, fg_color="transparent", height=6).pack()
        br = ctk.CTkFrame(mc, fg_color="transparent")
        br.pack(fill="x", padx=10, pady=2)
        self.amv = ctk.StringVar(value="tap")
        self.btn_tap  = ctk.CTkButton(br, text="👆 TAP", width=90,
                                      fg_color=C["accent"], hover_color="#6aa0f8",
                                      font=("Segoe UI",11,"bold"),
                                      command=lambda: self._amode("tap"))
        self.btn_hold = ctk.CTkButton(br, text="✊ HOLD", width=90,
                                      fg_color=C["surf2"], hover_color=C["border"],
                                      font=("Segoe UI",11,"bold"),
                                      command=lambda: self._amode("hold"))
        self.btn_drag = ctk.CTkButton(br, text="🫳 DRAG", width=90,
                                      fg_color=C["surf2"], hover_color=C["border"],
                                      font=("Segoe UI",11,"bold"),
                                      command=lambda: self._amode("drag"))
        self.btn_tap.pack(side="left", padx=(0,6))
        self.btn_hold.pack(side="left", padx=(0,6))
        self.btn_drag.pack(side="left")
        self.amode_desc = ctk.CTkLabel(mc, text="Burst tap to deploy troops one by one.",
                                       font=("Segoe UI",10), text_color=C["muted"])
        self.amode_desc.pack(anchor="w", padx=10, pady=(4,8))

        # Troops
        sec_row = ctk.CTkFrame(p, fg_color="transparent")
        sec_row.pack(fill="x", padx=16, pady=(12,3))
        ctk.CTkLabel(sec_row, text="🪖", font=("Segoe UI",12),
                     text_color=C["text"]).pack(side="left")
        ctk.CTkLabel(sec_row, text="  TROOPS", font=("Segoe UI",10,"bold"),
                     text_color=C["muted"]).pack(side="left")
        self.active_badge = ctk.CTkLabel(sec_row, text="2 active", font=("Segoe UI",9,"bold"),
                                         text_color=C["accent"], fg_color="#16243d",
                                         corner_radius=10, padx=8, pady=2)
        self.active_badge.pack(side="right")

        tc = self._card(p)
        ctk.CTkFrame(tc, fg_color="transparent", height=6).pack()
        for i in range(1, 11):
            row = TroopRow(tc, i, 0, True, self._on_troop_chg)
            row.pack(fill="x", padx=10, pady=3)
            self.troop_rows.append(row)
        ctk.CTkFrame(tc, fg_color="transparent", height=6).pack()

        # Heroes
        self._sec(p, "👑", C["gold"], "HEROES — ABILITY DELAY")
        hc = self._card(p)
        ctk.CTkFrame(hc, fg_color="transparent", height=6).pack()
        for key, (icon, label) in HERO_LABELS.items():
            row = HeroRow(hc, icon, label, 20, self._chg)
            row.pack(fill="x", padx=10, pady=3)
            self.hero_rows[key] = row
        ctk.CTkFrame(hc, fg_color="transparent", height=6).pack()

        # Spells
        self._sec(p, "✨", C["elixir"], "SPELLS")
        spc = self._card(p)
        ctk.CTkFrame(spc, fg_color="transparent", height=6).pack()
        for key, icon in SPELL_ICONS.items():
            row = SpellRow(spc, icon, key.capitalize(), 0, 15, self._chg)
            row.pack(fill="x", padx=10, pady=3)
            self.spell_rows[key] = row
        ctk.CTkFrame(spc, fg_color="transparent", height=6).pack()

        # JSON preview
        self._sec(p, "📄", C["dark"], "JSON PREVIEW")
        jc = self._card(p)
        self.prev = ctk.CTkTextbox(jc, height=180, font=("Consolas",10.5),
                                   fg_color=C["bg"], text_color="#8fa3cc",
                                   border_width=0, state="disabled")
        self.prev.pack(fill="x", padx=8, pady=8)

        # Buttons
        bf = ctk.CTkFrame(p, fg_color="transparent")
        bf.pack(fill="x", padx=14, pady=(10,20))
        ctk.CTkButton(bf, text="🔄 Reload", width=90,
                      fg_color=C["surf2"], hover_color=C["border"],
                      border_width=1, border_color=C["border"],
                      font=("Segoe UI",13,"bold"), text_color=C["text"],
                      command=self._load).pack(side="left", padx=(0,8))
        ctk.CTkButton(bf, text="💾 Save to File",
                      fg_color=C["accent"], hover_color="#6aa0f8",
                      font=("Segoe UI",13,"bold"),
                      command=self._save).pack(side="left", fill="x", expand=True)

    # ── Helpers ──
    def _sec(self, p, icon, color, text):
        f = ctk.CTkFrame(p, fg_color="transparent")
        f.pack(anchor="w", padx=16, pady=(12,3))
        ctk.CTkLabel(f, text=icon, font=("Segoe UI",12), text_color=color).pack(side="left")
        ctk.CTkLabel(f, text=f"  {text}", font=("Segoe UI",10,"bold"),
                     text_color=C["muted"]).pack(side="left")

    def _card(self, p):
        f = ctk.CTkFrame(p, fg_color=C["surf"], corner_radius=10,
                         border_width=1, border_color=C["border"])
        f.pack(fill="x", padx=14, pady=(3,0))
        return f

    # ── Attack mode ──
    def _amode(self, m):
        self.amv.set(m)
        self.btn_tap.configure(fg_color=C["accent"] if m=="tap" else C["surf2"])
        self.btn_hold.configure(fg_color=C["accent"] if m=="hold" else C["surf2"])
        self.btn_drag.configure(fg_color=C["accent"] if m=="drag" else C["surf2"])
        desc = {"tap":"Burst tap to deploy troops one by one.",
                "hold":"Hold-point deploy — holds on a position to deploy.",
                "drag":"Drag and drop deploy across the battlefield."}
        self.amode_desc.configure(text=desc[m])
        self._chg()

    # ── Troops ──
    def _on_troop_chg(self):
        active = sum(1 for r in self.troop_rows if r.get_on() and r.get_count() > 0)
        self.active_badge.configure(text=f"{active} active")
        self._chg()

    # ── JSON ──
    def _build_json(self):
        troops = {}
        for i, r in enumerate(self.troop_rows, start=1):
            troops[f"troop_{i}"] = {"count": r.get_count(), "enabled": r.get_on()}
        heroes = {}
        for key, row in self.hero_rows.items():
            heroes[key] = {"ability_delay": row.get_delay()}
        spells = {}
        for key, row in self.spell_rows.items():
            spells[key] = {"count": row.get_count(), "deploy_delay": row.get_delay()}
        return {
            "attack_mode": self.amv.get(),
            "_attack_mode_options": "tap = burst tap deploy | hold = hold-point deploy | drag = drag and drop deploy",
            "troops": troops,
            "heroes": heroes,
            "spells": spells
        }

    def _chg(self, *_):
        txt = json.dumps(self._build_json(), indent=2)
        self.prev.configure(state="normal")
        self.prev.delete("1.0","end")
        self.prev.insert("1.0", txt)
        self.prev.configure(state="disabled")

    def _load(self):
        try:
            with open(JSON_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)

            self._amode(d.get("attack_mode", "tap"))

            troops = d.get("troops", {})
            for i, row in enumerate(self.troop_rows, start=1):
                t = troops.get(f"troop_{i}", {})
                row.set_val(t.get("count", 0), t.get("enabled", True))
            self._on_troop_chg()

            heroes = d.get("heroes", {})
            for key, row in self.hero_rows.items():
                row.set_val(heroes.get(key, {}).get("ability_delay", 20))

            spells = d.get("spells", {})
            for key, row in self.spell_rows.items():
                sp = spells.get(key, {})
                row.set_val(sp.get("count", 0), sp.get("deploy_delay", 15))

            self.stat.configure(text="● Loaded", text_color=C["success"])
            self._chg()
        except FileNotFoundError:
            self.stat.configure(text="⚠ File not found", text_color=C["danger"])
        except Exception as ex:
            self.stat.configure(text=f"⚠ {ex}", text_color=C["danger"])

    def _save(self):
        try:
            with open(JSON_FILE, "w", encoding="utf-8") as f:
                json.dump(self._build_json(), f, indent=2)
            self.stat.configure(text="✓ Saved", text_color=C["success"])
            self.after(2000, lambda: self.stat.configure(text="● Ready", text_color=C["success"]))
        except Exception as ex:
            self.stat.configure(text=f"⚠ {ex}", text_color=C["danger"])


if __name__ == "__main__":
    App().mainloop()
