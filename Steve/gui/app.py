"""
Steve AI Assistant – GUI Application (Modern 3D Redesign)
==========================================================
A fully redesigned modern CustomTkinter GUI with:
  • Glassmorphism / gradient dark theme (cyber palette)
  • Jarvis-style 3D holographic orb with animated depth
  • Animated 3D gauge rings for system monitoring
  • Ambient floating particle background
  • Side-aligned chat bubbles with gradient avatars
  • Sleek header with live clock + status pill
  • Refined sidebar with active indicators
  • Sectioned glass settings cards (pack/grid bug fixed)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import customtkinter as ctk
import threading
import queue
import time
import math
import json
import random
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, List, Dict, Any
from dataclasses import dataclass

from config import settings, logger, PATHS, Theme
from assistant.speech import speech_engine, SpeechState
from assistant.listen import listener, ListenState
from assistant.wakeword import wakeword_detector, WakeWordState
from assistant.ai import ai_engine
from assistant.commands import command_processor, Intent
from assistant.database import db
from assistant.system_monitor import system_monitor
from assistant.automation import automation
from assistant.memory import memory_manager
from assistant.plugins import plugin_manager


# ─── Configure CustomTkinter ────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ─── Modern UI Palette (Cyber / Glass) ──────────────────────────────────────
class UI:
    """Modern cyber/glass color palette for the redesigned Steve UI."""
    BG = "#070b18"            # main deep-navy background
    BG_DEEP = "#05070f"
    SIDEBAR = "#0a1022"
    HEADER = "#0c1328"
    CARD = "#0f1730"
    CARD_HOVER = "#152043"
    GLASS = "#101a36"
    INPUT = "#0d1530"
    BORDER = "#1c2b50"
    BORDER_LIGHT = "#2c4474"
    TEXT = "#eaf2ff"
    TEXT_DIM = "#9db1d6"
    TEXT_MUTED = "#55698f"
    ACCENT1 = "#00d4ff"       # cyan
    ACCENT2 = "#00ffaa"       # mint
    ACCENT3 = "#7a5cff"       # violet
    ACCENT4 = "#ff9f43"       # orange
    SUCCESS = "#00e68a"
    WARNING = "#ffb347"
    ERROR = "#ff5c6a"
    USER_BUBBLE = "#0e3b52"
    STEVE_BUBBLE = "#121d3e"


def _blend(c1: str, c2: str, t: float) -> str:
    """Blend two hex colors by ratio t (0 -> c1, 1 -> c2)."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


# ─── Custom 3D Widgets ──────────────────────────────────────────────────────

class ParticleCanvas(ctk.CTkCanvas):
    """Ambient background with drifting depth particles."""

    def __init__(self, master, density: int = 34, **kwargs):
        super().__init__(master, highlightthickness=0, bg=kwargs.pop("bg", UI.BG_DEEP), **kwargs)
        self._density = density
        self._particles: List[Dict[str, Any]] = []
        self._phase = 0.0
        self._anim_id = None
        self._spawn()
        self._anim()

    def _spawn(self):
        w = self.winfo_width() or 900
        h = self.winfo_height() or 600
        colors = [UI.ACCENT1, UI.ACCENT3, UI.ACCENT2, "#3a5bb0"]
        for _ in range(self._density):
            self._particles.append({
                "x": random.uniform(0, w),
                "y": random.uniform(0, h),
                "r": random.uniform(0.7, 2.4),
                "vx": random.uniform(-0.12, 0.12),
                "vy": random.uniform(-0.35, -0.08),
                "c": random.choice(colors),
                "z": random.uniform(0.3, 1.0),   # depth factor
            })

    def _anim(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        self._phase += 0.02
        for p in self._particles:
            p["x"] += p["vx"] * p["z"]
            p["y"] += p["vy"] * p["z"]
            if p["y"] < -6:
                p["y"] = h + 6
                p["x"] = random.uniform(0, w)
            if p["x"] < -6:
                p["x"] = w + 6
            if p["x"] > w + 6:
                p["x"] = -6
            # Twinkle via depth
            tw = 0.45 + 0.35 * math.sin(self._phase * 3 + p["x"] * 0.02)
            size = p["r"] * p["z"]
            color = _blend(p["c"], UI.BG, 1 - tw)
            self.create_oval(p["x"] - size, p["y"] - size,
                             p["x"] + size, p["y"] + size,
                             fill=color, outline="")
        self._anim_id = self.after(50, self._anim)


class HoloOrb(ctk.CTkCanvas):
    """Jarvis-style animated 3D holographic orb.

    Draws a shaded sphere wrapped in rotating longitude/latitude
    wireframe lines with a moving highlight, plus a breathing glow.
    """

    def __init__(self, master, size: int = 140, bg: str = UI.BG, **kwargs):
        super().__init__(master, width=size, height=size,
                         highlightthickness=0, bg=bg, **kwargs)
        self._size = size
        self._c = size // 2
        self._R = size * 0.30
        self._phase = 0.0
        self._state = "idle"
        self._anim_id = None
        self._step()

    def set_state(self, state: str):
        self._state = state

    def _colors(self):
        if self._state == "listening":
            return UI.ACCENT2, UI.ACCENT1
        if self._state == "speaking":
            return UI.ACCENT3, UI.ACCENT1
        if self._state == "thinking":
            return UI.ACCENT4, "#ff5c6a"
        return UI.ACCENT1, UI.ACCENT3

    def _step(self):
        self._draw()
        self._anim_id = self.after(50, self._step)

    def _draw(self):
        self.delete("all")
        self._phase += 0.10
        cx, cy, R = self._c, self._c, self._R
        c1, c2 = self._colors()
        bg = self["bg"]

        # Breathing outer glow (depth halo)
        breath = 0.75 + 0.25 * math.sin(self._phase)
        for i in range(7, 0, -1):
            rr = R + i * 6
            color = _blend(c1, bg, 1 - (i / 9) * breath)
            self.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                             outline=color, width=2)

        # Sphere body: concentric shaded gradient (3D volume)
        steps = 14
        for i in range(steps, 0, -1):
            t = i / steps
            rr = R * t
            color = _blend(c2, c1, t)
            self.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                             fill=color, outline="")

        # Dark shading crescent (light source top-left -> depth)
        for i in range(6):
            t = i / 6
            rr = R * (0.55 + 0.45 * t)
            color = _blend("#000000", c2, 0.18 + 0.35 * t)
            self.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                            start=25, extent=180, style="arc",
                            outline=color, width=int(2 + i))

        # Rotating longitude lines (3D globe wireframe)
        for i in range(7):
            angle = self._phase + i * (math.pi / 3.5)
            rx = R * abs(math.cos(angle))
            depth = math.cos(angle)
            if rx < 1.5:
                continue
            if depth >= 0:
                line_color = _blend(c1, "#ffffff", 0.40)
            else:
                line_color = _blend(c1, bg, 0.55)
            width = 2 if abs(depth) > 0.8 else 1
            self.create_oval(cx - rx, cy - R, cx + rx, cy + R,
                             outline=line_color, width=width)

        # Latitude rings
        for j in range(4):
            lat = -R + (j + 1) * (2 * R / 5)
            h = R * 0.28
            color = _blend(c1, bg, 0.35)
            self.create_oval(cx - R, cy + lat - h, cx + R, cy + lat + h,
                             outline=color, width=1)

        # Moving specular highlight
        hx = cx + math.cos(self._phase * 0.9) * R * 0.5
        hy = cy - math.sin(self._phase * 0.9) * R * 0.5
        self.create_oval(hx - 6, hy - 6, hx + 6, hy + 6,
                         fill="#ffffff", outline="")
        self.create_oval(hx - 3, hy - 3, hx + 3, hy + 3,
                         fill=_blend("#ffffff", c1, 0.3), outline="")

        # State caption
        caption = {"idle": "READY", "listening": "LISTENING",
                   "speaking": "SPEAKING", "thinking": "THINKING"}.get(
                       self._state, "READY")
        self.create_text(cx, cy + R + 26, text=caption,
                         font=("Segoe UI", 9, "bold"), fill=c1)

    def destroy(self):
        if self._anim_id:
            self.after_cancel(self._anim_id)
        super().destroy()


