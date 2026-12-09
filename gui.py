"""Gemini Live real vaqt tarjimon: Kengaytirilgan va qulay Admin Panel (tkinter).

Ishga tushirish:
    python gui.py

Xususiyatlar:
    - Bitta tugma bilan boshlash/to'xtatish
    - Mikrofonni tezda Mute/Unmute qilish (Space yoki M klavishi)
    - Jonli tarjima matnini kuzatish (Live Preview) va nusxalash
    - Caption ekranini ochish, havolasini nusxalash va ekranni tozalash (Clear)
    - Seans davomiyligi taymeri va ovoz darajasi (VU-meter)
    - Til, mikrofon, dinamik va API kalitni qulay sozlash
"""

import asyncio
import logging
import os
import sys
import queue
import re
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import ttk

from translator.audio import AudioIO, query_devices
from translator.captions import CaptionServer
from translator.config import Settings
from translator.env import load_env
from translator.session import TranslatorSession

# --------------------------------------------------------------------- ranglar
BG = "#0d1017"
CARD = "#161b26"
CARD_BORDER = "#252d3d"
FG = "#f0f3f8"
MUTED = "#8690a2"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#60a5fa"
STOP = "#ef4444"
STOP_HOVER = "#f87171"
MUTE_ACTIVE = "#dc2626"
MUTE_HOVER = "#ef4444"
OK = "#22c55e"
WARN = "#eab308"
ERR = "#f43f5e"
IDLE = "#4b5563"

FONT = "Segoe UI"

LANGUAGES = [
    ("en", "English"), ("ru", "Русский"), ("uz", "O'zbek"),
    ("tr", "Türkçe"), ("de", "Deutsch"), ("fr", "Français"),
    ("es", "Español"), ("it", "Italiano"), ("ar", "العربية"),
    ("zh", "中文"), ("ja", "日本語"), ("ko", "한국어"),
]
AUTO_DEVICE = "Avtomatik"

def get_icon_path(filename):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.path.abspath("."), filename)
# ---------------------------------------------------------------- orqa fon ishi
class QueueLogHandler(logging.Handler):
    """Ogohlantirish va xatolarni GUI navbatiga yuboradi."""

    def __init__(self, events: queue.Queue):
        super().__init__(level=logging.WARNING)
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        self.events.put(("detail", record.getMessage()))


