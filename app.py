import json
import os
import sys
import subprocess
import threading
import time
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser
import customtkinter as ctk
from PIL import Image



import core_engine

# ---------------------------------------------------------------------------
# PyInstaller compatibility: resolve asset paths whether running as a script
# or as a frozen .exe (sys._MEIPASS points to the temp extraction folder).
# ---------------------------------------------------------------------------
def _get_base_dir():
    """Return the directory that contains bundled assets at runtime."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        # Running inside a PyInstaller bundle
        return sys._MEIPASS
    # Running as a plain Python script
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = _get_base_dir()

# Writable directory for runtime outputs (next to the .exe or script)
if getattr(sys, "frozen", False):
    OUTPUT_DIR = os.path.dirname(sys.executable)
else:
    OUTPUT_DIR = BASE_DIR

# Load .env from base dir so the bundled .env is found when frozen
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(_env_path):
        load_dotenv(_env_path)
    else:
        load_dotenv()
except ImportError:
    pass

# Configuration paths
JSON_OUTPUT_PATH        = os.path.join(OUTPUT_DIR, "output.json")
TEXTURE_CONFIG_PATH     = os.path.join(OUTPUT_DIR, "texture_config.json")
RHINO_SCRIPT_PATH       = os.path.join(BASE_DIR,   "rhino_generator.py")
APPLY_TEXTURE_SCRIPT_PATH = os.path.join(BASE_DIR, "apply_texture.py")
TEXTURES_DIR            = os.path.join(BASE_DIR,   "textures")
PBR_MAPS_DIR            = os.path.join(OUTPUT_DIR, "pbr_maps")
PREVIEW_3D_PATH         = os.path.join(OUTPUT_DIR, "preview_3d.png")
ROBOFLOW_API_KEY        = os.getenv("ROBOFLOW_API_KEY", "")

# Detect Rhino executable path
RHINO_EXE_PATH = r"C:\Program Files\Rhino 8\System\Rhino.exe"
if not os.path.exists(RHINO_EXE_PATH):
    alt_path = r"C:\Program Files\Rhino 7\System\Rhino.exe"
    if os.path.exists(alt_path):
        RHINO_EXE_PATH = alt_path

# Premium Architectural CAD Design Tokens (Dark Graphite Aesthetic)
COLOR_BG = "#0D0E11"           # Deep Charcoal Base
COLOR_PANEL = "#13151A"        # Panel Surface
COLOR_CARD = "#191C23"         # Card / Section Surface
COLOR_CARD_HOVER = "#20242D"   # Hover State
COLOR_BORDER = "#262933"       # Separators
COLOR_BORDER_LIGHT = "#333745" # Border Highlight
COLOR_ACCENT = "#4F46E5"       # Indigo Primary Accent
COLOR_ACCENT_HOVER = "#4338CA"
COLOR_SUCCESS = "#10B981"      # Muted Emerald Green
COLOR_WARNING = "#F59E0B"      # Muted Amber
COLOR_TEXT_PRIMARY = "#F3F4F6"# High Contrast Text
COLOR_TEXT_MUTED = "#9CA3AF"  # Secondary Text
COLOR_TEXT_DIM = "#6B7280"    # Metadata / Captions

# ---------------------------------------------------------------------------
# ANIMATION SYSTEM — set False to disable all tweens on low-end machines
# ---------------------------------------------------------------------------
ANIMATIONS_ENABLED = True

def _hex_to_rgb(hex_color):
    """Convert #RRGGBB to (r, g, b) int tuple."""
    h = hex_color.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def _rgb_to_hex(r, g, b):
    """Convert (r, g, b) floats/ints to #RRGGBB string."""
    return f'#{int(r):02x}{int(g):02x}{int(b):02x}'

def _ease_out_cubic(t):
    """Cubic ease-out: fast start, smooth deceleration. t in [0, 1]."""
    return 1 - (1 - t) ** 3