class Avatar(ctk.CTkCanvas):
    """Round gradient avatar."""

    def __init__(self, master, size: int = 34, label: str = "S",
                 colors=(UI.ACCENT3, UI.ACCENT1), bg: str = UI.CARD, **kwargs):
        super().__init__(master, width=size, height=size,
                         highlightthickness=0, bg=bg, **kwargs)
        self._size = size
        self._c = size // 2
        self._label = label
        self._c1, self._c2 = colors
        self._draw()

    def _draw(self):
        cx, cy = self._c, self._c
        r = self._size // 2 - 2
        steps = 12
        for i in range(steps, 0, -1):
            t = i / steps
            rr = r * t
            color = _blend(self._c2, self._c1, t)
            self.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                             fill=color, outline="")
        # Inner highlight
        self.create_oval(cx - r * 0.35, cy - r * 0.55, cx + r * 0.35,
                         cy + r * 0.1, fill=_blend("#ffffff", self._c1, 0.35),
                         outline="")
        self.create_text(cx, cy + 0.5, text=self._label, fill="#ffffff",
                         font=("Segoe UI", 13, "bold"))


class GaugeRing(ctk.CTkCanvas):
    """Animated 3D circular progress gauge with glow."""

    def __init__(self, master, size: int = 150, color: str = UI.ACCENT1,
                 bg: str = UI.CARD, **kwargs):
        super().__init__(master, width=size, height=size,
                         highlightthickness=0, bg=bg, **kwargs)
        self._size = size
        self._c = size // 2
        self._r = size * 0.38
        self._color = color
        self._target = 0.0
        self._current = 0.0
        self._value_text = "--"
        self._sub_text = ""
        self._anim_id = None
        self._tick()

    def set_value(self, percent: float, value_text: str = None, sub_text: str = None):
        self._target = max(0.0, min(1.0, percent))
        if value_text is not None:
            self._value_text = value_text
        if sub_text is not None:
            self._sub_text = sub_text

    def _tick(self):
        self._current += (self._target - self._current) * 0.16
        if abs(self._target - self._current) < 0.004:
            self._current = self._target
        self._draw()
        self._anim_id = self.after(30, self._tick)

    def _draw(self):
        self.delete("all")
        cx, cy, r = self._c, self._c, self._r
        # Background track
        self.create_arc(cx - r, cy - r, cx + r, cy + r, start=135, extent=270,
                        style="arc", outline=UI.BORDER, width=13)
        # 3D glow track behind progress
        self.create_arc(cx - r, cy - r, cx + r, cy + r, start=135, extent=270,
                        style="arc", outline=_blend(self._color, UI.CARD, 0.72), width=19)
        # Progress arc with layered glow
        end = 135 + 270 * self._current
        for width, bright in ((16, 0.35), (12, 0.18), (8, 0.0)):
            color = _blend(self._color, "#ffffff", bright)
            self.create_arc(cx - r, cy - r, cx + r, cy + r, start=135,
                            extent=max(0.0, end - 135), style="arc",
                            outline=color, width=width)
        # End cap dot
        if self._current > 0.02:
            ang = math.radians(end)
            ex = cx + r * math.cos(ang)
            ey = cy - r * math.sin(ang)
            self.create_oval(ex - 4, ey - 4, ex + 4, ey + 4,
                             fill=_blend(self._color, "#ffffff", 0.3),
                             outline="")
        # Center value
        self.create_text(cx, cy - 8, text=self._value_text,
                         fill=UI.TEXT, font=("Segoe UI", 22, "bold"))
        self.create_text(cx, cy + 18, text=self._sub_text,
                         fill=UI.TEXT_DIM, font=("Segoe UI", 9))

    def destroy(self):
        if self._anim_id:
            self.after_cancel(self._anim_id)
        super().destroy()


class GaugeCard(ctk.CTkFrame):
    """Glass card wrapping a 3D gauge ring."""

    def __init__(self, master, title: str, icon: str, color: str, size: int = 150, **kwargs):
        super().__init__(master, fg_color=UI.CARD, corner_radius=14,
                         border_width=1, border_color=UI.BORDER, **kwargs)
        self.grid_columnconfigure(0, weight=1)

        self._ring = GaugeRing(self, size=size, color=color, bg=UI.CARD)
        self._ring.grid(row=0, column=0, pady=(14, 0))

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=1, column=0, pady=(4, 12))
        head.grid_columnconfigure(0, weight=1)

        icon_label = ctk.CTkLabel(head, text=icon, font=("Segoe UI", 18))
        icon_label.grid(row=0, column=0)

        title_label = ctk.CTkLabel(
            head, text=title.upper(), font=("Segoe UI", 11, "bold"),
            text_color=UI.TEXT_DIM)
        title_label.grid(row=1, column=0)

    def update_value(self, percent: float, value_text: str = "", sub_text: str = ""):
        self._ring.set_value(percent, value_text, sub_text)


class GlassCard(ctk.CTkFrame):
    """Base glassmorphism card with subtle top highlight edge."""

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=UI.CARD, corner_radius=14,
                         border_width=1, border_color=UI.BORDER, **kwargs)