class Worker(threading.Thread):
    """Tarjimonni alohida oqimda (o'z asyncio sikli bilan) ishga tushiradi."""

    def __init__(self, settings: Settings, events: queue.Queue):
        super().__init__(daemon=True)
        self.settings = settings
        self.events = events
        self.audio: AudioIO | None = None
        self.server: CaptionServer | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None

    def run(self) -> None:
        asyncio.run(self._main())

    def toggle_mute(self) -> bool:
        """Mikrofonni yoqadi yoki o'chiradi."""
        if self.audio:
            self.audio.user_muted = not self.audio.user_muted
            return self.audio.user_muted
        return False

    def clear_captions(self) -> None:
        """Caption ekranidagi matnlarni tozalaydi."""
        if self.server:
            self.server.clear()

    async def _main(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._task = asyncio.current_task()
        audio = AudioIO(self.settings)
        server = None
        try:
            if self.settings.captions:
                server = CaptionServer(self.settings.captions_port,
                                       self.settings.captions_lan,
                                       self.settings.target_lang)
                self.server = server
                try:
                    await server.start()
                    self.events.put(("captions_url", server.url))
                except OSError as exc:
                    server = None
                    self.server = None
                    self.events.put(("detail", f"Caption serveri ishga tushmadi: {exc}"))

            await audio.open()
            self.audio = audio

            def handle_caption(evt: dict) -> None:
                if server:
                    server.publish(evt)
                t = evt.get("t")
                if t == "text":
                    self.events.put(("live_text", evt.get("text", "")))
                elif t == "end":
                    self.events.put(("live_end", None))

            session = TranslatorSession(
                self.settings, audio,
                on_state=lambda state: self.events.put(("state", state)),
                on_caption=handle_caption,
            )
            await session.run()
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            self.events.put(("error", f"{type(exc).__name__}: {exc}"))
        finally:
            self.audio = None
            try:
                await asyncio.sleep(0.25)
            except asyncio.CancelledError:
                pass
            audio.close()
            if server is not None:
                try:
                    await server.stop()
                except Exception:
                    pass
            self.server = None
            self.events.put(("stopped", None))

    def stop(self) -> None:
        if self._loop and self._task:
            self._loop.call_soon_threadsafe(self._task.cancel)


# ------------------------------------------------------------------------ GUI
class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("SAMSU Live — Admin Panel")
        self.iconbitmap(get_icon_path("icon.ico"))
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(480, 620)

        self.events: queue.Queue = queue.Queue()
        self.worker: Worker | None = None
        self._level = 0.0
        self._error_shown = False
        self._is_muted = False
        self._start_time: float | None = None
        self.caption_url: str | None = None

        handler = QueueLogHandler(self.events)
        logger = logging.getLogger("translator")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        self._load_devices()
        self._setup_style()
        self._build()
        self._set_status(IDLE, "Tayyor")

        # Klaviatura tezkor tugmalari
        self.bind("<space>", self._on_space_key)
        self.bind("<m>", lambda e: self._toggle_mute())
        self.bind("<M>", lambda e: self._toggle_mute())

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(50, self._poll)
        self._update_timer()

    # ------------------------------------------------------------- tayyorgarlik
    def _load_devices(self) -> None:
        self.input_names = [AUTO_DEVICE]
        self.output_names = [AUTO_DEVICE]
        try:
            seen_in, seen_out = set(), set()
            for idx, name, has_in, has_out in query_devices():
                label = f"[{idx}] {name}"
                if has_in and name not in seen_in:
                    seen_in.add(name)
                    self.input_names.append(label)
                if has_out and name not in seen_out:
                    seen_out.add(name)
                    self.output_names.append(label)
        except Exception:
            pass

    def _setup_style(self) -> None:
        self.option_add("*TCombobox*Listbox.background", CARD)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.option_add("*TCombobox*Listbox.font", (FONT, 10))

        s = ttk.Style(self)
        s.theme_use("clam")

        s.configure("TCombobox", fieldbackground=CARD, background=CARD,
                    foreground=FG, arrowcolor=MUTED, bordercolor=CARD_BORDER,
                    lightcolor=CARD_BORDER, darkcolor=CARD_BORDER, padding=7,
                    selectbackground=CARD, selectforeground=FG)
        s.map("TCombobox",
              fieldbackground=[("readonly", CARD), ("disabled", BG)],
              foreground=[("disabled", MUTED)],
              arrowcolor=[("disabled", IDLE)],
              bordercolor=[("focus", ACCENT)])

        s.configure("TEntry", fieldbackground=CARD, foreground=FG,
                    insertcolor=FG, bordercolor=CARD_BORDER, lightcolor=CARD_BORDER,
                    darkcolor=CARD_BORDER, padding=7)
        s.map("TEntry", bordercolor=[("focus", ACCENT)],
              fieldbackground=[("disabled", BG)],
              foreground=[("disabled", MUTED)])

        s.configure("TCheckbutton", background=CARD, foreground=FG,
                    font=(FONT, 9), focuscolor=CARD)
        s.map("TCheckbutton",
              background=[("active", CARD)],
              foreground=[("disabled", MUTED)],
              indicatorbackground=[("selected", ACCENT), ("!selected", BG)],
              indicatorforeground=[("selected", "#ffffff")])

        s.configure("Level.Horizontal.TProgressbar", troughcolor=BG,
                    background=OK, bordercolor=CARD_BORDER, lightcolor=OK,
                    darkcolor=OK, thickness=6)

    def _label(self, parent, text, size=10, color=MUTED, bold=False, **kw):
        font = (FONT + (" Semibold" if bold else ""), size)
        bg = kw.pop("bg", parent.cget("bg"))
        return tk.Label(parent, text=text, bg=bg, fg=color, font=font, **kw)

    # ------------------------------------------------------------------ interfeys
    def _build(self) -> None:
        # Asosiy scroll/container
        container = tk.Frame(self, bg=BG, padx=22, pady=18)
        container.pack(fill="both", expand=True)

        # 1. BOSH QISM: Sarlavha + Status badge + Taymer
        head = tk.Frame(container, bg=BG)
        head.pack(fill="x", pady=(0, 14))

        left_head = tk.Frame(head, bg=BG)
        left_head.pack(side="left")
        self._label(left_head, "SAMSU Live", 18, FG, bold=True).pack(anchor="w")
        self._label(left_head, "Admin Boshqaruv Paneli", 9, MUTED).pack(anchor="w")

        right_head = tk.Frame(head, bg=BG)
        right_head.pack(side="right", anchor="e")

        self.timer_label = self._label(right_head, "⏱ 00:00:00", 11, MUTED, bold=True)
        self.timer_label.pack(anchor="e")

        status_pill = tk.Frame(right_head, bg=CARD, highlightbackground=CARD_BORDER,
                               highlightthickness=1, padx=8, pady=3)
        status_pill.pack(anchor="e", pady=(4, 0))
        self.dot = tk.Canvas(status_pill, width=9, height=9, bg=CARD, highlightthickness=0)
        self.dot.pack(side="left", padx=(0, 6))
        self.dot_item = self.dot.create_oval(1, 1, 8, 8, fill=IDLE, outline="")
        self.status_label = self._label(status_pill, "Tayyor", 10, FG, bold=True)
        self.status_label.pack(side="left")

        # Xatolik / qo'shimcha ma'lumot qatori
        self.detail_label = self._label(container, "", 9, MUTED, wraplength=440, justify="left")
        self.detail_label.pack(anchor="w", pady=(0, 10))

        # 2. ASOSIY BOSHQARUV TUGMALARI (Action Bar)
        actions = tk.Frame(container, bg=BG)
        actions.pack(fill="x", pady=(0, 14))

        self.button = tk.Button(
            actions, text="▶  Boshlash", command=self._toggle,
            bg=ACCENT, fg="#ffffff", activebackground=ACCENT_HOVER,
            activeforeground="#ffffff", font=(FONT + " Semibold", 11),
            relief="flat", bd=0, cursor="hand2", pady=9, width=15,
        )
        self.button.pack(side="left", fill="x", expand=True, padx=(0, 6))

        # Mikrofonni o'chirish (Mute) tugmasi
        self.mute_btn = tk.Button(
            actions, text="🎤 Mikrofon: Ochiq", command=self._toggle_mute,
            bg=CARD, fg=FG, activebackground=CARD_BORDER, activeforeground=FG,
            font=(FONT + " Semibold", 10), relief="flat", bd=0, cursor="hand2",
            pady=9, state="disabled", highlightbackground=CARD_BORDER, highlightthickness=1,
        )
        self.mute_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        # Captionni tozalash tugmasi
        self.clear_btn = tk.Button(
            actions, text="🗑 Tozalash", command=self._clear_captions,
            bg=CARD, fg=MUTED, activebackground=CARD_BORDER, activeforeground=FG,
            font=(FONT, 10), relief="flat", bd=0, cursor="hand2",
            pady=9, state="disabled", highlightbackground=CARD_BORDER, highlightthickness=1,
        )
        self.clear_btn.pack(side="left", padx=(0, 0))

        # 3. JONLI MONITORING KARTASI (VU Meter + Live Preview)
        mon_card = tk.Frame(container, bg=CARD, highlightbackground=CARD_BORDER,
                            highlightthickness=1, padx=14, pady=12)
        mon_card.pack(fill="x", pady=(0, 14))

        # Mikrofon darajasi
        meter_head = tk.Frame(mon_card, bg=CARD)
        meter_head.pack(fill="x")
        self._label(meter_head, "Mikrofon signali", 9, MUTED, bold=True).pack(side="left")
        self.meter_pct = self._label(meter_head, "0%", 9, MUTED)
        self.meter_pct.pack(side="right")

        self.meter = ttk.Progressbar(mon_card, style="Level.Horizontal.TProgressbar",
                                     maximum=100)
        self.meter.pack(fill="x", pady=(5, 8))

        # Jonli tarjima ko'rinishi (Live Preview)
        prev_head = tk.Frame(mon_card, bg=CARD)
        prev_head.pack(fill="x", pady=(2, 4))
        self._label(prev_head, "Jonli tarjima matni", 9, MUTED, bold=True).pack(side="left")

        copy_text_btn = tk.Label(prev_head, text="📋 Nusxalash", bg=CARD, fg=ACCENT,
                                 font=(FONT, 9), cursor="hand2")
        copy_text_btn.pack(side="right")
        copy_text_btn.bind("<Button-1>", lambda e: self._copy_transcript())

        self.transcript_box = tk.Text(
            mon_card, height=4, bg=BG, fg=FG, insertbackground=FG,
            font=(FONT, 10), relief="flat", bd=0, wrap="word", padx=8, pady=6,
            highlightbackground=CARD_BORDER, highlightthickness=1
        )
        self.transcript_box.pack(fill="x")
        self.transcript_box.insert("1.0", "Hali tarjima boshlanmadi. Boshlash tugmasini bosing...")
        self.transcript_box.config(state="disabled")

        # 4. SOZLAMALAR KARTASI (Til, Qurilmalar, Caption)
        cfg_card = tk.Frame(container, bg=CARD, highlightbackground=CARD_BORDER,
                            highlightthickness=1, padx=14, pady=12)
        cfg_card.pack(fill="x", pady=(0, 14))

        self._label(cfg_card, "Sozlamalar va Qurilmalar", 10, FG, bold=True).pack(anchor="w", pady=(0, 8))

        # Til tanlash
        lang_row = tk.Frame(cfg_card, bg=CARD)
        lang_row.pack(fill="x", pady=(0, 8))
        self._label(lang_row, "Tarjima tili:", 9, MUTED).pack(side="left", padx=(0, 10))
        self.lang_var = tk.StringVar(value="en — English")
        self.lang_box = ttk.Combobox(
            lang_row, textvariable=self.lang_var, state="readonly", font=(FONT, 10),
            values=[f"{code} — {name}" for code, name in LANGUAGES], width=18,
        )
        self.lang_box.pack(side="right", fill="x", expand=True)

        # Mikrofon qurilmasi
        in_row = tk.Frame(cfg_card, bg=CARD)
        in_row.pack(fill="x", pady=(0, 8))
        self._label(in_row, "Mikrofon:", 9, MUTED).pack(side="left", padx=(0, 10))
        self.input_var = tk.StringVar(value=AUTO_DEVICE)
        self.input_box = ttk.Combobox(
            in_row, textvariable=self.input_var, values=self.input_names,
            state="readonly", font=(FONT, 9), width=24,
        )
        self.input_box.pack(side="right", fill="x", expand=True)

        # Dinamik qurilmasi
        out_row = tk.Frame(cfg_card, bg=CARD)
        out_row.pack(fill="x", pady=(0, 8))
        self._label(out_row, "Dinamik:", 9, MUTED).pack(side="left", padx=(0, 10))
        self.output_var = tk.StringVar(value=AUTO_DEVICE)
        self.output_box = ttk.Combobox(
            out_row, textvariable=self.output_var, values=self.output_names,
            state="readonly", font=(FONT, 9), width=24,
        )
        self.output_box.pack(side="right", fill="x", expand=True)

        # Bayroqchalar (Checkboxes)
        chk_row = tk.Frame(cfg_card, bg=CARD)
        chk_row.pack(fill="x", pady=(4, 0))

        self.headphones_var = tk.BooleanVar(value=False)
        self.headphones_check = ttk.Checkbutton(
            chk_row, text="Quloqchin (Aks-sadosiz)", variable=self.headphones_var
        )
        self.headphones_check.pack(side="left", padx=(0, 14))

        self.captions_var = tk.BooleanVar(value=True)
        self.captions_check = ttk.Checkbutton(
            chk_row, text="Caption ekrani", variable=self.captions_var
        )
        self.captions_check.pack(side="left", padx=(0, 14))

        self.lan_var = tk.BooleanVar(value=False)
        self.lan_check = ttk.Checkbutton(
            chk_row, text="Wi-Fi / LAN", variable=self.lan_var
        )
        self.lan_check.pack(side="left")

        # 5. CAPTION BOSHQARUVI (Havolalar va nusxalash)
        self.cap_bar = tk.Frame(container, bg=CARD, highlightbackground=CARD_BORDER,
                                highlightthickness=1, padx=12, pady=9)
        # Faqat caption yoqilganda ko'rinadi

        cap_left = tk.Frame(self.cap_bar, bg=CARD)
        cap_left.pack(side="left")
        self.cap_url_label = self._label(cap_left, "Caption: tayyor", 9, FG)
        self.cap_url_label.pack(anchor="w")

        cap_right = tk.Frame(self.cap_bar, bg=CARD)
        cap_right.pack(side="right")

        self.open_cap_btn = tk.Label(cap_right, text="🌐 Ochish", bg=CARD, fg=ACCENT,
                                     font=(FONT + " Semibold", 9), cursor="hand2")
        self.open_cap_btn.pack(side="left", padx=(0, 10))
        self.open_cap_btn.bind("<Button-1>", lambda e: self._open_captions())

        self.copy_cap_btn = tk.Label(cap_right, text="⎘ Havolani nusxalash", bg=CARD, fg=MUTED,
                                     font=(FONT, 9), cursor="hand2")
        self.copy_cap_btn.pack(side="left")
        self.copy_cap_btn.bind("<Button-1>", lambda e: self._copy_caption_url())

        # 6. API KALIT (Kengaytirilgan panel)
        key_frame = tk.Frame(container, bg=BG)
        key_frame.pack(fill="x", pady=(4, 0))

        key_head = tk.Frame(key_frame, bg=BG)
        key_head.pack(fill="x", pady=(0, 3))
        self._label(key_head, "API_KEY", 8, MUTED).pack(side="left")

        self.key_vis_label = tk.Label(key_head, text="Ko'rsatish", bg=BG, fg=MUTED,
                                      font=(FONT, 8), cursor="hand2")
        self.key_vis_label.pack(side="right")
        self.key_vis_label.bind("<Button-1>", lambda e: self._toggle_key_visibility())

        self.key_var = tk.StringVar(value=os.environ.get("GEMINI_API_KEY", ""))
        self.key_entry = ttk.Entry(key_frame, textvariable=self.key_var, show="•",
                                   font=(FONT, 9))
        self.key_entry.pack(fill="x")

        # Pastki eslatma
        self._label(container, "💡 Tezkor klavishlar: Space yoki M — Mikrofonni o'chirish/yoqish",
                    8, MUTED).pack(anchor="w", pady=(8, 0))

    # ------------------------------------------------------------------ harakatlar
    def _on_space_key(self, event) -> None:
        # Agar fokus matn kiritish maydonida bo'lmasa, Mute/Unmute qilamiz
        focused = self.focus_get()
        if focused != self.key_entry:
            self._toggle_mute()

    def _toggle_mute(self) -> None:
        if self.worker and self.worker.audio:
            self._is_muted = self.worker.toggle_mute()
            self._update_mute_ui()

    def _update_mute_ui(self) -> None:
        if self._is_muted:
            self.mute_btn.config(
                text="🔇 Mikrofon: O'CHIQLIK", bg=MUTE_ACTIVE, fg="#ffffff",
                activebackground=MUTE_HOVER, activeforeground="#ffffff"
            )
            self._set_status(ERR, "Mikrofon o'chiq (Mute)")
        else:
            self.mute_btn.config(
                text="🎤 Mikrofon: Ochiq", bg=CARD, fg=FG,
                activebackground=CARD_BORDER, activeforeground=FG
            )
            if self.worker:
                self._set_status(OK, "Tinglayapman")

    def _clear_captions(self) -> None:
        if self.worker:
            self.worker.clear_captions()
            # Local preview ni ham tozalaymiz
            self.transcript_box.config(state="normal")
            self.transcript_box.delete("1.0", "end")
            self.transcript_box.insert("1.0", "(Matn tozalandi)\n")
            self.transcript_box.config(state="disabled")

    def _copy_caption_url(self) -> None:
        if self.caption_url:
            self.clipboard_clear()
            self.clipboard_append(self.caption_url)
            old_text = self.copy_cap_btn.cget("text")
            self.copy_cap_btn.config(text="✓ Nusxalandi!", fg=OK)
            self.after(1500, lambda: self.copy_cap_btn.config(text=old_text, fg=MUTED))

    def _copy_transcript(self) -> None:
        text = self.transcript_box.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)

    def _toggle_key_visibility(self) -> None:
        if self.key_entry.cget("show") == "•":
            self.key_entry.config(show="")
            self.key_vis_label.config(text="Yashirish")
        else:
            self.key_entry.config(show="•")
            self.key_vis_label.config(text="Ko'rsatish")

    def _update_timer(self) -> None:
        if self._start_time and self.worker:
            elapsed = int(time.time() - self._start_time)
            h = elapsed // 3600
            m = (elapsed % 3600) // 60
            s = elapsed % 60
            self.timer_label.config(text=f"⏱ {h:02d}:{m:02d}:{s:02d}", fg=FG)
        else:
            self.timer_label.config(text="⏱ 00:00:00", fg=MUTED)
        self.after(1000, self._update_timer)

    # ------------------------------------------------------------------ holatlar
    def _set_status(self, color: str, text: str, detail: str = "") -> None:
        self.dot.itemconfig(self.dot_item, fill=color)
        self.status_label.config(text=text)
        if detail:
            self.detail_label.config(text=detail)

    def _set_controls(self, enabled: bool) -> None:
        state = "readonly" if enabled else "disabled"
        for box in (self.lang_box, self.input_box, self.output_box):
            box.config(state=state)
        for check in (self.headphones_check, self.captions_check, self.lan_check):
            check.config(state="normal" if enabled else "disabled")
        self.key_entry.config(state="normal" if enabled else "disabled")

    # -------------------------------------------------------------------- harakat
    @staticmethod
    def _device_index(label: str) -> int | None:
        match = re.match(r"\[(\d+)\]", label)
        return int(match.group(1)) if match else None

    def _toggle(self) -> None:
        if self.worker is None:
            self._start()
        else:
            self._stop()

    def _start(self) -> None:
        key = self.key_var.get().strip()
        if not key:
            self._set_status(ERR, "API kalit kerak",
                             "Iltimos, pastda API_KEY kiriting.")
            self.key_entry.focus_set()
            return

        settings = Settings(
            api_key=key,
            target_lang=self.lang_var.get().split(" ")[0],
            input_device=self._device_index(self.input_var.get()),
            output_device=self._device_index(self.output_var.get()),
            echo_gate=not self.headphones_var.get(),
            captions=self.captions_var.get(),
            captions_lan=self.lan_var.get(),
        )
        self._error_shown = False
        self._is_muted = False
        self._start_time = time.time()

        self.worker = Worker(settings, self.events)
        self.worker.start()

        self._set_controls(False)
        self.button.config(text="⏹  To'xtatish", bg=STOP, activebackground=STOP_HOVER)
        self.mute_btn.config(state="normal")
        self.clear_btn.config(state="normal")
        self._update_mute_ui()
        self._set_status(WARN, "Ulanmoqda…")

        self.transcript_box.config(state="normal")
        self.transcript_box.delete("1.0", "end")
        self.transcript_box.config(state="disabled")

    def _stop(self) -> None:
        if self.worker:
            self.worker.stop()
        self.button.config(text="To'xtatilmoqda…", state="disabled")
        self._set_status(WARN, "To'xtatilmoqda…")

    def _open_captions(self) -> None:
        if self.caption_url:
            webbrowser.open(self.caption_url)

    def _on_close(self) -> None:
        if self.worker:
            self.worker.stop()
            self.worker.join(timeout=2.0)
        self.destroy()

    # ---------------------------------------------------------------- yangilanish
    def _poll(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                self._handle_event(kind, value)
        except queue.Empty:
            pass
        self._update_meter()
        self.after(50, self._poll)

    def _handle_event(self, kind: str, value) -> None:
        if kind == "state":
            if value == "connected":
                if not self._is_muted:
                    self._set_status(OK, "Tinglayapman")
            elif value == "reconnecting":
                self._set_status(WARN, "Qayta ulanmoqda…",
                                 self.detail_label.cget("text"))
        elif kind == "detail":
            if self.worker is not None and not self._error_shown:
                self.detail_label.config(text=value)
        elif kind == "captions_url":
            self.caption_url = value
            self.cap_url_label.config(text=f"URL: {value}")
            self.cap_bar.pack(fill="x", pady=(0, 14), after=self.meter.master)
        elif kind == "live_text":
            self.transcript_box.config(state="normal")
            self.transcript_box.insert("end", value)
            self.transcript_box.see("end")
            self.transcript_box.config(state="disabled")
        elif kind == "live_end":
            self.transcript_box.config(state="normal")
            self.transcript_box.insert("end", "\n")
            self.transcript_box.see("end")
            self.transcript_box.config(state="disabled")
        elif kind == "error":
            self._error_shown = True
            self._set_status(ERR, "Xatolik", value)
        elif kind == "stopped":
            self.worker = None
            self._start_time = None
            self.cap_bar.pack_forget()
            self._level = 0.0
            self.meter["value"] = 0
            self.meter_pct.config(text="0%")
            self._set_controls(True)
            self.button.config(text="▶  Boshlash", bg=ACCENT, activebackground=ACCENT_HOVER, state="normal")
            self.mute_btn.config(state="disabled")
            self.clear_btn.config(state="disabled")
            if not self._error_shown:
                self._set_status(IDLE, "Tayyor")

    def _update_meter(self) -> None:
        audio = self.worker.audio if self.worker else None
        if audio is None:
            return
        target = min(100.0, audio.mic_level / 2500.0 * 100.0)
        self._level = target if target > self._level else self._level * 0.85
        self.meter["value"] = self._level
        self.meter_pct.config(text=f"{int(self._level)}%")

        if self._is_muted:
            return

        if self.status_label.cget("text") in ("Tinglayapman", "Tarjima qilinmoqda"):
            if audio.gate.muted:
                self.status_label.config(text="Tarjima qilinmoqda")
            else:
                self.status_label.config(text="Tinglayapman")


def main() -> None:
    load_env()
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