# CustomTkinter Global Configuration
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class TextureAutomatorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Rhino Studio – Floorplan & Displacement Engine")
        self.geometry("1440x920")
        self.minsize(1200, 780)
        self.configure(fg_color=COLOR_BG)

        # State Variables
        self.selected_image_path = None
        self.selected_texture_key = "p1_turbulence"
        self.selected_wall_color = (150, 150, 150)
        self.active_step = "01"
        self.sidebar_width = 320
        self.console_visible = False
        self.current_elev = 35
        self.current_azim = -45
        self.current_wireframe = False

        # Animation state
        self._progress_current = 0.0
        self._progress_pulse_active = False
        self._dot_pulse_active = False

        # Texture Preset Definitions
        self.textures = [
            {
                "key": "p1_turbulence",
                "title": "Turbulence Waves",
                "category": "Complex Patterns",
                "desc": "Multi-octave sine wave fractal noise displacement",
                "image": os.path.join(TEXTURES_DIR, "p1_turbulence.jpg")
            },
            {
                "key": "p1_cellular",
                "title": "Cellular Worley",
                "category": "Complex Patterns",
                "desc": "Voronoi distance cell organic relief",
                "image": os.path.join(TEXTURES_DIR, "p1_cellular.jpg")
            },
            {
                "key": "p1_diamond",
                "title": "Diamond Pyramid Grid",
                "category": "Complex Patterns",
                "desc": "Taxicab metric geometric pyramid grid relief",
                "image": os.path.join(TEXTURES_DIR, "p1_diamond.jpg")
            },
            {
                "key": "p1_ripple",
                "title": "Water Droplet Ripple",
                "category": "Complex Patterns",
                "desc": "Sharp concentric wave rings radiating from water-droplet impact points",
                "image": os.path.join(TEXTURES_DIR, "p1_ripple.jpg")
            },
            {
                "key": "p2_coiled_earthbag",
                "title": "Coiled Earthbag",
                "category": "Coiled & Fluted",
                "desc": "Contour sine-wave lofted architectural course weave",
                "image": os.path.join(TEXTURES_DIR, "p2_coiled_earthbag.jpg")
            },
            {
                "key": "p5_swirling_rope",
                "title": "Continuous Swirling Rope",
                "category": "Coiled & Fluted",
                "desc": "Continuous spiraling rope course swirling around wall surfaces",
                "image": os.path.join(TEXTURES_DIR, "p5_swirling_rope.jpg")
            },
            {
                "key": "p4_diagonal_fluted",
                "title": "Diagonal Fluted Rib",
                "category": "Coiled & Fluted",
                "desc": "Smooth 45° diagonal corrugated flutes",
                "image": os.path.join(TEXTURES_DIR, "p4_diagonal_fluted.jpg")
            },
            {
                "key": "p3_organic_bumps",
                "title": "Organic Bumps",
                "category": "Realistic Materials",
                "desc": "Layered gradient noise natural plaster",
                "image": os.path.join(TEXTURES_DIR, "p3_organic_bumps.jpg")
            },
            {
                "key": "p3_ridged_rock",
                "title": "Ridged Rock",
                "category": "Realistic Materials",
                "desc": "Sharp stone cladding ridged multifractal",
                "image": os.path.join(TEXTURES_DIR, "p3_ridged_rock.jpg")
            },
            {
                "key": "p3_cracked_stone",
                "title": "Cracked Stone",
                "category": "Realistic Materials",
                "desc": "Voronoi dried mud & crazed stone cell edges",
                "image": os.path.join(TEXTURES_DIR, "p3_cracked_stone.jpg")
            },
            {
                "key": "p3_wood_grain",
                "title": "Wood Grain",
                "category": "Realistic Materials",
                "desc": "Warped concentric timber rings & fine grain",
                "image": os.path.join(TEXTURES_DIR, "p3_wood_grain.jpg")
            },
            {
                "key": "p3_brick_mortar",
                "title": "Brick & Mortar",
                "category": "Realistic Materials",
                "desc": "Coursed brick relief with recessed mortar joints",
                "image": os.path.join(TEXTURES_DIR, "p3_brick_mortar.jpg")
            },
            {
                "key": "p3_draped_fabric",
                "title": "Draped Fabric",
                "category": "Realistic Materials",
                "desc": "Interference of warped waves cloth drapery",
                "image": os.path.join(TEXTURES_DIR, "p3_draped_fabric.jpg")
            },
            {
                "key": "p3_faceted_crystal",
                "title": "Faceted Crystal",
                "category": "Realistic Materials",
                "desc": "Flat low-poly gem facets with per-cell height",
                "image": os.path.join(TEXTURES_DIR, "p3_faceted_crystal.jpg")
            },
            {
                "key": "p6_stone_ashlar",
                "title": "Stone Ashlar Masonry",
                "category": "Realistic Materials",
                "desc": "Rusticated cut-stone blocks with deep mortar joints & per-block 3D relief",
                "image": os.path.join(TEXTURES_DIR, "p6_stone_ashlar.jpg")
            }
        ]

        self._build_ui()
        self.log("Rhino Studio Workspace initialized.")

    # -----------------------------------------------------------------------
    # ANIMATION ENGINE  (all non-blocking — uses .after() loops only)
    # -----------------------------------------------------------------------

    def _animate_color(self, widget, start_hex, end_hex, duration_ms,
                       attr='text_color', step=0, total_steps=None, _id_holder=None):
        """Smoothly interpolate a CTk widget colour attribute from start_hex to end_hex."""
        if not ANIMATIONS_ENABLED:
            try:
                widget.configure(**{attr: end_hex})
            except Exception:
                pass
            return
        if total_steps is None:
            total_steps = max(1, duration_ms // 16)   # ~60 fps
        if _id_holder is None:
            _id_holder = [None]
        if step > total_steps:
            try:
                widget.configure(**{attr: end_hex})
            except Exception:
                pass
            return
        t = _ease_out_cubic(step / total_steps)
        sr, sg, sb = _hex_to_rgb(start_hex)
        er, eg, eb = _hex_to_rgb(end_hex)
        color = _rgb_to_hex(
            sr + (er - sr) * t,
            sg + (eg - sg) * t,
            sb + (eb - sb) * t
        )
        try:
            widget.configure(**{attr: color})
        except Exception:
            pass
        delay = max(1, duration_ms // total_steps)
        _id_holder[0] = self.after(delay, lambda: self._animate_color(
            widget, start_hex, end_hex, duration_ms, attr,
            step + 1, total_steps, _id_holder
        ))

    def _animate_progress(self, target_value, duration_ms=300):
        """Ease the CTkProgressBar fill to target_value over duration_ms."""
        if not ANIMATIONS_ENABLED:
            self.progress_bar.set(target_value)
            self._progress_current = target_value
            return
        start_value = self._progress_current
        total_steps = max(1, duration_ms // 16)
        delay = max(1, duration_ms // total_steps)

        def _step(s):
            if s > total_steps:
                self.progress_bar.set(target_value)
                self._progress_current = target_value
                return
            t = _ease_out_cubic(s / total_steps)
            self.progress_bar.set(start_value + (target_value - start_value) * t)
            self.after(delay, lambda: _step(s + 1))

        _step(0)

    def _start_progress_pulse(self):
        """Cycle the progress bar colour to create a shimmer while the pipeline runs."""
        if not ANIMATIONS_ENABLED:
            return
        self._progress_pulse_active = True
        colors = [COLOR_ACCENT, "#6366F1", COLOR_ACCENT_HOVER, "#6366F1", COLOR_ACCENT]
        idx = [0]

        def _pulse():
            if not self._progress_pulse_active:
                self.progress_bar.configure(progress_color=COLOR_ACCENT)
                return
            self.progress_bar.configure(progress_color=colors[idx[0] % len(colors)])
            idx[0] += 1
            self.after(220, _pulse)

        _pulse()

    def _stop_progress_pulse(self):
        """Stop the progress bar shimmer and restore solid accent colour."""
        self._progress_pulse_active = False
        self.progress_bar.configure(progress_color=COLOR_ACCENT)

    def _pulse_status_dot(self):
        """Alternately dim/brighten the status dot label while the pipeline is busy."""
        if not ANIMATIONS_ENABLED:
            return
        self._dot_pulse_active = True
        bright = COLOR_WARNING
        dim = "#7C5200"
        states = [bright, dim]
        idx = [0]

        def _tick():
            if not self._dot_pulse_active:
                return
            self.lbl_status_dot.configure(text_color=states[idx[0] % 2])
            idx[0] += 1
            self.after(400, _tick)

        _tick()

    def _stop_status_dot_pulse(self):
        """Cancel the pulsing loop on the status dot."""
        self._dot_pulse_active = False

    def _flash_status_dot(self, final_color, final_text,
                          flash_color="#FFFFFF", flashes=2, interval_ms=80):
        """Quick white-flash then settle to final_color/final_text on the status dot."""
        if not ANIMATIONS_ENABLED:
            self.lbl_status_dot.configure(text=final_text, text_color=final_color)
            return
        count = [0]
        max_count = flashes * 2

        def _tick():
            if count[0] >= max_count:
                self.lbl_status_dot.configure(text=final_text, text_color=final_color)
                return
            color = flash_color if count[0] % 2 == 0 else final_color
            self.lbl_status_dot.configure(text_color=color)
            count[0] += 1
            self.after(interval_ms, _tick)

        self.lbl_status_dot.configure(text=final_text)
        _tick()

    def _animate_drawer(self, opening):
        """Slide the log drawer open (height 0 → 110) or closed (110 → 0)."""
        if not ANIMATIONS_ENABLED:
            if opening:
                self.drawer_frame.pack(fill="x", side="bottom")
            else:
                self.drawer_frame.pack_forget()
            return

        target_h = 110 if opening else 0
        start_h  = 0   if opening else 110
        duration_ms = 250
        total_steps = max(1, duration_ms // 16)
        delay = max(1, duration_ms // total_steps)

        if opening:
            self.drawer_frame.pack(fill="x", side="bottom")
            self.drawer_frame.configure(height=1)

        def _step(s):
            if s > total_steps:
                if not opening:
                    self.drawer_frame.pack_forget()
                else:
                    self.drawer_frame.configure(height=target_h)
                return
            t = _ease_out_cubic(s / total_steps)
            h = max(1, int(start_h + (target_h - start_h) * t))
            self.drawer_frame.configure(height=h)
            self.after(delay, lambda: _step(s + 1))

        _step(0)

    def _pulse_drop_zone(self, zone_widget, success=False):
        """Brief highlight pulse on the drop-zone border/background."""
        if not ANIMATIONS_ENABLED:
            return
        accent    = COLOR_SUCCESS if success else COLOR_ACCENT
        base_bg   = "#111318"
        accent_bg = "#0A1F14" if success else "#1A1B35"
        steps = 6

        def _in(s):
            if s > steps:
                _out(0)
                return
            zone_widget.configure(border_color=accent, fg_color=accent_bg)
            self.after(40, lambda: _in(s + 1))

        def _out(s):
            if s > steps:
                zone_widget.configure(border_color="#333745", fg_color=base_bg)
                return
            mid = accent_bg if s < steps // 2 else base_bg
            zone_widget.configure(fg_color=mid)
            self.after(40, lambda: _out(s + 1))

        _in(0)

    def _animate_slider_set(self, slider_widget, entry_widget, target_value, duration_ms=200):
        """Smoothly tween a slider to target_value and sync the paired entry box."""
        if not ANIMATIONS_ENABLED:
            slider_widget.set(target_value)
            entry_widget.delete(0, "end")
            entry_widget.insert(0, f"{target_value:.2f}")
            return
        start_value = slider_widget.get()
        total_steps = max(1, duration_ms // 16)
        delay = max(1, duration_ms // total_steps)

        def _step(s):
            if s > total_steps:
                slider_widget.set(target_value)
                entry_widget.delete(0, "end")
                entry_widget.insert(0, f"{target_value:.2f}")
                return
            t = _ease_out_cubic(s / total_steps)
            v = start_value + (target_value - start_value) * t
            slider_widget.set(v)
            entry_widget.delete(0, "end")
            entry_widget.insert(0, f"{v:.2f}")
            self.after(delay, lambda: _step(s + 1))

        _step(0)

    def _add_hover_animation(self, button, normal_color, hover_color, duration_ms=150):
        """Wire smooth fg_color tween on hover enter/leave for a CTkButton."""
        if not ANIMATIONS_ENABLED:
            return

        def on_enter(_e):
            self._animate_color(button, normal_color, hover_color, duration_ms, attr="fg_color")

        def on_leave(_e):
            self._animate_color(button, hover_color, normal_color, duration_ms, attr="fg_color")

        button.bind("<Enter>", on_enter)
        button.bind("<Leave>", on_leave)

    def _show_generation_success_overlay(self):
        """Fade-in / fade-out checkmark canvas overlay on the 3D viewport."""
        if not ANIMATIONS_ENABLED:
            return
        try:
            vc = self.viewport_container
            w = vc.winfo_width() or 460
            h = vc.winfo_height() or 320
            overlay = tk.Canvas(vc, width=w, height=h, bg="#060709",
                                highlightthickness=0)
            overlay.place(x=0, y=0, relwidth=1, relheight=1)

            cx, cy, r = w // 2, h // 2, 52
            overlay.create_oval(cx - r, cy - r, cx + r, cy + r,
                                fill="#064E3B", outline=COLOR_SUCCESS, width=3,
                                tags="circle")
            overlay.create_text(cx, cy, text="✓",
                                font=("Segoe UI", 38, "bold"),
                                fill=COLOR_SUCCESS, tags="check")

            # alpha ramp: fade in → hold → fade out
            alphas = (list(range(0, 256, 28)) + [255] * 6
                      + list(range(255, -1, -28)))
            idx = [0]
            sr, sg, sb = _hex_to_rgb(COLOR_SUCCESS)
            br, bg_c, bb = _hex_to_rgb("#060709")

            def _tick():
                if idx[0] >= len(alphas):
                    try:
                        overlay.destroy()
                    except Exception:
                        pass
                    return
                a = alphas[idx[0]] / 255
                c = _rgb_to_hex(
                    sr * a + br * (1 - a),
                    sg * a + bg_c * (1 - a),
                    sb * a + bb * (1 - a)
                )
                try:
                    overlay.itemconfig("check", fill=c)
                    overlay.itemconfig("circle", outline=c)
                except Exception:
                    pass
                idx[0] += 1
                self.after(35, _tick)

            _tick()
        except Exception:
            pass

    def _build_ui(self):
        # -------------------------------------------------------------------
        # 1. APPLICATION SHELL HEADER
        # -------------------------------------------------------------------
        self.header = ctk.CTkFrame(self, height=48, corner_radius=0, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_BORDER)
        self.header.pack(fill="x", side="top")

        # App Brand & Subtitle
        brand_frame = ctk.CTkFrame(self.header, fg_color="transparent")
        brand_frame.pack(side="left", padx=(16, 12), pady=8)

        lbl_brand = ctk.CTkLabel(
            brand_frame,
            text="RHINO STUDIO",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY
        )
        lbl_brand.pack(side="left")

        lbl_sub = ctk.CTkLabel(
            brand_frame,
            text="Floorplan & Displacement Engine",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_ACCENT,
            fg_color="#1E1B4B",
            corner_radius=4,
            padx=6,
            pady=2
        )
        lbl_sub.pack(side="left", padx=(8, 0))

        # Center Active Project File Badge
        self.lbl_project_file = ctk.CTkLabel(
            self.header,
            text="Project: Untitled (No Floorplan Loaded)",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_project_file.pack(side="left", expand=True)

        # Right Indicators & Utilities
        header_right = ctk.CTkFrame(self.header, fg_color="transparent")
        header_right.pack(side="right", padx=16, pady=8)

        # RoboFlow API Status Indicator Dot
        api_text = "RoboFlow: Connected" if ROBOFLOW_API_KEY else "RoboFlow: Key Missing (.env)"
        api_color = COLOR_SUCCESS if ROBOFLOW_API_KEY else COLOR_WARNING
        api_dot = "● " + api_text

        self.lbl_api_status = ctk.CTkLabel(
            header_right,
            text=api_dot,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=api_color
        )
        self.lbl_api_status.pack(side="left", padx=(0, 12))

        btn_settings = ctk.CTkButton(
            header_right,
            text="Settings",
            command=self._show_settings_dialog,
            fg_color=COLOR_CARD,
            hover_color=COLOR_CARD_HOVER,
            height=26,
            width=70,
            font=ctk.CTkFont(size=10, weight="bold"),
            border_width=1,
            border_color=COLOR_BORDER
        )
        btn_settings.pack(side="left")

        # -------------------------------------------------------------------
        # 2. MAIN WORKSPACE SPLIT (Sidebar + Viewport + Material Browser)
        # -------------------------------------------------------------------
        self.workspace = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.workspace.pack(fill="both", expand=True)
        self.workspace.grid_columnconfigure(0, weight=0, minsize=self.sidebar_width) # Sidebar Inspector
        self.workspace.grid_columnconfigure(1, weight=1)             # Main Viewport Stage
        self.workspace.grid_rowconfigure(0, weight=1)

        # --- LEFT SIDEBAR: NUMBERED WORKFLOW INSPECTOR ---
        self.sidebar_frame = ctk.CTkFrame(self.workspace, fg_color=COLOR_PANEL, corner_radius=0, border_width=1, border_color=COLOR_BORDER)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.sidebar_frame.grid_rowconfigure(1, weight=1)
        self.sidebar_frame.grid_columnconfigure(0, weight=1)

        # Workflow Nav Buttons Header
        self._build_workflow_step_bar(self.sidebar_frame)

        # Scrollable Inspector Form Container
        self.inspector_scroll = ctk.CTkScrollableFrame(
            self.sidebar_frame,
            fg_color="transparent",
            corner_radius=0
        )
        self.inspector_scroll.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)

        self._build_inspector_workflow_forms(self.inspector_scroll)

        # --- RIGHT STAGE: 3D VIEWPORT & MATERIAL BROWSER ---
        self.main_stage = ctk.CTkFrame(self.workspace, fg_color=COLOR_BG, corner_radius=0)
        self.main_stage.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        self.main_stage.grid_rowconfigure(0, weight=5) # 3D Viewport Centerpiece
        self.main_stage.grid_rowconfigure(1, weight=4) # Parametric Material Browser
        self.main_stage.grid_columnconfigure(0, weight=1)

        self._build_3d_viewport(self.main_stage)
        self._build_material_browser(self.main_stage)

        # -------------------------------------------------------------------
        # 3. BOTTOM APPLICATION STATUS BAR
        # -------------------------------------------------------------------
        self.bottom_bar = ctk.CTkFrame(self, height=32, corner_radius=0, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_BORDER)
        self.bottom_bar.pack(fill="x", side="bottom")

        bar_inner = ctk.CTkFrame(self.bottom_bar, fg_color="transparent")
        bar_inner.pack(fill="x", padx=14, pady=4)

        self.lbl_status_dot = ctk.CTkLabel(
            bar_inner,
            text="● Ready",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_SUCCESS
        )
        self.lbl_status_dot.pack(side="left", padx=(0, 10))

        self.lbl_pipeline_status = ctk.CTkLabel(
            bar_inner,
            text="Pipeline: Idle | Select floorplan image to begin",
            font=ctk.CTkFont(size=10),
            text_color=COLOR_TEXT_MUTED
        )
        self.lbl_pipeline_status.pack(side="left")

        self.progress_bar = ctk.CTkProgressBar(
            bar_inner,
            height=4,
            corner_radius=2,
            fg_color=COLOR_BORDER,
            progress_color=COLOR_ACCENT,
            width=180
        )
        self.progress_bar.pack(side="left", padx=16)
        self.progress_bar.set(0)

        self.btn_log_toggle = ctk.CTkButton(
            bar_inner,
            text="Console",
            command=self._toggle_console_drawer,
            fg_color=COLOR_CARD,
            hover_color=COLOR_CARD_HOVER,
            height=22,
            width=65,
            font=ctk.CTkFont(size=9, weight="bold"),
            border_width=1,
            border_color=COLOR_BORDER
        )
        self.btn_log_toggle.pack(side="right")

        self.lbl_meta_stats = ctk.CTkLabel(
            bar_inner,
            text="Units: cm  |  Engine: Rhino Common",
            font=ctk.CTkFont(size=9),
            text_color=COLOR_TEXT_DIM
        )
        self.lbl_meta_stats.pack(side="right", padx=(0, 14))

        # Drawer Textbox for Logs (Collapsible)
        self.drawer_frame = ctk.CTkFrame(self, fg_color=COLOR_PANEL, corner_radius=0, border_width=1, border_color=COLOR_BORDER)
        self.log_box = ctk.CTkTextbox(
            self.drawer_frame,
            height=85,
            corner_radius=4,
            fg_color="#090A0D",
            text_color="#A3E635",
            font=ctk.CTkFont(family="Consolas", size=10)
        )
        self.log_box.pack(fill="x", padx=12, pady=6)

    # -------------------------------------------------------------------
    # WORKFLOW STEP SIDEBAR & FORMS
    # -------------------------------------------------------------------
    def _build_workflow_step_bar(self, parent):
        step_header = ctk.CTkFrame(parent, fg_color="transparent")
        step_header.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))

        top_row = ctk.CTkFrame(step_header, fg_color="transparent")
        top_row.pack(fill="x")

        lbl_wf = ctk.CTkLabel(
            top_row,
            text="WORKFLOW (6 STEPS)",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY
        )
        lbl_wf.pack(side="left")

        self.lbl_sidebar_width_val = ctk.CTkLabel(
            top_row,
            text=f"{self.sidebar_width}px",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_ACCENT,
            fg_color="#1E1B4B",
            corner_radius=4,
            padx=6,
            pady=1
        )
        self.lbl_sidebar_width_val.pack(side="right")

        # Sidebar width resize options (Presets & Step +/- & Slider)
        resize_controls = ctk.CTkFrame(step_header, fg_color=COLOR_CARD, corner_radius=6, border_width=1, border_color=COLOR_BORDER)
        resize_controls.pack(fill="x", pady=(6, 2), padx=0)

        ctrl_inner = ctk.CTkFrame(resize_controls, fg_color="transparent")
        ctrl_inner.pack(fill="x", padx=6, pady=4)

        lbl_ctrl_title = ctk.CTkLabel(
            ctrl_inner, text="Resize:", font=ctk.CTkFont(size=9, weight="bold"), text_color=COLOR_TEXT_DIM
        )
        lbl_ctrl_title.pack(side="left", padx=(0, 4))

        btn_preset_s = ctk.CTkButton(
            ctrl_inner, text="240", width=30, height=20, font=ctk.CTkFont(size=9, weight="bold"),
            fg_color=COLOR_PANEL, hover_color=COLOR_CARD_HOVER, command=lambda: self._set_sidebar_width(240)
        )
        btn_preset_s.pack(side="left", padx=1)

        btn_preset_m = ctk.CTkButton(
            ctrl_inner, text="320", width=30, height=20, font=ctk.CTkFont(size=9, weight="bold"),
            fg_color=COLOR_PANEL, hover_color=COLOR_CARD_HOVER, command=lambda: self._set_sidebar_width(320)
        )
        btn_preset_m.pack(side="left", padx=1)

        btn_preset_l = ctk.CTkButton(
            ctrl_inner, text="420", width=30, height=20, font=ctk.CTkFont(size=9, weight="bold"),
            fg_color=COLOR_PANEL, hover_color=COLOR_CARD_HOVER, command=lambda: self._set_sidebar_width(420)
        )
        btn_preset_l.pack(side="left", padx=1)

        btn_minus = ctk.CTkButton(
            ctrl_inner, text="−", width=18, height=20, font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=COLOR_PANEL, hover_color=COLOR_CARD_HOVER, command=lambda: self._set_sidebar_width(self.sidebar_width - 30)
        )
        btn_minus.pack(side="left", padx=(4, 1))

        btn_plus = ctk.CTkButton(
            ctrl_inner, text="+", width=18, height=20, font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=COLOR_PANEL, hover_color=COLOR_CARD_HOVER, command=lambda: self._set_sidebar_width(self.sidebar_width + 30)
        )
        btn_plus.pack(side="left", padx=1)

        self.slider_sidebar_width = ctk.CTkSlider(
            ctrl_inner, from_=200, to=550, number_of_steps=70, height=12, width=65,
            command=self._on_sidebar_slider_change, button_color=COLOR_ACCENT, button_hover_color=COLOR_ACCENT_HOVER
        )
        self.slider_sidebar_width.set(self.sidebar_width)
        self.slider_sidebar_width.pack(side="right", padx=(4, 0))

    def _build_inspector_workflow_forms(self, parent):
        # 01  FLOORPLAN
        self.sec_floor = self._create_workflow_section(
            parent, "01", "FLOORPLAN", "Upload & AI Detect", True
        )
        drop_zone = ctk.CTkFrame(self.sec_floor, corner_radius=6, fg_color="#111318", border_width=1, border_color=COLOR_BORDER_LIGHT)
        drop_zone.pack(fill="x", padx=10, pady=(4, 6))
        self.drop_zone_frame = drop_zone  # stored for animation

        lbl_drop = ctk.CTkLabel(
            drop_zone,
            text="+\nDrop 2D Floorplan Here\nor Click to Browse File",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_MUTED
        )
        lbl_drop.pack(pady=12)
        drop_zone.bind("<Button-1>", lambda e: self._select_image())
        lbl_drop.bind("<Button-1>", lambda e: self._select_image())
        # Hover pulse animations on drop zone
        drop_zone.bind("<Enter>", lambda e: self._pulse_drop_zone(self.drop_zone_frame, success=False))
        lbl_drop.bind("<Enter>", lambda e: self._pulse_drop_zone(self.drop_zone_frame, success=False))

        self.lbl_file_details = ctk.CTkLabel(
            self.sec_floor,
            text="No image loaded",
            font=ctk.CTkFont(size=10),
            text_color=COLOR_TEXT_DIM
        )
        self.lbl_file_details.pack(anchor="w", padx=10, pady=(0, 6))

        # 02  BUILDING
        self.sec_bld = self._create_workflow_section(
            parent, "02", "BUILDING", "Architectural Heights", True
        )
        dim_grid = ctk.CTkFrame(self.sec_bld, fg_color="transparent")
        dim_grid.pack(fill="x", padx=8, pady=(4, 6))

        self.entry_wall_h = self._create_cad_input(dim_grid, "WALL HEIGHT", "250.0", "cm", 0, 0)
        self.entry_door_h = self._create_cad_input(dim_grid, "DOOR HEIGHT", "200.0", "cm", 0, 1)
        self.entry_win_sill = self._create_cad_input(dim_grid, "WINDOW SILL", "90.0", "cm", 1, 0)
        self.entry_win_h = self._create_cad_input(dim_grid, "WINDOW HEIGHT", "120.0", "cm", 1, 1)

        # 03  MATERIAL
        self.sec_mat = self._create_workflow_section(
            parent, "03", "MATERIAL", "Wall Finish & Color", True
        )
        swatch_frame = ctk.CTkFrame(self.sec_mat, fg_color="transparent")
        swatch_frame.pack(fill="x", padx=8, pady=(4, 4))

        self.preset_colors = [
            {"name": "Concrete Gray", "rgb": (150, 150, 150), "hex": "#969696"},
            {"name": "Pure White", "rgb": (240, 240, 240), "hex": "#F0F0F0"},
            {"name": "Warm Beige", "rgb": (215, 195, 165), "hex": "#D7C3A5"},
            {"name": "Terracotta", "rgb": (185, 80, 55), "hex": "#B95037"},
            {"name": "Slate Charcoal", "rgb": (60, 65, 75), "hex": "#3C414B"},
            {"name": "Sage Green", "rgb": (120, 140, 110), "hex": "#788C6E"},
            {"name": "Modern Navy", "rgb": (45, 65, 95), "hex": "#2D415F"},
            {"name": "Ochre Gold", "rgb": (205, 150, 60), "hex": "#CD963C"},
        ]

        for idx, c_info in enumerate(self.preset_colors):
            r = idx // 4
            c = idx % 4
            btn = ctk.CTkButton(
                swatch_frame,
                text="",
                width=24,
                height=22,
                corner_radius=4,
                fg_color=c_info["hex"],
                hover_color=c_info["hex"],
                command=lambda ci=c_info: self._select_preset_color(ci)
            )
            btn.grid(row=r, column=c, padx=3, pady=2)

        picker_row = ctk.CTkFrame(self.sec_mat, fg_color="transparent")
        picker_row.pack(fill="x", padx=8, pady=(2, 6))

        btn_custom = ctk.CTkButton(
            picker_row,
            text="Custom",
            command=self._open_color_picker,
            fg_color=COLOR_CARD_HOVER,
            hover_color=COLOR_BORDER_LIGHT,
            height=24,
            width=65,
            font=ctk.CTkFont(size=9, weight="bold")
        )
        btn_custom.pack(side="left", padx=(0, 6))

        self.color_preview_badge = ctk.CTkButton(
            picker_row,
            text="Concrete Gray (#969696)",
            state="disabled",
            height=24,
            fg_color="#969696",
            text_color_disabled="#000000",
            font=ctk.CTkFont(size=9, weight="bold")
        )
        self.color_preview_badge.pack(side="left", fill="x", expand=True)

        # 04  DISPLACEMENT
        self.sec_disp = self._create_workflow_section(
            parent, "04", "DISPLACEMENT", "Texture Parameters", True
        )
        disp_box = ctk.CTkFrame(self.sec_disp, fg_color="transparent")
        disp_box.pack(fill="x", padx=8, pady=(4, 6))

        # Frequency Slider & Manual Entry Box
        freq_row = ctk.CTkFrame(disp_box, fg_color="transparent")
        freq_row.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(freq_row, text="FREQUENCY SCALE", font=ctk.CTkFont(size=9, weight="bold"), text_color=COLOR_TEXT_MUTED).pack(side="left")
        
        self.entry_freq = ctk.CTkEntry(
            freq_row, width=58, height=22, font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=COLOR_CARD, border_color=COLOR_BORDER_LIGHT, text_color=COLOR_TEXT_PRIMARY, justify="center"
        )
        self.entry_freq.insert(0, "1.00")
        self.entry_freq.pack(side="right")
        self.entry_freq.bind("<KeyRelease>", self._on_freq_entry_change)
        self.entry_freq.bind("<FocusOut>", self._on_freq_entry_change)

        self.slider_freq = ctk.CTkSlider(
            disp_box, from_=0.1, to=10.0, number_of_steps=99, height=12,
            command=self._on_freq_slider_change, button_color=COLOR_ACCENT, button_hover_color=COLOR_ACCENT_HOVER
        )
        self.slider_freq.set(1.0)
        self.slider_freq.pack(fill="x", pady=(2, 2))

        ctk.CTkLabel(disp_box, text="Controls pattern density. Adjust slider or type exact scale in box.", font=ctk.CTkFont(size=8), text_color=COLOR_TEXT_DIM).pack(anchor="w", pady=(0, 6))

        # Amplitude Slider & Manual Entry Box
        amp_row = ctk.CTkFrame(disp_box, fg_color="transparent")
        amp_row.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(amp_row, text="DISPLACEMENT AMPLITUDE", font=ctk.CTkFont(size=9, weight="bold"), text_color=COLOR_TEXT_MUTED).pack(side="left")
        
        self.entry_amp = ctk.CTkEntry(
            amp_row, width=58, height=22, font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=COLOR_CARD, border_color=COLOR_BORDER_LIGHT, text_color=COLOR_TEXT_PRIMARY, justify="center"
        )
        self.entry_amp.insert(0, "1.00")
        self.entry_amp.pack(side="right")
        self.entry_amp.bind("<KeyRelease>", self._on_amp_entry_change)
        self.entry_amp.bind("<FocusOut>", self._on_amp_entry_change)

        self.slider_amp = ctk.CTkSlider(
            disp_box, from_=0.1, to=25.0, number_of_steps=249, height=12,
            command=self._on_amp_slider_change, button_color=COLOR_ACCENT, button_hover_color=COLOR_ACCENT_HOVER
        )
        self.slider_amp.set(1.0)
        self.slider_amp.pack(fill="x", pady=(2, 2))

        ctk.CTkLabel(disp_box, text="Controls 3D surface depth. Adjust slider or type exact scale in box (e.g. 1.0 to 25.0+).", font=ctk.CTkFont(size=8), text_color=COLOR_TEXT_DIM).pack(anchor="w", pady=(0, 4))

        # 05  GENERATE
        self.sec_gen = self._create_workflow_section(
            parent, "05", "GENERATE", "Rhino CAD Pipeline", True
        )
        self.btn_generate = ctk.CTkButton(
            self.sec_gen,
            text="GENERATE RHINO MODEL",
            command=self._start_pipeline,
            fg_color=COLOR_ACCENT,
            hover_color=COLOR_ACCENT_HOVER,
            height=36,
            font=ctk.CTkFont(size=11, weight="bold"),
            state="disabled"
        )
        self.btn_generate.pack(fill="x", padx=10, pady=(6, 8))
        self._add_hover_animation(self.btn_generate, COLOR_ACCENT, COLOR_ACCENT_HOVER)

        # 06  EXPORT
        self.sec_exp = self._create_workflow_section(
            parent, "06", "EXPORT", "CAD & Material Maps", True
        )
        exp_row = ctk.CTkFrame(self.sec_exp, fg_color="transparent")
        exp_row.pack(fill="x", padx=8, pady=(4, 6))

        btn_exp_cad = ctk.CTkButton(
            exp_row, text="Export OBJ/STL", command=self._export_mesh,
            fg_color=COLOR_CARD_HOVER, hover_color=COLOR_BORDER_LIGHT, height=26, font=ctk.CTkFont(size=9, weight="bold")
        )
        btn_exp_cad.pack(side="left", fill="x", expand=True, padx=(0, 3))

        btn_exp_pbr = ctk.CTkButton(
            exp_row, text="Export PBR Maps", command=self._generate_pbr_maps_action,
            fg_color=COLOR_CARD_HOVER, hover_color=COLOR_BORDER_LIGHT, height=26, font=ctk.CTkFont(size=9, weight="bold")
        )
        btn_exp_pbr.pack(side="left", fill="x", expand=True, padx=(3, 0))

    def _create_workflow_section(self, parent, step_num, title, subtitle, expanded=True):
        card = ctk.CTkFrame(parent, corner_radius=6, fg_color=COLOR_CARD, border_width=1, border_color=COLOR_BORDER)
        card.pack(fill="x", padx=8, pady=4)

        sec_hdr = ctk.CTkFrame(card, fg_color="transparent")
        sec_hdr.pack(fill="x", padx=10, pady=(6, 4))

        lbl_step = ctk.CTkLabel(sec_hdr, text=step_num, font=ctk.CTkFont(size=10, weight="bold"), text_color=COLOR_ACCENT)
        lbl_step.pack(side="left", padx=(0, 6))

        lbl_t = ctk.CTkLabel(sec_hdr, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_PRIMARY)
        lbl_t.pack(side="left")

        lbl_sub = ctk.CTkLabel(sec_hdr, text=f"•  {subtitle}", font=ctk.CTkFont(size=9), text_color=COLOR_TEXT_DIM)
        lbl_sub.pack(side="left", padx=(6, 0))

        return card

    def _create_cad_input(self, parent, label_text, default_val, unit_str, row, col):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=col, padx=3, pady=2, sticky="ew")

        lbl = ctk.CTkLabel(frame, text=label_text, font=ctk.CTkFont(size=8, weight="bold"), text_color=COLOR_TEXT_DIM)
        lbl.pack(anchor="w")

        sub = ctk.CTkFrame(frame, fg_color="transparent")
        sub.pack(fill="x", pady=(1, 0))

        entry = ctk.CTkEntry(sub, width=60, height=22, font=ctk.CTkFont(size=10), fg_color="#111318", border_color=COLOR_BORDER)
        entry.insert(0, default_val)
        entry.pack(side="left")

        unit_lbl = ctk.CTkLabel(sub, text=f" {unit_str}", font=ctk.CTkFont(size=9), text_color=COLOR_TEXT_MUTED)
        unit_lbl.pack(side="left")

        return entry

    # -------------------------------------------------------------------
    # 3D VIEWPORT STAGE
    # -------------------------------------------------------------------
    def _build_3d_viewport(self, parent):
        v_card = ctk.CTkFrame(parent, corner_radius=6, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_BORDER)
        v_card.grid(row=0, column=0, padx=10, pady=(10, 4), sticky="nsew")

        # Viewport Header Bar
        v_header = ctk.CTkFrame(v_card, height=32, fg_color="transparent")
        v_header.pack(fill="x", padx=12, pady=(6, 2))

        lbl_v_title = ctk.CTkLabel(
            v_header, text="3D CAD VIEWPORT", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_PRIMARY
        )
        lbl_v_title.pack(side="left")

        # Floating CAD Camera Viewport Toolbar
        toolbar = ctk.CTkFrame(v_header, fg_color="transparent")
        toolbar.pack(side="right")

        btn_iso = ctk.CTkButton(toolbar, text="Isometric", command=lambda: self._change_viewport_camera(35, -45), fg_color=COLOR_CARD, hover_color=COLOR_CARD_HOVER, height=22, width=65, font=ctk.CTkFont(size=9))
        btn_iso.pack(side="left", padx=2)

        btn_top = ctk.CTkButton(toolbar, text="Top View", command=lambda: self._change_viewport_camera(90, -90), fg_color=COLOR_CARD, hover_color=COLOR_CARD_HOVER, height=22, width=60, font=ctk.CTkFont(size=9))
        btn_top.pack(side="left", padx=2)

        btn_front = ctk.CTkButton(toolbar, text="Front", command=lambda: self._change_viewport_camera(0, -90), fg_color=COLOR_CARD, hover_color=COLOR_CARD_HOVER, height=22, width=50, font=ctk.CTkFont(size=9))
        btn_front.pack(side="left", padx=2)

        btn_wire = ctk.CTkButton(toolbar, text="Wireframe", command=self._toggle_wireframe_view, fg_color=COLOR_CARD, hover_color=COLOR_CARD_HOVER, height=22, width=65, font=ctk.CTkFont(size=9))
        btn_wire.pack(side="left", padx=2)

        btn_render_v = ctk.CTkButton(toolbar, text="Render", command=self._render_3d_preview, fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER, height=22, width=55, font=ctk.CTkFont(size=9, weight="bold"))
        btn_render_v.pack(side="left", padx=2)

        # Viewport Canvas Container
        self.viewport_container = ctk.CTkFrame(v_card, fg_color="#060709", corner_radius=4, border_width=1, border_color=COLOR_BORDER)
        self.viewport_container.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        self.preview_canvas = ctk.CTkLabel(
            self.viewport_container,
            text="Ready for Visualization\n\nUpload a floorplan and click 'Render' to generate architectural 3D preview.",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_DIM
        )
        self.preview_canvas.pack(fill="both", expand=True)

    # -------------------------------------------------------------------
    # PARAMETRIC MATERIAL BROWSER
    # -------------------------------------------------------------------
    def _build_material_browser(self, parent):
        m_card = ctk.CTkFrame(parent, corner_radius=6, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_BORDER)
        m_card.grid(row=1, column=0, padx=10, pady=(4, 10), sticky="nsew")

        m_header = ctk.CTkFrame(m_card, fg_color="transparent")
        m_header.pack(fill="x", padx=12, pady=(8, 6))

        lbl_m_title = ctk.CTkLabel(
            m_header, text="TEXTURE OPTIONS", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color=COLOR_TEXT_PRIMARY
        )
        lbl_m_title.pack(side="left")

        lbl_m_sub = ctk.CTkLabel(
            m_header, text="• All presets available on one single slide", font=ctk.CTkFont(size=9), text_color=COLOR_TEXT_DIM
        )
        lbl_m_sub.pack(side="left", padx=(6, 0))

        self.selected_texture_badge = ctk.CTkLabel(
            m_header, text="Active: Turbulence Waves", font=ctk.CTkFont(size=10, weight="bold"), text_color=COLOR_SUCCESS
        )
        self.selected_texture_badge.pack(side="right", padx=(0, 4))

        # Single Slide Gallery Container (Grid)
        self.scroll_gallery = ctk.CTkScrollableFrame(
            m_card, fg_color="#090A0D", corner_radius=6
        )
        self.scroll_gallery.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        for c_idx in range(3):
            self.scroll_gallery.grid_columnconfigure(c_idx, weight=1)

        self._render_texture_grid()

    # -------------------------------------------------------------------
    # LOGIC, HANDLERS, & PIPELINE INTEGRATION
    # -------------------------------------------------------------------
    def log(self, message):
        now = datetime.now().strftime("%H:%M:%S")
        log_line = f"[{now}] {message}\n"
        self.log_box.insert("end", log_line)
        self.log_box.see("end")

    def _toggle_console_drawer(self):
        if self.console_visible:
            self._animate_drawer(opening=False)
            self.console_visible = False
            self.btn_log_toggle.configure(text="Console")
        else:
            self._animate_drawer(opening=True)
            self.console_visible = True
            self.btn_log_toggle.configure(text="Hide Log")

    def _on_sidebar_slider_change(self, val):
        self._set_sidebar_width(int(val), update_slider=False)

    def _set_sidebar_width(self, w, update_slider=True):
        w = int(max(200, min(550, w)))
        self.sidebar_width = w
        self.workspace.grid_columnconfigure(0, weight=0, minsize=self.sidebar_width)
        if hasattr(self, 'lbl_sidebar_width_val'):
            self.lbl_sidebar_width_val.configure(text=f"{w}px")
        if update_slider and hasattr(self, 'slider_sidebar_width'):
            self.slider_sidebar_width.set(w)

    def _on_freq_slider_change(self, value):
        val_str = f"{value:.2f}"
        if self.entry_freq.get() != val_str:
            self.entry_freq.delete(0, "end")
            self.entry_freq.insert(0, val_str)

    def _on_amp_slider_change(self, value):
        val_str = f"{value:.2f}"
        if self.entry_amp.get() != val_str:
            self.entry_amp.delete(0, "end")
            self.entry_amp.insert(0, val_str)

    def _on_freq_entry_change(self, event=None):
        try:
            val = float(self.entry_freq.get())
            clamped = max(0.01, min(20.0, val))
            self.slider_freq.set(clamped)
        except ValueError:
            pass

    def _on_amp_entry_change(self, event=None):
        try:
            val = float(self.entry_amp.get())
            clamped = max(0.01, min(50.0, val))
            self.slider_amp.set(clamped)
        except ValueError:
            pass

    def _change_viewport_camera(self, elev, azim):
        self.current_elev = elev
        self.current_azim = azim
        if os.path.exists(JSON_OUTPUT_PATH):
            self._render_3d_preview()

    def _toggle_wireframe_view(self):
        self.current_wireframe = not self.current_wireframe
        if os.path.exists(JSON_OUTPUT_PATH):
            self._render_3d_preview()

    def _show_settings_dialog(self):
        messagebox.showinfo(
            "Settings & Configuration",
            f"Rhino Executable: {RHINO_EXE_PATH}\n\nRoboFlow Key: {'Loaded' if ROBOFLOW_API_KEY else 'Missing (.env)'}\n\nOutput Directory: {BASE_DIR}"
        )

    def _load_ctk_image(self, path, size=(160, 120)):
        if os.path.exists(path):
            try:
                pil_img = Image.open(path)
                return ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=size)
            except Exception as e:
                print(f"Error loading image {path}: {e}")
        return None

    def _render_texture_grid(self):
        for widget in self.scroll_gallery.winfo_children():
            widget.destroy()

        self.texture_cards = {}
        cols = 3  # 3 spacious columns on a single slide view

        for c_idx in range(cols):
            self.scroll_gallery.grid_columnconfigure(c_idx, weight=1)

        for idx, tex in enumerate(self.textures):
            row = idx // cols
            col = idx % cols

            card = ctk.CTkFrame(
                self.scroll_gallery, corner_radius=8, fg_color=COLOR_CARD,
                border_width=1, border_color=COLOR_BORDER
            )
            card.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")

            content = ctk.CTkFrame(card, fg_color="transparent")
            content.pack(fill="both", expand=True, padx=8, pady=8)

            # Large high-res texture preview image
            ctk_img = self._load_ctk_image(tex["image"], size=(160, 120))
            if ctk_img:
                lbl_img = ctk.CTkLabel(content, image=ctk_img, text="", corner_radius=6)
                lbl_img.pack(side="top", pady=(0, 6))

            hdr_frame = ctk.CTkFrame(content, fg_color="transparent")
            hdr_frame.pack(fill="x", anchor="w")

            title = ctk.CTkLabel(
                hdr_frame, text=tex["title"], font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color=COLOR_TEXT_PRIMARY, anchor="w"
            )
            title.pack(side="left")

            badge = ctk.CTkLabel(
                hdr_frame, text="", font=ctk.CTkFont(size=9, weight="bold"),
                text_color=COLOR_SUCCESS, fg_color="transparent", corner_radius=4, padx=4, pady=1
            )
            badge.pack(side="right")

            desc = ctk.CTkLabel(
                content, text=tex["desc"], font=ctk.CTkFont(size=9),
                text_color=COLOR_TEXT_MUTED, anchor="w", justify="left", wraplength=180
            )
            desc.pack(anchor="w", pady=(2, 0))

            click_func = lambda e, k=tex["key"]: self._select_texture(k)
            for widget in [card, content, hdr_frame, title, desc, badge]:
                widget.bind("<Button-1>", click_func)
            if ctk_img:
                lbl_img.bind("<Button-1>", click_func)

            self.texture_cards[tex["key"]] = {
                "frame": card,
                "badge": badge
            }

        self._update_texture_card_styles()

    def _select_image(self):
        file_path = filedialog.askopenfilename(
            title="Select 2D Floorplan Image",
            filetypes=[("Image Files", "*.png;*.jpg;*.jpeg")]
        )
        if file_path:
            self.selected_image_path = file_path
            filename = os.path.basename(file_path)
            self.lbl_file_details.configure(
                text=f"Selected: {filename}",
                text_color=COLOR_SUCCESS
            )
            self.lbl_project_file.configure(
                text=f"Project: {filename}",
                text_color=COLOR_TEXT_PRIMARY
            )
            self.btn_generate.configure(state="normal")
            self.log(f"Loaded floorplan image: '{filename}'")
            # Pulse the drop zone green to confirm successful upload
            if hasattr(self, 'drop_zone_frame'):
                self._pulse_drop_zone(self.drop_zone_frame, success=True)

    def _select_texture(self, key):
        self.selected_texture_key = key
        tex_obj = next((t for t in self.textures if t["key"] == key), None)
        title = tex_obj["title"] if tex_obj else key
        self.selected_texture_badge.configure(text=f"Active: {title}")
        self._update_texture_card_styles()
        self.log(f"Selected material preset: '{title}' ({key})")

    def _update_texture_card_styles(self):
        for k, card_info in self.texture_cards.items():
            if k == self.selected_texture_key:
                card_info["frame"].configure(border_color=COLOR_SUCCESS, border_width=2, fg_color="#14241B")
                card_info["badge"].configure(text="✓ APPLIED", fg_color="#064E3B", text_color="#34D399")
            else:
                card_info["frame"].configure(border_color=COLOR_BORDER, border_width=1, fg_color=COLOR_CARD)
                card_info["badge"].configure(text="", fg_color="transparent")

    def _select_preset_color(self, color_info):
        self.selected_wall_color = color_info["rgb"]
        self._update_color_preview(color_info["name"], color_info["hex"])
        self.log(f"Selected wall finish preset: '{color_info['name']}' ({color_info['hex']})")
        if os.path.exists(JSON_OUTPUT_PATH):
            self._render_3d_preview()

    def _open_color_picker(self):
        init_hex = '#%02x%02x%02x' % tuple(self.selected_wall_color)
        color_code = colorchooser.askcolor(title="Choose Wall Color", initialcolor=init_hex)
        if color_code and color_code[0] and color_code[1]:
            rgb = tuple(int(c) for c in color_code[0])
            hex_val = color_code[1]
            self.selected_wall_color = rgb
            self._update_color_preview(f"Custom ({hex_val})", hex_val)
            self.log(f"Selected custom wall color: RGB{rgb} ({hex_val})")
            if os.path.exists(JSON_OUTPUT_PATH):
                self._render_3d_preview()

    def _update_color_preview(self, name, hex_code):
        r, g, b = self.selected_wall_color
        luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
        text_color = "#000000" if luminance > 0.55 else "#FFFFFF"
        self.color_preview_badge.configure(
            fg_color=hex_code,
            text=f"{name}",
            text_color_disabled=text_color
        )



    def _generate_pbr_maps_action(self):
        self.log(f"Generating 5-map PBR material texture maps for '{self.selected_texture_key}'...")
        success = core_engine.generate_pbr_maps(self.selected_texture_key, PBR_MAPS_DIR)
        if success:
            self.log(f"Exported PBR Material Maps (Albedo, Normal, Roughness, AO, Height) to '{PBR_MAPS_DIR}'")
            messagebox.showinfo("PBR Map Export Success", f"Exported 5 PBR texture maps to:\n{PBR_MAPS_DIR}")
        else:
            self.log("Failed to generate PBR maps.")

    def _render_3d_preview(self):
        if not os.path.exists(JSON_OUTPUT_PATH):
            messagebox.showwarning("Warning", "No detection output found. Please select an image and run inference first.")
            return

        self.log("Rendering 3D viewport preview...")

        try:
            wall_h = float(self.entry_wall_h.get())
            door_h = float(self.entry_door_h.get())
            win_sill = float(self.entry_win_sill.get())
            win_h = float(self.entry_win_h.get())
        except ValueError:
            wall_h, door_h, win_sill, win_h = 250.0, 200.0, 90.0, 120.0

        success = core_engine.render_3d_preview_image(
            JSON_OUTPUT_PATH, PREVIEW_3D_PATH, wall_h, door_h, win_sill, win_h,
            wall_color=self.selected_wall_color, elev=self.current_elev, azim=self.current_azim, wireframe=self.current_wireframe
        )
        if success and os.path.exists(PREVIEW_3D_PATH):
            ctk_prev_img = self._load_ctk_image(PREVIEW_3D_PATH, size=(460, 320))
            if ctk_prev_img:
                self.preview_canvas.configure(image=ctk_prev_img, text="")
                self.log("Updated 3D viewport canvas.")
        else:
            self.log("Failed to render 3D viewport preview.")

    def _export_mesh(self):
        if not os.path.exists(JSON_OUTPUT_PATH):
            messagebox.showwarning("Warning", "No detection output found to export.")
            return

        export_path = filedialog.asksaveasfilename(
            title="Export 3D CAD Building Model",
            defaultextension=".obj",
            filetypes=[("Wavefront OBJ", "*.obj"), ("Stereolithography STL", "*.stl")]
        )
        if not export_path:
            return

        fmt = "obj" if export_path.endswith(".obj") else "stl"
        try:
            wall_h = float(self.entry_wall_h.get())
            door_h = float(self.entry_door_h.get())
            win_sill = float(self.entry_win_sill.get())
            win_h = float(self.entry_win_h.get())
        except ValueError:
            wall_h, door_h, win_sill, win_h = 250.0, 200.0, 90.0, 120.0

        success, msg = core_engine.export_3d_floorplan(JSON_OUTPUT_PATH, export_path, file_format=fmt, wall_h=wall_h, door_h=door_h, win_sill=win_sill, win_h=win_h)
        if success:
            self.log(msg)
            messagebox.showinfo("Export Success", msg)
        else:
            self.log(f"Export failed: {msg}")
            messagebox.showerror("Export Failed", msg)

    def _start_pipeline(self):
        if not self.selected_image_path:
            messagebox.showwarning("Warning", "Please select a 2D floorplan image first.")
            return

        if not ROBOFLOW_API_KEY:
            messagebox.showerror("Error", "Roboflow API key missing in .env file!")
            return

        self.btn_generate.configure(state="disabled")
        self._animate_progress(0.1, 200)
        self.lbl_status_dot.configure(text="● Processing...")
        self._pulse_status_dot()
        self._start_progress_pulse()
        self.lbl_pipeline_status.configure(text="Pipeline: Running RoboFlow AI Detection...", text_color=COLOR_TEXT_PRIMARY)

        threading.Thread(target=self._run_pipeline_thread, daemon=True).start()

    def _run_pipeline_thread(self):
        try:
            self.log("Starting pipeline execution thread...")
            from inference_sdk import InferenceHTTPClient

            self._animate_progress(0.25, 250)
            self.log("Invoking RoboFlow API for wall/door/window detection...")

            client = InferenceHTTPClient(
                api_url="https://serverless.roboflow.com",
                api_key=ROBOFLOW_API_KEY
            )
            result = client.infer(self.selected_image_path, model_id="cubicasa5k-2-qpmsa/3")

            preds = result.get("predictions", [])
            wall_count = sum(1 for p in preds if p.get("class") == "wall")
            self.log(f"RoboFlow detection completed. Extracted {len(preds)} predictions ({wall_count} wall segments).")
            self.lbl_file_details.configure(text=f"Detected {wall_count} walls, {len(preds)-wall_count} openings", text_color=COLOR_SUCCESS)

            self._animate_progress(0.50, 250)
            # Write output.json to all potential runtime candidate locations
            target_json_paths = {JSON_OUTPUT_PATH, os.path.join(BASE_DIR, "output.json"), os.path.join(os.path.dirname(RHINO_SCRIPT_PATH), "output.json"), os.path.join(os.getcwd(), "output.json")}
            for p in target_json_paths:
                try:
                    with open(p, "w") as json_file:
                        json.dump(result, json_file, indent=4)
                except Exception:
                    pass
            self.log(f"Saved detection output to '{JSON_OUTPUT_PATH}'")

            self._render_3d_preview()
            core_engine.generate_pbr_maps(self.selected_texture_key, PBR_MAPS_DIR)
            self.log("Generated 5 PBR Material Maps (Albedo, Normal, Roughness, AO, Height).")

            try:
                wall_h = float(self.entry_wall_h.get())
                door_h = float(self.entry_door_h.get())
                win_sill = float(self.entry_win_sill.get())
                win_h = float(self.entry_win_h.get())
                freq_scale = float(self.entry_freq.get())
                amp_scale = float(self.entry_amp.get())
            except ValueError:
                wall_h, door_h, win_sill, win_h = 250.0, 200.0, 90.0, 120.0
                freq_scale, amp_scale = 1.0, 1.0

            config_data = {
                "selected_texture": self.selected_texture_key,
                "wall_height": wall_h,
                "door_height": door_h,
                "window_sill_height": win_sill,
                "window_height": win_h,
                "frequency_scale": freq_scale,
                "amplitude_scale": amp_scale,
                "wall_color": list(self.selected_wall_color)
            }
            # Write texture_config.json to all potential runtime candidate locations
            target_cfg_paths = {TEXTURE_CONFIG_PATH, os.path.join(BASE_DIR, "texture_config.json"), os.path.join(os.path.dirname(RHINO_SCRIPT_PATH), "texture_config.json"), os.path.join(os.getcwd(), "texture_config.json")}
            for p in target_cfg_paths:
                try:
                    with open(p, "w") as f:
                        json.dump(config_data, f, indent=4)
                except Exception:
                    pass
            self.log(f"Saved config -> Wall: {wall_h}cm, Color: {self.selected_wall_color}, Freq: {freq_scale:.2f}x, Amp: {amp_scale:.2f}x")

            self._animate_progress(0.85, 250)

            if not os.path.exists(RHINO_EXE_PATH):
                raise FileNotFoundError(f"Rhino executable not found at: {RHINO_EXE_PATH}")

            self.log(f"Launching Rhino process: '{RHINO_EXE_PATH}'...")
            clean_script_path = os.path.abspath(RHINO_SCRIPT_PATH).replace('\\', '/')
            rhino_command = f'"{RHINO_EXE_PATH}" /nosplash /runscript="-_RunPythonScript ({clean_script_path})"'
            subprocess.Popen(rhino_command)

            self._animate_progress(1.0, 300)
            self._stop_progress_pulse()
            self._stop_status_dot_pulse()
            self._flash_status_dot(COLOR_SUCCESS, "● Ready", flash_color="#FFFFFF", flashes=2)
            self._show_generation_success_overlay()
            self.lbl_pipeline_status.configure(text=f"Pipeline: 3D CAD Model & '{self.selected_texture_key}' Launched in Rhino!", text_color=COLOR_SUCCESS)
            self.log("Pipeline execution finished successfully!")

            tex_obj = next((t for t in self.textures if t["key"] == self.selected_texture_key), None)
            title = tex_obj["title"] if tex_obj else self.selected_texture_key
            messagebox.showinfo("Rhino Launch Success", f"3D Floorplan & '{title}' Texture launched successfully in Rhino!")

        except Exception as e:
            self._animate_progress(0, 200)
            self._stop_progress_pulse()
            self._stop_status_dot_pulse()
            self._flash_status_dot("#EF4444", "● Error", flash_color="#FFAAAA", flashes=2)
            self.lbl_pipeline_status.configure(text=f"Pipeline Error: {e}", text_color="#EF4444")
            self.log(f"ERROR: {e}")
            messagebox.showerror("Execution Error", f"Generation Error:\n{e}")
        finally:
            self.btn_generate.configure(state="normal")

if __name__ == "__main__":
    app = TextureAutomatorApp()
    app.mainloop()