class ChatBubble(ctk.CTkFrame):
    """Side-aligned chat bubble with gradient avatar + timestamp."""

    def __init__(self, master, message: str, is_user: bool = False,
                 timestamp: str = "", **kwargs):
        accent = UI.ACCENT2 if is_user else UI.ACCENT3
        fg = UI.USER_BUBBLE if is_user else UI.STEVE_BUBBLE
        super().__init__(master, fg_color=fg, corner_radius=14,
                         border_width=1, border_color=accent, **kwargs)

        self.grid_columnconfigure(0, weight=1)

        av_col = 1 if is_user else 0
        msg_col = 2 if is_user else 1

        avatar = Avatar(
            self, size=34, label="U" if is_user else "S",
            colors=(UI.ACCENT2, UI.ACCENT1) if is_user else (UI.ACCENT3, UI.ACCENT1),
            bg=fg)
        avatar.grid(row=0, column=av_col, rowspan=2,
                    padx=(10, 6) if is_user else (10, 4), pady=8)

        msg_label = ctk.CTkLabel(
            self, text=message, font=("Segoe UI", 12),
            text_color=UI.TEXT, anchor="e" if is_user else "w",
            justify="right" if is_user else "left", wraplength=430)
        msg_label.grid(row=0, column=msg_col,
                       padx=(0, 12) if is_user else (0, 10),
                       pady=(9, 2), sticky="e" if is_user else "w")

        if not timestamp:
            timestamp = datetime.now().strftime("%H:%M")
        ts_label = ctk.CTkLabel(
            self, text=timestamp, font=("Segoe UI", 8),
            text_color=UI.TEXT_MUTED)
        ts_label.grid(row=1, column=msg_col,
                      padx=(0, 12) if is_user else (0, 10),
                      pady=(0, 6), sticky="e")


class WeatherCard(GlassCard):
    """Weather information card."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight=1)

        self._icon_label = ctk.CTkLabel(self, text="🌤️", font=("Segoe UI", 38))
        self._icon_label.grid(row=0, column=0, pady=(16, 0))

        self._temp_label = ctk.CTkLabel(
            self, text="--°C", font=("Segoe UI", 28, "bold"), text_color=UI.TEXT)
        self._temp_label.grid(row=1, column=0)

        self._desc_label = ctk.CTkLabel(
            self, text="Weather unavailable", font=("Segoe UI", 11),
            text_color=UI.TEXT_DIM)
        self._desc_label.grid(row=2, column=0, pady=(2, 16))

    def update_weather(self, temp: str, description: str, icon: str = "🌤️"):
        self._icon_label.configure(text=icon)
        self._temp_label.configure(text=temp)
        self._desc_label.configure(text=description)


class CalendarWidget(GlassCard):
    """Live date + clock card."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight=1)

        self._date_label = ctk.CTkLabel(
            self, text=datetime.now().strftime("%A, %B %d"), font=("Segoe UI", 14, "bold"),
            text_color=UI.TEXT)
        self._date_label.grid(row=0, column=0, pady=(14, 2))

        self._time_label = ctk.CTkLabel(
            self, text=datetime.now().strftime("%I:%M:%S"), font=("Segoe UI", 30, "bold"),
            text_color=UI.ACCENT1)
        self._time_label.grid(row=1, column=0)

        self._ampm_label = ctk.CTkLabel(
            self, text=datetime.now().strftime("%p"), font=("Segoe UI", 11, "bold"),
            text_color=UI.TEXT_DIM)
        self._ampm_label.grid(row=2, column=0, pady=(0, 14))

        self._update_time()

    def _update_time(self):
        now = datetime.now()
        self._time_label.configure(text=now.strftime("%I:%M:%S"))
        self._ampm_label.configure(text=now.strftime("%p"))
        self.after(1000, self._update_time)


# ─── Main Application ────────────────────────────────────────────────────────

class SteveApp(ctk.CTk):
    """Main Steve AI Assistant GUI Application (Modern 3D)."""

    def __init__(self):
        super().__init__()

        # Window configuration
        self.title(f"Steve AI Assistant v{settings.get('app_version', '1.0.0')}")
        width = settings.get("window_width", 1200)
        height = settings.get("window_height", 800)
        self.geometry(f"{width}x{height}")
        self.minsize(1000, 640)

        # Center window
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - width) // 2
        y = (screen_h - height) // 2
        self.geometry(f"+{x}+{y}")

        ctk.set_appearance_mode("dark")
        self.configure(fg_color=UI.BG)

        # State
        self._listening = False
        self._listening_thread: Optional[threading.Thread] = None
        self._message_queue = queue.Queue()
        self._status_callbacks: List[Callable] = []
        self._metrics_update_id = None
        self._settings_status_label: Optional[ctk.CTkLabel] = None
        self._settings_row = 0

        # Build UI
        self._build_ui()

        # Start message processing
        self._process_message_queue()

        # Start system metrics updates
        self._update_system_metrics()

        logger.info("Steve GUI initialized")

    # ─── UI Construction ─────────────────────────────────────────────────

    def _build_ui(self):
        """Build the complete user interface."""
        self.grid_columnconfigure(0, weight=0)   # Sidebar
        self.grid_columnconfigure(1, weight=1)   # Main content
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main_content()

    def _build_sidebar(self):
        """Build the modern sidebar navigation with active indicators."""
        sidebar = ctk.CTkFrame(self, fg_color=UI.SIDEBAR, width=220, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nswe")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)

        # Logo area: mini orb + title
        logo_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        logo_frame.grid(row=0, column=0, pady=(22, 8))
        logo_frame.grid_columnconfigure(0, weight=1)

        self._logo_orb = HoloOrb(logo_frame, size=56, bg=UI.SIDEBAR)
        self._logo_orb.grid(row=0, column=0)

        logo_label = ctk.CTkLabel(logo_frame, text="STEVE",
                                  font=("Segoe UI", 22, "bold"),
                                  text_color=UI.ACCENT1)
        logo_label.grid(row=1, column=0, pady=(4, 0))
        subtitle = ctk.CTkLabel(logo_frame, text="AI ASSISTANT",
                                font=("Segoe UI", 9), text_color=UI.TEXT_DIM)
        subtitle.grid(row=2, column=0)

        # Separator
        sep = ctk.CTkFrame(sidebar, height=1, fg_color=UI.BORDER)
        sep.grid(row=1, column=0, sticky="ew", padx=16, pady=6)

        # Navigation
        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._nav_indicators: Dict[str, ctk.CTkFrame] = {}
        nav_items = [
            ("chat", "💬", "Chat", 2),
            ("monitor", "📊", "System", 3),
            ("productivity", "📝", "Productivity", 4),
            ("settings", "⚙️", "Settings", 5),
        ]

        for nav_id, icon, label, row in nav_items:
            item = ctk.CTkFrame(sidebar, fg_color="transparent")
            item.grid(row=row, column=0, sticky="ew", padx=8, pady=2)
            item.grid_columnconfigure(1, weight=1)

            indicator = ctk.CTkFrame(item, width=3, height=22,
                                     fg_color="transparent", corner_radius=2)
            indicator.grid(row=0, column=0, sticky="ns", padx=(0, 6))

            btn = ctk.CTkButton(
                item, text=f"  {icon}  {label}", font=("Segoe UI", 12),
                fg_color="transparent", hover_color=UI.CARD_HOVER,
                text_color=UI.TEXT_DIM, anchor="w", height=38,
                corner_radius=10,
                command=lambda n=nav_id: self._switch_view(n),
            )
            btn.grid(row=0, column=1, sticky="ew")

            self._nav_buttons[nav_id] = btn
            self._nav_indicators[nav_id] = indicator

        # Spacer
        spacer = ctk.CTkFrame(sidebar, fg_color="transparent")
        spacer.grid(row=6, column=0, sticky="ns")
        sidebar.grid_rowconfigure(6, weight=1)

        # Status pill
        status_pill = ctk.CTkFrame(sidebar, fg_color=UI.CARD, corner_radius=20,
                                   border_width=1, border_color=UI.BORDER_LIGHT)
        status_pill.grid(row=7, column=0, sticky="ew", padx=16, pady=10)
        status_pill.grid_columnconfigure(1, weight=1)

        self._status_dot = ctk.CTkLabel(status_pill, text="●",
                                        font=("Segoe UI", 11),
                                        text_color=UI.SUCCESS)
        self._status_dot.grid(row=0, column=0, padx=(12, 6), pady=7)

        self._status_text = ctk.CTkLabel(status_pill, text="Ready",
                                         font=("Segoe UI", 10),
                                         text_color=UI.TEXT_DIM)
        self._status_text.grid(row=0, column=1, sticky="w")

        # Version
        version_label = ctk.CTkLabel(
            sidebar, text=f"v{settings.get('app_version', '1.0.0')}",
            font=("Segoe UI", 8), text_color=UI.TEXT_MUTED)
        version_label.grid(row=8, column=0, pady=(0, 10))

    def _build_main_content(self):
        """Build the main content area with a particle background."""
        self._main_container = ctk.CTkFrame(self, fg_color=UI.BG, corner_radius=0)
        self._main_container.grid(row=0, column=1, sticky="nswe")
        self._main_container.grid_columnconfigure(0, weight=1)
        self._main_container.grid_rowconfigure(0, weight=1)

        # Ambient particle background (3D depth)
        self._bg = ParticleCanvas(self._main_container, density=30, bg=UI.BG)
        self._bg.grid(row=0, column=0, sticky="nswe")

        # Create all views (transparent so particles show through)
        self._views = {}
        self._build_chat_view()
        self._build_monitor_view()
        self._build_productivity_view()
        self._build_settings_view()

        # Show default view
        self._switch_view("chat")

    def _build_chat_view(self):
        """Build the chat interface with header + orb + live clock."""
        view = ctk.CTkFrame(self._main_container, fg_color="transparent")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(1, weight=1)

        # ─── Header ───────────────────────────────────────────────────
        header = ctk.CTkFrame(view, fg_color=UI.HEADER, corner_radius=0, height=96)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(2, weight=1)

        # 3D orb
        self._orb = HoloOrb(header, size=92, bg=UI.HEADER)
        self._orb.grid(row=0, column=0, rowspan=2, padx=(26, 10), pady=4)

        # Title block
        title_block = ctk.CTkFrame(header, fg_color="transparent")
        title_block.grid(row=0, column=1, rowspan=2, sticky="w")
        title_block.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(title_block, text="STEVE AI",
                                   font=("Segoe UI", 20, "bold"),
                                   text_color=UI.TEXT)
        title_label.grid(row=0, column=0, sticky="w")

        sub_label = ctk.CTkLabel(
            title_block,
            text="Voice assistant · Automation · Intelligence",
            font=("Segoe UI", 10), text_color=UI.TEXT_MUTED)
        sub_label.grid(row=1, column=0, sticky="w")

        # Clock
        clock_block = ctk.CTkFrame(header, fg_color="transparent")
        clock_block.grid(row=0, column=3, rowspan=2, sticky="e", padx=(0, 20))

        self._clock_label = ctk.CTkLabel(clock_block, text="",
                                         font=("Segoe UI", 30, "bold"),
                                         text_color=UI.TEXT)
        self._clock_label.grid(row=0, column=0)

        self._date_label = ctk.CTkLabel(clock_block, text="",
                                        font=("Segoe UI", 10),
                                        text_color=UI.TEXT_DIM)
        self._date_label.grid(row=1, column=0)

        # Status pill (top-right of header)
        self._status_pill = ctk.CTkFrame(header, fg_color=UI.CARD, corner_radius=16,
                                         border_width=1, border_color=UI.BORDER_LIGHT)
        self._status_pill.grid(row=0, column=4, rowspan=2, sticky="e", padx=(10, 18))
        self._status_pill.grid_columnconfigure(1, weight=1)
        self._pill_dot = ctk.CTkLabel(self._status_pill, text="●",
                                      font=("Segoe UI", 10), text_color=UI.SUCCESS)
        self._pill_dot.grid(row=0, column=0, padx=(10, 5), pady=7)
        self._pill_text = ctk.CTkLabel(self._status_pill, text="ONLINE",
                                       font=("Segoe UI", 10, "bold"),
                                       text_color=UI.TEXT_DIM)
        self._pill_text.grid(row=0, column=1, padx=(0, 10))

        self._update_clock()

        # ─── Chat area ───────────────────────────────────────────────
        chat_container = ctk.CTkFrame(view, fg_color="transparent")
        chat_container.grid(row=1, column=0, sticky="nswe", padx=0, pady=0)
        chat_container.grid_columnconfigure(0, weight=1)
        chat_container.grid_rowconfigure(0, weight=1)

        self._chat_canvas = ctk.CTkCanvas(chat_container, bg=UI.BG,
                                          highlightthickness=0)
        self._chat_scrollbar = ctk.CTkScrollbar(chat_container,
                                                command=self._chat_canvas.yview)
        self._chat_canvas.configure(yscrollcommand=self._chat_scrollbar.set)

        self._chat_scrollbar.grid(row=0, column=1, sticky="ns")
        self._chat_canvas.grid(row=0, column=0, sticky="nswe")

        self._chat_frame = ctk.CTkFrame(self._chat_canvas, fg_color=UI.BG)
        self._chat_window = self._chat_canvas.create_window(
            (0, 0), window=self._chat_frame, anchor="nw", width=0)

        self._chat_frame.bind("<Configure>", self._on_chat_configure)
        self._chat_canvas.bind("<Configure>", self._on_canvas_configure)

        # ─── Input area ──────────────────────────────────────────────
        input_frame = ctk.CTkFrame(view, fg_color=UI.HEADER, corner_radius=0, height=80)
        input_frame.grid(row=2, column=0, sticky="ew")
        input_frame.grid_columnconfigure(0, weight=1)
        input_frame.grid_propagate(False)

        self._input_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Type a message or say 'Hey Steve'...",
            font=("Segoe UI", 12),
            fg_color=UI.INPUT, border_color=UI.BORDER_LIGHT,
            text_color=UI.TEXT, height=40, corner_radius=10,
        )
        self._input_entry.grid(row=0, column=0, padx=(20, 6), pady=20, sticky="ew")
        self._input_entry.bind("<Return>", lambda e: self._send_text())

        self._voice_btn = ctk.CTkButton(
            input_frame, text="🎤", width=40, height=40, font=("Segoe UI", 16),
            fg_color=UI.CARD, hover_color=UI.ACCENT3, corner_radius=10,
            command=self._toggle_listening,
        )
        self._voice_btn.grid(row=0, column=1, padx=(0, 6), pady=20)

        send_btn = ctk.CTkButton(
            input_frame, text="➤", width=40, height=40, font=("Segoe UI", 15),
            fg_color=UI.ACCENT1, hover_color=UI.ACCENT3, corner_radius=10,
            text_color="#04121a", command=self._send_text,
        )
        send_btn.grid(row=0, column=2, padx=(0, 20), pady=20)

        # Welcome message
        self._add_chat_message(
            "Hello! I'm Steve, your AI assistant.\n"
            "I can help you with system monitoring, desktop automation, "
            "productivity, and answering your questions.\n\n"
            "Try saying \"Hey Steve\" or type a command below!",
            is_user=False)

        self._views["chat"] = view

    def _build_monitor_view(self):
        """Build the system monitor view with 3D gauge cards."""
        view = ctk.CTkFrame(self._main_container, fg_color="transparent")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(0, weight=0)
        view.grid_rowconfigure(1, weight=2)
        view.grid_rowconfigure(2, weight=1)
        view.grid_rowconfigure(3, weight=1)

        # Title with accent underline
        title_frame = ctk.CTkFrame(view, fg_color="transparent")
        title_frame.grid(row=0, column=0, padx=24, pady=(18, 4), sticky="w")
        title_frame.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(title_frame, text="SYSTEM MONITOR",
                                   font=("Segoe UI", 24, "bold"),
                                   text_color=UI.TEXT)
        title_label.grid(row=0, column=0, sticky="w")

        accent_bar = ctk.CTkFrame(title_frame, height=3, width=120,
                                  fg_color=UI.ACCENT1, corner_radius=2)
        accent_bar.grid(row=1, column=0, sticky="w", pady=(4, 0))

        # Top row — CPU / RAM / Disk gauge cards
        top_frame = ctk.CTkFrame(view, fg_color="transparent")
        top_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=6)
        for i in range(3):
            top_frame.grid_columnconfigure(i, weight=1)

        self._cpu_card = GaugeCard(top_frame, "CPU", "🖥️", UI.ACCENT1)
        self._cpu_card.grid(row=0, column=0, padx=5, sticky="nsew")

        self._ram_card = GaugeCard(top_frame, "RAM", "🧠", UI.ACCENT3)
        self._ram_card.grid(row=0, column=1, padx=5, sticky="nsew")

        self._disk_card = GaugeCard(top_frame, "Disk", "💾", UI.ACCENT2)
        self._disk_card.grid(row=0, column=2, padx=5, sticky="nsew")

        # Middle row — Weather + Calendar
        mid_frame = ctk.CTkFrame(view, fg_color="transparent")
        mid_frame.grid(row=2, column=0, sticky="nsew", padx=18, pady=6)
        for i in range(2):
            mid_frame.grid_columnconfigure(i, weight=1)

        self._weather_card = WeatherCard(mid_frame)
        self._weather_card.grid(row=0, column=0, padx=5, sticky="nsew")

        self._calendar_widget = CalendarWidget(mid_frame)
        self._calendar_widget.grid(row=0, column=1, padx=5, sticky="nsew")

        # Bottom row — Network / Battery / Uptime
        bottom_frame = ctk.CTkFrame(view, fg_color="transparent")
        bottom_frame.grid(row=3, column=0, sticky="nsew", padx=18, pady=6)
        for i in range(3):
            bottom_frame.grid_columnconfigure(i, weight=1)
        bottom_frame.grid_rowconfigure(0, weight=1)

        self._net_card = GaugeCard(bottom_frame, "Network", "🌐", UI.ACCENT4)
        self._net_card.grid(row=0, column=0, padx=5, sticky="nsew")

        self._battery_card = GaugeCard(bottom_frame, "Battery", "🔋", UI.ACCENT2)
        self._battery_card.grid(row=0, column=1, padx=5, sticky="nsew")

        self._uptime_card = GaugeCard(bottom_frame, "Uptime", "⏱️", UI.ACCENT3)
        self._uptime_card.grid(row=0, column=2, padx=5, sticky="nsew")

        self._views["monitor"] = view

    def _build_productivity_view(self):
        """Build the productivity view."""
        view = ctk.CTkFrame(self._main_container, fg_color="transparent")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(0, weight=0)
        view.grid_rowconfigure(1, weight=1)

        title_frame = ctk.CTkFrame(view, fg_color="transparent")
        title_frame.grid(row=0, column=0, padx=24, pady=(18, 4), sticky="w")

        title_label = ctk.CTkLabel(title_frame, text="PRODUCTIVITY",
                                   font=("Segoe UI", 24, "bold"),
                                   text_color=UI.TEXT)
        title_label.grid(row=0, column=0, sticky="w")

        accent_bar = ctk.CTkFrame(title_frame, height=3, width=120,
                                  fg_color=UI.ACCENT3, corner_radius=2)
        accent_bar.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self._prod_tabview = ctk.CTkTabview(
            view, fg_color=UI.GLASS,
            segmented_button_fg_color=UI.CARD,
            segmented_button_selected_color=UI.ACCENT1,
            segmented_button_unselected_color=UI.CARD,
            text_color=UI.TEXT, corner_radius=14,
            border_width=1, border_color=UI.BORDER,
        )
        self._prod_tabview.grid(row=1, column=0, sticky="nsew", padx=20, pady=10)

        # Notes tab
        notes_tab = self._prod_tabview.add("📝 Notes")
        notes_tab.grid_columnconfigure(0, weight=1)
        notes_tab.grid_rowconfigure(0, weight=1)

        self._notes_text = ctk.CTkTextbox(
            notes_tab, font=("Segoe UI", 12), fg_color=UI.INPUT,
            text_color=UI.TEXT, border_color=UI.BORDER_LIGHT, corner_radius=10)
        self._notes_text.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        btn_frame = ctk.CTkFrame(notes_tab, fg_color="transparent")
        btn_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        btn_frame.grid_columnconfigure(0, weight=1)
        btn_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(btn_frame, text="Save Note",
                      command=self._save_note_gui,
                      fg_color=UI.ACCENT1, hover_color=UI.ACCENT3,
                      text_color="#04121a", corner_radius=10
                      ).grid(row=0, column=0, padx=5, sticky="ew")
        ctk.CTkButton(btn_frame, text="Load Notes",
                      command=self._load_notes_gui,
                      fg_color=UI.CARD, hover_color=UI.CARD_HOVER,
                      text_color=UI.TEXT, corner_radius=10
                      ).grid(row=0, column=1, padx=5, sticky="ew")

        # Todos tab
        todos_tab = self._prod_tabview.add("✅ Todos")
        todos_tab.grid_columnconfigure(0, weight=1)
        todos_tab.grid_rowconfigure(1, weight=1)

        todo_input_frame = ctk.CTkFrame(todos_tab, fg_color="transparent")
        todo_input_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        todo_input_frame.grid_columnconfigure(0, weight=1)

        self._todo_entry = ctk.CTkEntry(
            todo_input_frame, placeholder_text="Add a new task...",
            fg_color=UI.INPUT, border_color=UI.BORDER_LIGHT, corner_radius=10)
        self._todo_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ctk.CTkButton(todo_input_frame, text="Add", width=70,
                      fg_color=UI.ACCENT1, hover_color=UI.ACCENT3,
                      text_color="#04121a", corner_radius=10,
                      command=self._add_todo_gui).grid(row=0, column=1)

        self._todos_frame = ctk.CTkScrollableFrame(
            todos_tab, fg_color=UI.INPUT, corner_radius=10)
        self._todos_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._todos_frame.grid_columnconfigure(0, weight=1)

        self._refresh_todos()

        # Reminders tab
        reminders_tab = self._prod_tabview.add("⏰ Reminders")
        reminders_tab.grid_columnconfigure(0, weight=1)
        reminders_tab.grid_rowconfigure(0, weight=1)

        self._reminders_label = ctk.CTkLabel(
            reminders_tab, text="Reminders will appear here",
            font=("Segoe UI", 12), text_color=UI.TEXT_MUTED)
        self._reminders_label.grid(row=0, column=0, padx=20, pady=20)

        self._views["productivity"] = view

    def _build_settings_view(self):
        """Build the settings view with sectioned glass cards (grid-based save)."""
        view = ctk.CTkFrame(self._main_container, fg_color="transparent")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(0, weight=0)
        view.grid_rowconfigure(1, weight=1)

        title_frame = ctk.CTkFrame(view, fg_color="transparent")
        title_frame.grid(row=0, column=0, padx=24, pady=(18, 4), sticky="w")

        title_label = ctk.CTkLabel(title_frame, text="SETTINGS",
                                   font=("Segoe UI", 24, "bold"),
                                   text_color=UI.TEXT)
        title_label.grid(row=0, column=0, sticky="w")

        accent_bar = ctk.CTkFrame(title_frame, height=3, width=120,
                                  fg_color=UI.ACCENT2, corner_radius=2)
        accent_bar.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self._settings_frame = ctk.CTkScrollableFrame(
            view, fg_color="transparent", corner_radius=0)
        self._settings_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=10)
        self._settings_frame.grid_columnconfigure(1, weight=1)

        row = 0

        # ── Voice Settings card ──────────────────────────────────────
        voice_card = ctk.CTkFrame(self._settings_frame, fg_color=UI.GLASS,
                                  corner_radius=12, border_width=1,
                                  border_color=UI.BORDER)
        voice_card.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        voice_card.grid_columnconfigure(1, weight=1)
        row += 1

        sec = ctk.CTkLabel(voice_card, text="🎙 Voice Settings",
                           font=("Segoe UI", 15, "bold"), text_color=UI.ACCENT1)
        sec.grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 6), sticky="w")

        ctk.CTkLabel(voice_card, text="Wake Word:",
                     text_color=UI.TEXT_DIM).grid(
            row=1, column=0, padx=16, pady=5, sticky="w")
        wake_entry = ctk.CTkEntry(voice_card, fg_color=UI.INPUT,
                                  border_color=UI.BORDER_LIGHT, corner_radius=8)
        wake_entry.insert(0, settings.get("wake_word", "hey steve"))
        wake_entry.grid(row=1, column=1, padx=16, pady=5, sticky="ew")

        ctk.CTkLabel(voice_card, text="Speech-to-Text:",
                     text_color=UI.TEXT_DIM).grid(
            row=2, column=0, padx=16, pady=5, sticky="w")
        stt_combo = ctk.CTkComboBox(voice_card,
                                    values=["whisper", "google", "sphinx"],
                                    fg_color=UI.INPUT, border_color=UI.BORDER_LIGHT)
        stt_combo.set(settings.get("stt_engine", "whisper"))
        stt_combo.grid(row=2, column=1, padx=16, pady=5, sticky="ew")

        ctk.CTkLabel(voice_card, text="Speech Rate:",
                     text_color=UI.TEXT_DIM).grid(
            row=3, column=0, padx=16, pady=5, sticky="w")
        rate_slider = ctk.CTkSlider(voice_card, from_=100, to=300,
                                    number_of_steps=40, progress_color=UI.ACCENT1)
        rate_slider.set(settings.get("tts_rate", 180))
        rate_slider.grid(row=3, column=1, padx=16, pady=8, sticky="ew")

        # ── AI Settings card ─────────────────────────────────────────
        ai_card = ctk.CTkFrame(self._settings_frame, fg_color=UI.GLASS,
                               corner_radius=12, border_width=1,
                               border_color=UI.BORDER)
        ai_card.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ai_card.grid_columnconfigure(1, weight=1)
        row += 1

        sec = ctk.CTkLabel(ai_card, text="🤖 AI Settings",
                           font=("Segoe UI", 15, "bold"), text_color=UI.ACCENT3)
        sec.grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 6), sticky="w")

        ctk.CTkLabel(ai_card, text="AI Provider:",
                     text_color=UI.TEXT_DIM).grid(
            row=1, column=0, padx=16, pady=5, sticky="w")
        provider_combo = ctk.CTkComboBox(ai_card,
                                         values=["ollama", "openai", "anthropic"],
                                         fg_color=UI.INPUT, border_color=UI.BORDER_LIGHT)
        provider_combo.set(settings.get("llm_provider", "ollama"))
        provider_combo.grid(row=1, column=1, padx=16, pady=5, sticky="ew")

        ctk.CTkLabel(ai_card, text="Model:",
                     text_color=UI.TEXT_DIM).grid(
            row=2, column=0, padx=16, pady=5, sticky="w")
        model_entry = ctk.CTkEntry(ai_card, fg_color=UI.INPUT,
                                   border_color=UI.BORDER_LIGHT, corner_radius=8)
        model_entry.insert(0, settings.get("ollama_model", "llama3.2"))
        model_entry.grid(row=2, column=1, padx=16, pady=5, sticky="ew")

        ctk.CTkLabel(ai_card, text="Temperature:",
                     text_color=UI.TEXT_DIM).grid(
            row=3, column=0, padx=16, pady=5, sticky="w")
        temp_slider = ctk.CTkSlider(ai_card, from_=0.0, to=2.0,
                                    number_of_steps=20, progress_color=UI.ACCENT3)
        temp_slider.set(settings.get("temperature", 0.7))
        temp_slider.grid(row=3, column=1, padx=16, pady=8, sticky="ew")

        # ── API Keys card ────────────────────────────────────────────
        api_card = ctk.CTkFrame(self._settings_frame, fg_color=UI.GLASS,
                                corner_radius=12, border_width=1,
                                border_color=UI.BORDER)
        api_card.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        api_card.grid_columnconfigure(1, weight=1)
        row += 1

        sec = ctk.CTkLabel(api_card, text="🔑 API Keys",
                           font=("Segoe UI", 15, "bold"), text_color=UI.ACCENT2)
        sec.grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 6), sticky="w")

        ctk.CTkLabel(api_card, text="OpenAI API Key:",
                     text_color=UI.TEXT_DIM).grid(
            row=1, column=0, padx=16, pady=5, sticky="w")
        openai_entry = ctk.CTkEntry(api_card, fg_color=UI.INPUT,
                                    border_color=UI.BORDER_LIGHT, show="*", corner_radius=8)
        openai_entry.insert(0, settings.get("openai_api_key", ""))
        openai_entry.grid(row=1, column=1, padx=16, pady=5, sticky="ew")

        ctk.CTkLabel(api_card, text="Weather API Key:",
                     text_color=UI.TEXT_DIM).grid(
            row=2, column=0, padx=16, pady=5, sticky="w")
        weather_entry = ctk.CTkEntry(api_card, fg_color=UI.INPUT,
                                     border_color=UI.BORDER_LIGHT, corner_radius=8)
        weather_entry.insert(0, settings.get("weather_api_key", ""))
        weather_entry.grid(row=2, column=1, padx=16, pady=5, sticky="ew")

        # Save button + status (grid-managed, fixes old pack/grid conflict)
        self._settings_row = row
        save_btn = ctk.CTkButton(
            self._settings_frame, text="💾 Save Settings",
            fg_color=UI.ACCENT1, hover_color=UI.ACCENT3,
            text_color="#04121a", height=40, corner_radius=10,
            command=lambda: self._save_settings(
                wake_entry.get(), stt_combo.get(), rate_slider.get(),
                provider_combo.get(), model_entry.get(), temp_slider.get(),
                openai_entry.get(), weather_entry.get()
            )
        )
        save_btn.grid(row=row, column=0, columnspan=2, padx=16, pady=(4, 12), sticky="ew")

        self._views["settings"] = view

    # ─── View Switching ──────────────────────────────────────────────────

    def _switch_view(self, view_name: str):
        """Switch between different views and update nav indicators."""
        for name, view in self._views.items():
            view.grid_remove()
        if view_name in self._views:
            self._views[view_name].grid(row=0, column=0, sticky="nswe")

        for name, btn in self._nav_buttons.items():
            indicator = self._nav_indicators.get(name)
            if name == view_name:
                btn.configure(fg_color=UI.CARD, text_color=UI.TEXT)
                if indicator:
                    indicator.configure(fg_color=UI.ACCENT1)
            else:
                btn.configure(fg_color="transparent", text_color=UI.TEXT_DIM)
                if indicator:
                    indicator.configure(fg_color="transparent")

    # ─── Clock / Status ──────────────────────────────────────────────────

    def _update_clock(self):
        """Update the live header clock every second."""
        now = datetime.now()
        self._clock_label.configure(text=now.strftime("%I:%M"))
        self._date_label.configure(text=now.strftime("%A, %b %d"))
        self.after(1000, self._update_clock)

    def _set_status(self, text: str, online: bool = True):
        """Update the status pill and sidebar status."""
        self._status_text.configure(text=text)
        self._pill_text.configure(text=text.upper())
        color = UI.SUCCESS if online else UI.WARNING
        self._status_dot.configure(text_color=color)
        self._pill_dot.configure(text_color=color)

    # ─── Chat Methods ────────────────────────────────────────────────────

    def _add_chat_message(self, message: str, is_user: bool = False):
        """Add a message bubble to the chat."""
        bubble = ChatBubble(self._chat_frame, message, is_user=is_user)
        bubble.grid(row=len(self._chat_frame.winfo_children()), column=0,
                    sticky="ew", pady=(3, 3), padx=10)
        self._chat_frame.grid_columnconfigure(0, weight=1)
        self._chat_canvas.yview_moveto(1.0)

    def _on_chat_configure(self, event):
        self._chat_canvas.configure(scrollregion=self._chat_canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self._chat_canvas.itemconfig(self._chat_window, width=event.width)

    def _send_text(self):
        """Send text from the input field."""
        text = self._input_entry.get().strip()
        if not text:
            return
        self._input_entry.delete(0, "end")
        self._add_chat_message(text, is_user=True)
        self._process_input(text)

    def _process_input(self, text: str):
        """Process user input and generate a response."""
        self._orb.set_state("thinking")
        self._set_status("Processing")

        def process():
            try:
                response = command_processor.execute(text)
                self.after(0, lambda: self._add_chat_message(response, is_user=False))
                self.after(0, lambda: speech_engine.speak(response))
            except Exception as e:
                logger.error(f"Process error: {e}")
                self.after(0, lambda: self._add_chat_message(
                    f"Sorry, I encountered an error: {str(e)}", is_user=False))
            finally:
                self.after(0, lambda: self._orb.set_state("idle"))
                self.after(0, lambda: self._set_status("Ready"))

        threading.Thread(target=process, daemon=True).start()

    # ─── Voice / Listening ───────────────────────────────────────────────

    def _toggle_listening(self):
        if self._listening:
            self._stop_listening()
        else:
            self._start_listening()

    def _start_listening(self):
        if self._listening:
            return
        self._listening = True
        self._voice_btn.configure(fg_color=UI.ERROR)
        self._orb.set_state("listening")
        self._set_status("Listening")

        self._listening_thread = threading.Thread(
            target=self._listen_loop, daemon=True)
        self._listening_thread.start()
        logger.info("Voice listening started")

    def _stop_listening(self):
        self._listening = False
        self._voice_btn.configure(fg_color=UI.CARD)
        self._orb.set_state("idle")
        self._set_status("Ready")
        listener.stop_listening()
        logger.info("Voice listening stopped")

    def _listen_loop(self):
        listener.start_listening()
        while self._listening:
            try:
                text = listener.listen_once(timeout=1.0)
                if text:
                    self.after(0, lambda t=text: self._on_voice_input(t))
            except Exception as e:
                logger.error(f"Listen loop error: {e}")
            time.sleep(0.1)

    def _on_voice_input(self, text: str):
        """Handle voice input from the listener."""
        if wakeword_detector.process_audio_text(text):
            self._add_chat_message(text, is_user=True)
            command = text.lower().replace(
                settings.get("wake_word", "hey steve"), "").strip()
            if command:
                self._process_input(command)
            else:
                self._add_chat_message("I'm listening. How can I help you?",
                                      is_user=False)
        else:
            if settings.get("continuous_listening", False):
                self._add_chat_message(text, is_user=True)
                self._process_input(text)

    # ─── System Metrics Updates ──────────────────────────────────────────

    def _update_system_metrics(self):
        """Periodically update the 3D gauge cards."""
        try:
            metrics = system_monitor.get_all_metrics()

            cpu = metrics.get("cpu", {})
            cpu_percent = cpu.get("usage_percent", 0)
            cpu_freq = cpu.get("frequency", {})
            freq_text = f"{cpu_freq.get('current', 0):.0f}MHz" if cpu_freq else ""
            self._cpu_card.update_value(
                cpu_percent / 100, f"{cpu_percent:.0f}%",
                f"{cpu.get('count', 0)} cores • {freq_text}")

            ram = metrics.get("ram", {})
            ram_percent = ram.get("percent", 0)
            used_gb = ram.get("used", 0) / (1024**3)
            total_gb = ram.get("total", 0) / (1024**3)
            self._ram_card.update_value(
                ram_percent / 100, f"{ram_percent:.0f}%",
                f"{used_gb:.1f} / {total_gb:.1f} GB")

            disk = metrics.get("disk", {})
            disks = disk.get("disks", [])
            if disks:
                d = disks[0]
                self._disk_card.update_value(
                    d['percent'] / 100, f"{d['percent']:.0f}%",
                    f"{d['used'] / (1024**3):.1f} / {d['total'] / (1024**3):.1f} GB")

            net = metrics.get("network", {})
            sent_mb = net.get("bytes_sent", 0) / (1024**2)
            recv_mb = net.get("bytes_recv", 0) / (1024**2)
            wifi = metrics.get("wifi", {})
            if wifi.get("connected"):
                ssid = wifi.get("ssid", "WiFi")
                self._net_card.update_value(
                    0.7, ssid[:14], f"↓{recv_mb:.0f}MB ↑{sent_mb:.0f}MB")
            else:
                self._net_card.update_value(
                    0.2, "Offline", f"↓{recv_mb:.0f}MB ↑{sent_mb:.0f}MB")

            battery = metrics.get("battery", {})
            if battery.get("percent") is not None:
                bat_percent = battery["percent"]
                status = "⚡ Charging" if battery.get("charging") else "🔋 Discharging"
                self._battery_card.update_value(
                    bat_percent / 100, f"{bat_percent:.0f}%", status)
            else:
                self._battery_card.update_value(0, "N/A", "No battery")

            uptime = metrics.get("uptime", {})
            boot = uptime.get("boot_time", "")[:10]
            self._uptime_card.update_value(
                0.5, uptime.get("uptime_string", "N/A"),
                f"Since {boot}" if boot else "")

        except Exception as e:
            logger.error(f"Metrics update error: {e}")

        self._metrics_update_id = self.after(2000, self._update_system_metrics)

    # ─── Productivity ────────────────────────────────────────────────────

    def _save_note_gui(self):
        """Save the current note text."""
        content = self._notes_text.get("1.0", "end").strip()
        if content:
            db.add_note(content[:50], content)
            self._set_status("Note saved")
            logger.info("Note saved from GUI")

    def _load_notes_gui(self):
        """Load existing notes into the text area."""
        notes = db.get_notes()
        if notes:
            text = "\n\n".join(f"• {n['title']}" for n in notes)
            self._notes_text.delete("1.0", "end")
            self._notes_text.insert("1.0", text)
            self._set_status("Notes loaded")

    def _add_todo_gui(self):
        text = self._todo_entry.get().strip()
        if text:
            db.add_todo(text)
            self._todo_entry.delete(0, "end")
            self._refresh_todos()

    def _refresh_todos(self):
        for widget in self._todos_frame.winfo_children():
            widget.destroy()

        todos = db.get_todos()
        if not todos:
            label = ctk.CTkLabel(self._todos_frame, text="No tasks yet. Add one above!",
                                 text_color=UI.TEXT_MUTED, font=("Segoe UI", 11))
            label.pack(pady=20)
            return

        for todo in todos:
            frame = ctk.CTkFrame(self._todos_frame, fg_color="transparent")
            frame.pack(fill="x", padx=5, pady=2)
            frame.grid_columnconfigure(0, weight=1)

            title = todo["title"]
            title = f"✅ {title}" if todo["completed"] else f"⬜ {title}"

            label = ctk.CTkLabel(frame, text=title, font=("Segoe UI", 12),
                                 text_color=UI.TEXT, anchor="w")
            label.grid(row=0, column=0, sticky="w")

            toggle_btn = ctk.CTkButton(
                frame, text="✓", width=30, height=24,
                fg_color=UI.CARD, hover_color=UI.ACCENT1, corner_radius=6,
                command=lambda tid=todo["id"]: self._toggle_todo_gui(tid))
            toggle_btn.grid(row=0, column=1, padx=(5, 0))

    def _toggle_todo_gui(self, todo_id: int):
        db.toggle_todo(todo_id)
        self._refresh_todos()

    # ─── Settings ────────────────────────────────────────────────────────

    def _save_settings(self, wake_word, stt_engine, tts_rate,
                       llm_provider, model, temperature,
                       openai_key, weather_key):
        """Save settings (grid-managed status label — fixes old pack conflict)."""
        try:
            settings.set("wake_word", wake_word)
            settings.set("stt_engine", stt_engine)
            settings.set("tts_rate", int(tts_rate))
            settings.set("llm_provider", llm_provider)
            settings.set("ollama_model", model)
            settings.set("temperature", float(temperature))
            settings.set("openai_api_key", openai_key)
            settings.set("weather_api_key", weather_key)
            settings.save()

            wakeword_detector.wake_word = wake_word
            speech_engine.set_rate(int(tts_rate))
            ai_engine.set_provider(llm_provider)
            ai_engine.model = model

            # Remove any previous status label, then place via grid (no pack/grid mix)
            if self._settings_status_label is not None:
                try:
                    self._settings_status_label.destroy()
                except Exception:
                    pass

            self._settings_status_label = ctk.CTkLabel(
                self._settings_frame, text="✓ Settings saved successfully!",
                text_color=UI.SUCCESS, font=("Segoe UI", 12, "bold"))
            self._settings_status_label.grid(
                row=self._settings_row + 1, column=0, columnspan=2, pady=(0, 10))

            def _clear():
                if self._settings_status_label is not None:
                    try:
                        self._settings_status_label.destroy()
                    except Exception:
                        pass
                    self._settings_status_label = None

            self.after(3000, _clear)
            self._set_status("Settings saved")
            logger.info("Settings saved from GUI")
        except Exception as e:
            logger.error(f"Settings save error: {e}")
            self._set_status("Settings error", online=False)

    # ─── Utility ─────────────────────────────────────────────────────────

    def _process_message_queue(self):
        """Process queued messages in the UI thread."""
        try:
            while not self._message_queue.empty():
                msg_type, data = self._message_queue.get_nowait()
                if msg_type == "chat":
                    self._add_chat_message(data["text"], data.get("is_user", False))
                elif msg_type == "status":
                    self._set_status(data)
                elif msg_type == "mic":
                    if data == "listening":
                        self._orb.set_state("listening")
                    elif data == "speaking":
                        self._orb.set_state("speaking")
                    elif data == "thinking":
                        self._orb.set_state("thinking")
                    else:
                        self._orb.set_state("idle")
        except queue.Empty:
            pass
        self.after(100, self._process_message_queue)

    def on_closing(self):
        """Clean shutdown of the application."""
        logger.info("Shutting down Steve...")
        self._stop_listening()
        speech_engine.shutdown()
        listener.shutdown()
        plugin_manager.shutdown_all()
        self.quit()
        self.destroy()

    def run(self):
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.mainloop()


# ─── Application Entry Point ─────────────────────────────────────────────────
def run_gui():
    """Launch the Steve GUI application."""
    app = SteveApp()
    app.run()


if __name__ == "__main__":
    run_gui()

