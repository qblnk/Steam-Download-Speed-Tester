from __future__ import annotations

import logging
import os
import queue
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

import customtkinter as ctk

import config
import disk_utils
import i18n
import speedtest
from disk_utils import DiskError
from servers import ServerStore

LOGGER = logging.getLogger(__name__)

BACKGROUND = "#171a21"
HEADER = "#10161f"
PANEL = "#1b2838"
PANEL_DEEP = "#101822"
PANEL_RAISED = "#223a4f"
BORDER = "#2a475e"
ACCENT = "#66c0f4"
ACCENT_HOVER = "#4ea8d8"
TEXT = "#c6d4df"
TEXT_MUTED = "#8f98a0"
TEXT_DARK = "#0b1622"
GREEN = "#a4d007"
GREEN_BG = "#1b3323"
RED = "#ff9b9b"
RED_BG = "#3a2026"
AMBER = "#e6c07b"

FONT_FAMILY = "Segoe UI" if os.name == "nt" else "Helvetica Neue"

RESULT_COLUMNS: tuple[str, ...] = ("place", "region", "speed", "latency", "host")
COLUMN_WIDTHS: dict[str, int] = {
    "place": 60,
    "region": 330,
    "speed": 240,
    "latency": 140,
    "host": 370,
}
LANGUAGE_BY_LABEL: dict[str, str] = {
    code.upper(): code for code in i18n.LANGUAGE_CODES
}

SCAN_DURATION_SEC = 2.0
SCAN_WORKERS = 8
SCAN_CHUNK_KB = 128
SCAN_RETRIES = 1
SCAN_MIN_FREE_MB = 512

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


def _default_target(settings: dict[str, Any]) -> Path:
    configured = str(settings.get("target_path") or "").strip()
    candidates = [
        Path(configured).expanduser() if configured else None,
        Path.home() / "Downloads",
        Path.home(),
    ]
    for candidate in candidates:
        if candidate is not None and candidate.is_dir():
            return candidate
    return Path.cwd()


class SteamSpeedTesterApp(ctk.CTk):

    def __init__(self, language: str | None = None) -> None:
        super().__init__(fg_color=BACKGROUND)
        self.settings = config.load_settings()
        self.language = i18n.set_language(
            language or self.settings.get("language") or i18n.DEFAULT_LANGUAGE
        )
        self.settings["language"] = self.language
        self.store = ServerStore()
        self._events: "queue.Queue[dict[str, Any]]" = queue.Queue()
        self._runner: speedtest.SpeedTestRunner | None = None
        self._results: dict[str, speedtest.TestResult] = {}
        self._running = False
        self._closing = False
        self._close_wait_started = 0.0
        self._completed = 0
        self._total = 0
        self._scan_started = 0.0
        self._last_progress_ui = 0.0
        self._best_region = ""
        self._active_speeds: dict[str, float] = {}
        self._peak_aggregate_mbps = 0.0
        self._disks: list[disk_utils.DiskInfo] = []
        self._disk_choices: dict[str, Path] = {}
        self._target_path = _default_target(self.settings)

        self.title(config.APP_NAME)
        try:
            self.iconbitmap(str(config.RESOURCE_DIR / "assets" / "icon.ico"))
        except (tk.TclError, OSError):
            pass
        self.minsize(1120, 780)
        self._configure_tree_style()
        self._build_ui()
        self._refresh_disks(select_path=self._target_path)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.report_callback_exception = self._report_callback_exception
        self.after(120, self._poll_events)
        self._apply_geometry()


    def _font(self, size: int = 12, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)

    def _configure_tree_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            LOGGER.debug("clam theme unavailable; using platform default")
        style.configure(
            "Steam.Treeview",
            background=PANEL_DEEP,
            fieldbackground=PANEL_DEEP,
            foreground=TEXT,
            borderwidth=0,
            relief="flat",
            rowheight=36,
            font=(FONT_FAMILY, 11),
        )
        style.configure(
            "Steam.Treeview.Heading",
            background=PANEL_RAISED,
            foreground=TEXT,
            relief="flat",
            borderwidth=0,
            padding=(10, 9),
            font=(FONT_FAMILY, 11, "bold"),
        )
        style.map(
            "Steam.Treeview",
            background=[("selected", BORDER)],
            foreground=[("selected", "#ffffff")],
        )
        style.map(
            "Steam.Treeview.Heading",
            background=[("active", BORDER)],
        )
        style.layout(
            "Steam.Treeview",
            [("Steam.Treeview.treearea", {"sticky": "nswe"})],
        )


    def _card(self, parent: Any) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            parent,
            fg_color=PANEL,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )

    def _section_title(self, parent: Any, text: str) -> ctk.CTkLabel:
        return ctk.CTkLabel(
            parent,
            text=text.upper(),
            font=self._font(11, "bold"),
            text_color=ACCENT,
            anchor="w",
        )

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_header()

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=1, column=0, sticky="nsew", padx=24, pady=(18, 20))
        content.columnconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        top = ctk.CTkFrame(content, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        top.columnconfigure(0, weight=3)
        top.columnconfigure(1, weight=2)

        disk_card = self._card(top)
        disk_card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._build_disk_card(disk_card)

        action_card = self._card(top)
        action_card.grid(row=0, column=1, sticky="nsew")
        self._build_action_card(action_card)

        self._build_results_card(content)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color=HEADER, corner_radius=0, height=104)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)

        self.language_menu = ctk.CTkOptionMenu(
            header,
            values=[code.upper() for code in i18n.LANGUAGE_CODES],
            width=70,
            height=30,
            corner_radius=6,
            fg_color=PANEL_RAISED,
            button_color=PANEL_RAISED,
            button_hover_color=BORDER,
            dropdown_fg_color=PANEL,
            dropdown_hover_color=PANEL_RAISED,
            dropdown_text_color=TEXT,
            text_color=TEXT,
            font=self._font(11, "bold"),
            dropdown_font=self._font(11),
            command=self._on_language_selected,
        )
        self.language_menu.place(x=20, y=18)
        self.language_menu.set(self.language.upper())

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.place(x=106, y=10)
        ctk.CTkLabel(
            title_box,
            text="Steam Download Speed Tester",
            font=self._font(26, "bold"),
            text_color=TEXT,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text=i18n.t("app.subtitle"),
            font=self._font(10, "bold"),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))

        regions = len(self.store.region_names())
        servers = len(self.store.enabled_servers())
        ctk.CTkLabel(
            header,
            text=i18n.t("header.stats", regions=regions, servers=servers),
            font=self._font(12),
            text_color=TEXT_MUTED,
            anchor="center",
        ).place(relx=0.5, y=22, anchor="n")

    def _on_language_selected(self, label: str) -> None:
        code = LANGUAGE_BY_LABEL.get(label.upper())
        if not code or code == self.language:
            return
        if self._running:
            self.language_menu.set(self.language.upper())
            return
        self._apply_language(code)

    def _apply_language(self, code: str) -> None:
        self.language = i18n.set_language(code)
        self.settings["language"] = self.language
        had_results = bool(self._results)
        self._save_settings()
        for child in list(self.winfo_children()):
            child.destroy()
        self._configure_tree_style()
        self._build_ui()
        self._refresh_disks(select_path=self._target_path)
        if had_results:
            self._render_summary()
        else:
            self.aggregate_var.set(i18n.t("test.aggregate_idle"))

    def _build_disk_card(self, card: ctk.CTkFrame) -> None:
        card.columnconfigure(0, weight=1)

        self._section_title(card, i18n.t("disk.section")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=22, pady=(18, 8)
        )
        ctk.CTkLabel(
            card,
            text=i18n.t("disk.subtitle"),
            font=self._font(12),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, columnspan=3, sticky="w", padx=22)

        self.disk_var = tk.StringVar()
        self.disk_combo = ctk.CTkComboBox(
            card,
            variable=self.disk_var,
            values=[""],
            state="readonly",
            height=38,
            corner_radius=6,
            fg_color=PANEL_DEEP,
            border_width=1,
            border_color=BORDER,
            button_color=BORDER,
            button_hover_color=ACCENT,
            dropdown_fg_color=PANEL,
            dropdown_hover_color=PANEL_RAISED,
            dropdown_text_color=TEXT,
            text_color=TEXT,
            font=self._font(12),
            command=self._on_disk_selected,
        )
        self.disk_combo.grid(row=2, column=0, sticky="ew", padx=(22, 10), pady=(8, 0))

        self.browse_button = ctk.CTkButton(
            card,
            text=i18n.t("disk.browse"),
            width=92,
            height=38,
            corner_radius=6,
            fg_color=PANEL_RAISED,
            hover_color=BORDER,
            text_color=TEXT,
            font=self._font(12),
            command=self._browse_target,
        )
        self.browse_button.grid(row=2, column=1, padx=(0, 8), pady=(8, 0))

        self.refresh_disks_button = ctk.CTkButton(
            card,
            text=i18n.t("disk.refresh"),
            width=96,
            height=38,
            corner_radius=6,
            fg_color="transparent",
            hover_color=PANEL_RAISED,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_MUTED,
            font=self._font(12),
            command=self._on_refresh_disks,
        )
        self.refresh_disks_button.grid(row=2, column=2, padx=(0, 22), pady=(8, 0))

        self.disk_free_var = tk.StringVar(value="")
        ctk.CTkLabel(
            card,
            textvariable=self.disk_free_var,
            font=self._font(24, "bold"),
            text_color=TEXT,
            anchor="w",
        ).grid(row=3, column=0, columnspan=3, sticky="w", padx=22, pady=(18, 0))

        self.disk_usage = ctk.CTkProgressBar(
            card,
            height=8,
            corner_radius=4,
            fg_color=BORDER,
            progress_color=ACCENT,
        )
        self.disk_usage.grid(
            row=4, column=0, columnspan=3, sticky="ew", padx=22, pady=(10, 0)
        )
        self.disk_usage.set(0)

        self.disk_detail_var = tk.StringVar(value="")
        ctk.CTkLabel(
            card,
            textvariable=self.disk_detail_var,
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=640,
        ).grid(row=5, column=0, columnspan=3, sticky="w", padx=22, pady=(7, 0))

        safety = ctk.CTkFrame(card, fg_color=PANEL_DEEP, corner_radius=8)
        safety.grid(row=6, column=0, columnspan=3, sticky="ew", padx=22, pady=(12, 18))
        ctk.CTkLabel(
            safety,
            text=i18n.t("disk.safety1"),
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(
            safety,
            text=i18n.t("disk.safety2"),
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", padx=14, pady=(4, 10))

    def _build_action_card(self, card: ctk.CTkFrame) -> None:
        card.columnconfigure(0, weight=1)

        self._section_title(card, i18n.t("test.section")).grid(
            row=0, column=0, sticky="w", padx=22, pady=(18, 8)
        )
        ctk.CTkLabel(
            card,
            text=i18n.t("test.subtitle"),
            font=self._font(12),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=400,
        ).grid(row=1, column=0, sticky="w", padx=22)

        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=2, column=0, sticky="ew", padx=22, pady=(18, 0))
        buttons.columnconfigure(0, weight=1)

        self.start_button = ctk.CTkButton(
            buttons,
            text=i18n.t("test.start"),
            height=58,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=TEXT_DARK,
            font=self._font(15, "bold"),
            command=self._start_scan,
        )
        self.start_button.grid(row=0, column=0, sticky="ew")

        self.stop_button = ctk.CTkButton(
            buttons,
            text=i18n.t("test.stop"),
            width=120,
            height=58,
            corner_radius=8,
            fg_color=PANEL_RAISED,
            hover_color=BORDER,
            text_color=TEXT,
            font=self._font(12),
            state="disabled",
            command=self._stop_scan,
        )
        self.stop_button.grid(row=0, column=1, padx=(10, 0))

        self.progress = ctk.CTkProgressBar(
            card,
            height=10,
            corner_radius=5,
            fg_color=BORDER,
            progress_color=ACCENT,
        )
        self.progress.grid(row=3, column=0, sticky="ew", padx=22, pady=(20, 0))
        self.progress.set(0)

        self.status_var = tk.StringVar(value=i18n.t("test.ready"))
        ctk.CTkLabel(
            card,
            textvariable=self.status_var,
            font=self._font(13, "bold"),
            text_color=TEXT,
            anchor="w",
        ).grid(row=4, column=0, sticky="w", padx=22, pady=(10, 0))

        self.current_var = tk.StringVar(value="")
        ctk.CTkLabel(
            card,
            textvariable=self.current_var,
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=460,
        ).grid(row=5, column=0, sticky="w", padx=22, pady=(4, 0))

        self.eta_var = tk.StringVar(value="")
        ctk.CTkLabel(
            card,
            textvariable=self.eta_var,
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=6, column=0, sticky="w", padx=22, pady=(4, 0))

        self.aggregate_var = tk.StringVar(value=i18n.t("test.aggregate_idle"))
        ctk.CTkLabel(
            card,
            textvariable=self.aggregate_var,
            font=self._font(11),
            text_color=ACCENT,
            anchor="w",
        ).grid(row=7, column=0, sticky="w", padx=22, pady=(4, 18))

    def _build_results_card(self, content: ctk.CTkFrame) -> None:
        card = self._card(content)
        card.grid(row=1, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 10))
        header.columnconfigure(0, weight=1)
        self._section_title(header, i18n.t("results.section")).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkLabel(
            header,
            text=i18n.t("results.subtitle"),
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="e",
        ).grid(row=0, column=1, sticky="e")

        rec = ctk.CTkFrame(card, fg_color=PANEL_DEEP, corner_radius=10)
        rec.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))
        rec.columnconfigure(0, weight=1)

        left = ctk.CTkFrame(rec, fg_color="transparent")
        left.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        left.columnconfigure(0, weight=1)

        self.region_big_var = tk.StringVar(value=i18n.t("results.not_started"))
        self.region_big_label = ctk.CTkLabel(
            left,
            textvariable=self.region_big_var,
            font=self._font(30, "bold"),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self.region_big_label.grid(row=0, column=0, sticky="w")

        self.recommend_hint_var = tk.StringVar(
            value=i18n.t("results.hint")
        )
        ctk.CTkLabel(
            left,
            textvariable=self.recommend_hint_var,
            font=self._font(12),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=820,
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.best_server_var = tk.StringVar(
            value=i18n.t(
                "results.planned",
                regions=len(self.store.region_names()),
                servers=len(self.store.enabled_servers()),
            )
        )
        ctk.CTkLabel(
            left,
            textvariable=self.best_server_var,
            font=self._font(12),
            text_color=TEXT,
            anchor="w",
            justify="left",
            wraplength=820,
        ).grid(row=2, column=0, sticky="w", pady=(9, 0))

        self.copy_region_button = ctk.CTkButton(
            rec,
            text=i18n.t("results.copy"),
            width=180,
            height=42,
            corner_radius=7,
            fg_color=PANEL_RAISED,
            hover_color=BORDER,
            text_color=TEXT,
            font=self._font(12, "bold"),
            state="disabled",
            command=self._copy_region,
        )
        self.copy_region_button.grid(row=0, column=1, sticky="e", padx=(14, 20))

        table_wrap = ctk.CTkFrame(card, fg_color=PANEL_DEEP, corner_radius=8)
        table_wrap.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 10))
        table_wrap.columnconfigure(0, weight=1)
        table_wrap.rowconfigure(0, weight=1)

        self.results_tree = ttk.Treeview(
            table_wrap,
            columns=RESULT_COLUMNS,
            show="headings",
            selectmode="browse",
            style="Steam.Treeview",
        )
        column_titles = {
            "place": i18n.t("col.place"),
            "region": i18n.t("col.region"),
            "speed": i18n.t("col.speed"),
            "latency": i18n.t("col.latency"),
            "host": i18n.t("col.host"),
        }
        for column in RESULT_COLUMNS:
            self.results_tree.heading(column, text=column_titles[column])
            self.results_tree.column(
                column,
                width=COLUMN_WIDTHS[column],
                minwidth=70,
                stretch=column in {"region", "host"},
                anchor="center" if column in {"place", "speed", "latency"} else "w",
            )
        self.results_tree.tag_configure("even", background="#121b26")
        self.results_tree.tag_configure("odd", background=PANEL_DEEP)
        self.results_tree.tag_configure(
            "best", background=GREEN_BG, foreground=GREEN
        )
        self.results_tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)

        scroll = ctk.CTkScrollbar(
            table_wrap,
            orientation="vertical",
            command=self.results_tree.yview,
            width=14,
            corner_radius=7,
            fg_color=PANEL_DEEP,
            button_color=BORDER,
            button_hover_color=ACCENT,
        )
        scroll.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=10)
        self.results_tree.configure(yscrollcommand=scroll.set)

        ctk.CTkLabel(
            card,
            text=i18n.t("results.footer"),
            font=self._font(11),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=1180,
        ).grid(row=3, column=0, sticky="w", padx=22, pady=(0, 18))

    def _apply_geometry(self) -> None:
        geometry = str(self.settings.get("window_geometry") or "").strip()
        if geometry:
            try:
                self.geometry(geometry)
                self.update_idletasks()
                if self.winfo_width() < 1080 or self.winfo_height() < 760:
                    raise tk.TclError("saved geometry too small")
                return
            except tk.TclError:
                pass
        width, height = 1280, 900
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        width = min(width, max(1120, int(screen_w / 1.2) - 80))
        height = min(height, max(780, int(screen_h / 1.2) - 90))
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")


    def _refresh_disks(self, select_path: Path | None = None) -> None:
        target = Path(select_path) if select_path is not None else self._target_path
        try:
            self._disks = disk_utils.get_disks()
        except Exception as exc:
            LOGGER.exception("Disk enumeration failed")
            self._disks = []
            self.disk_detail_var.set(i18n.t("disk.list_error", error=exc))
        choices: dict[str, Path] = {}
        target_display = ""
        resolved_target = target.expanduser()
        try:
            resolved_target = resolved_target.resolve(strict=False)
        except OSError:
            pass
        for disk in self._disks:
            label = disk_utils.format_disk_label(disk)
            choices[label] = disk.path
            try:
                if disk.path.resolve(strict=False) == resolved_target:
                    target_display = label
            except OSError:
                pass
        if target_display == "" and resolved_target.exists():
            try:
                info = disk_utils.disk_info_for_path(resolved_target)
                label = i18n.t(
                    "disk.folder_free",
                    path=resolved_target,
                    free=disk_utils.format_bytes(info.free_bytes),
                )
                choices[label] = resolved_target
                target_display = label
            except DiskError:
                target_display = f"📁 {resolved_target}"
                choices[target_display] = resolved_target
        if not target_display:
            if self._disks:
                first = self._disks[0]
                target_display = disk_utils.format_disk_label(first)
                target = first.path
            else:
                target_display = str(resolved_target)
                choices[target_display] = resolved_target
        self._disk_choices = choices
        self.disk_combo.configure(values=list(choices.keys()))
        self.disk_var.set(target_display)
        self._target_path = target
        self._update_disk_info()

    def _on_refresh_disks(self) -> None:
        if self._running:
            return
        self._refresh_disks(select_path=self._target_path)

    def _on_disk_selected(self, _value: str) -> None:
        path = self._disk_choices.get(self.disk_var.get())
        if path is None:
            return
        self._target_path = path
        self._update_disk_info()

    def _browse_target(self) -> None:
        if self._running:
            return
        initial = self._target_path if self._target_path.exists() else Path.home()
        selected = filedialog.askdirectory(
            parent=self,
            title=i18n.t("dialog.choose_folder"),
            initialdir=str(initial),
            mustexist=True,
        )
        if not selected:
            return
        path = Path(selected)
        try:
            disk_utils.validate_target(path, SCAN_MIN_FREE_MB)
        except DiskError as exc:
            messagebox.showerror(
                i18n.t("disk.unavailable"), str(exc), parent=self
            )
            return
        self._target_path = path
        self._refresh_disks(select_path=path)

    def _update_disk_info(self) -> None:
        try:
            info = disk_utils.disk_info_for_path(self._target_path)
            used_ratio = 0.0
            if info.total_bytes > 0:
                used_ratio = 1.0 - (info.free_bytes / info.total_bytes)
            self.disk_free_var.set(
                i18n.t("disk.free", free=disk_utils.format_bytes(info.free_bytes))
            )
            self.disk_detail_var.set(
                i18n.t("disk.detail", total=disk_utils.format_bytes(info.total_bytes))
            )
            self.disk_usage.set(min(1.0, max(0.0, used_ratio)))
        except DiskError as exc:
            self.disk_free_var.set(i18n.t("disk.unavailable"))
            self.disk_detail_var.set(str(exc))
            self.disk_usage.set(0)


    def _scan_settings(self) -> speedtest.TestSettings:
        return speedtest.TestSettings(
            duration_sec=SCAN_DURATION_SEC,
            repeats=1,
            connect_timeout=6.0,
            read_timeout=10.0,
            chunk_size=SCAN_CHUNK_KB * 1024,
            write_to_disk=True,
            repeat_until_duration=True,
            retries=SCAN_RETRIES,
            retry_backoff_sec=0.5,
            parallel=True,
            parallel_workers=SCAN_WORKERS,
            min_free_mb=SCAN_MIN_FREE_MB,
            verify_ssl=True,
            download_region=i18n.t("test.all_regions"),
        )

    def _set_running(self, running: bool) -> None:
        self._running = running
        self.start_button.configure(
            state="disabled" if running else "normal",
            text=i18n.t("test.starting") if running else i18n.t("test.start"),
        )
        self.stop_button.configure(state="normal" if running else "disabled")
        self.disk_combo.configure(state="disabled" if running else "readonly")
        self.browse_button.configure(state="disabled" if running else "normal")
        self.refresh_disks_button.configure(
            state="disabled" if running else "normal"
        )
        self.language_menu.configure(state="disabled" if running else "normal")

    def _start_scan(self) -> None:
        if self._running:
            return
        servers = self.store.enabled_servers()
        if not servers:
            messagebox.showerror(
                i18n.t("test.no_servers_title"),
                i18n.t("test.no_servers_text"),
                parent=self,
            )
            return
        try:
            disk_utils.validate_target(self._target_path, SCAN_MIN_FREE_MB)
        except DiskError as exc:
            messagebox.showerror(
                i18n.t("test.disk_unavailable_title"),
                i18n.t("test.disk_unavailable_text", error=exc),
                parent=self,
            )
            return

        settings = self._scan_settings()
        self._results = speedtest.build_waiting_results(servers, settings)
        self._total = len(servers)
        self._completed = 0
        self._scan_started = time.monotonic()
        self._last_progress_ui = 0.0
        self._best_region = ""
        self._active_speeds.clear()
        self._peak_aggregate_mbps = 0.0
        self.aggregate_var.set(i18n.t("test.aggregate_zero"))
        self.progress.set(0)
        self.status_var.set(i18n.t("test.status_starting"))
        self.current_var.set(i18n.t("test.preparing"))
        self.eta_var.set("")
        self._reset_results_view()
        self._set_running(True)
        self.copy_region_button.configure(state="disabled")
        try:
            self._runner = speedtest.SpeedTestRunner(
                servers, settings, self._target_path, self._events
            )
            self._runner.start()
        except Exception as exc:
            LOGGER.exception("Could not start speed scan")
            self._set_running(False)
            messagebox.showerror(i18n.t("test.start_error_title"), str(exc), parent=self)

    def _stop_scan(self) -> None:
        if not self._running or self._runner is None:
            return
        self.status_var.set(i18n.t("test.stopping"))
        self.current_var.set(i18n.t("test.stopping_detail"))
        self.stop_button.configure(state="disabled")
        self._runner.stop()


    def _poll_events(self) -> None:
        if self._closing and not self.winfo_exists():
            return
        processed = 0
        try:
            while processed < 500:
                event = self._events.get_nowait()
                processed += 1
                self._handle_event(event)
        except queue.Empty:
            pass
        except Exception:
            LOGGER.exception("UI event processing failed")
        if not self._closing:
            self.after(120, self._poll_events)

    def _handle_event(self, event: dict[str, Any]) -> None:
        event_type = event.get("type")
        if event_type == "test_started":
            total = int(event.get("total", 0))
            if total:
                self._total = total
            self.status_var.set(
                i18n.t("test.testing_zero", total=self._total)
            )
        elif event_type == "server_started":
            server_id = str(event.get("server_id", ""))
            result = self._results.get(server_id)
            if result is not None:
                self.current_var.set(
                    i18n.t(
                        "test.region",
                        region=i18n.region(result.region) or "—",
                        host=result.host,
                    )
                )
        elif event_type == "server_progress":
            now = time.monotonic()
            if now - self._last_progress_ui < 0.25:
                return
            self._last_progress_ui = now
            server_id = str(event.get("server_id", ""))
            result = self._results.get(server_id)
            if result is None:
                return
            speed = float(event.get("speed_mb_s", 0.0))
            self._active_speeds[server_id] = speed
            self._update_aggregate()
            self.current_var.set(
                i18n.t(
                    "test.region_speed",
                    region=i18n.region(result.region) or "—",
                    host=result.host,
                    speed=f"{speed * 8:.0f}",
                )
            )
        elif event_type == "server_finished":
            payload = event.get("result")
            if not isinstance(payload, dict):
                return
            try:
                result = speedtest.TestResult(**payload)
            except TypeError:
                LOGGER.exception("Invalid result payload: %r", payload)
                return
            self._results[result.server_id] = result
            self._active_speeds.pop(result.server_id, None)
            self._update_aggregate()
            self._completed += 1
            self.progress.set(min(1.0, self._completed / max(self._total, 1)))
            self.status_var.set(
                i18n.t(
                    "test.testing",
                    done=min(self._completed, self._total),
                    total=self._total,
                )
            )
            self._update_eta()
        elif event_type == "runner_error":
            message = str(event.get("message", i18n.t("test.unknown_error")))
            LOGGER.error("Runner error: %s", message)
            self.status_var.set(i18n.t("test.status_error"))
            self.current_var.set(message)
        elif event_type == "all_finished":
            self._finish_scan(
                bool(event.get("cancelled", False)),
                int(event.get("completed", 0)),
                int(event.get("total", 0)),
            )

    def _update_aggregate(self) -> None:
        total = sum(self._active_speeds.values()) * 8
        if total > self._peak_aggregate_mbps:
            self._peak_aggregate_mbps = total
        self.aggregate_var.set(
            i18n.t(
                "test.aggregate_live",
                value=f"{total:.0f}",
                peak=f"{self._peak_aggregate_mbps:.0f}",
            )
        )

    def _update_eta(self) -> None:
        elapsed = time.monotonic() - self._scan_started
        if self._completed <= 0 or elapsed <= 0:
            return
        remaining = (self._total - self._completed) * (elapsed / self._completed)
        if remaining >= 60:
            text = i18n.t(
                "test.eta_min",
                minutes=int(remaining // 60),
                seconds=int(remaining % 60),
            )
        else:
            text = i18n.t("test.eta_sec", seconds=max(1, int(remaining)))
        self.eta_var.set(text)

    def _finish_scan(self, cancelled: bool, completed: int, total: int) -> None:
        if self._closing:
            self._finish_closing()
            return
        self._running = False
        self._set_running(False)
        self._total = total or self._total
        self._completed = completed
        if cancelled:
            self.progress.set(min(1.0, completed / max(self._total, 1)))
            self.status_var.set(
                i18n.t(
                    "test.cancelled", done=completed, total=self._total
                )
            )
            self.eta_var.set(i18n.t("test.cancelled_hint"))
        elif completed < self._total:
            self.progress.set(min(1.0, completed / max(self._total, 1)))
            self.status_var.set(
                i18n.t("test.partial", done=completed, total=self._total)
            )
            self.eta_var.set("")
        else:
            self.progress.set(1.0)
            self.status_var.set(
                i18n.t("test.done", done=completed, total=self._total)
            )
            self.eta_var.set(i18n.t("test.done_hint"))
        self._active_speeds.clear()
        if self._peak_aggregate_mbps > 0:
            self.aggregate_var.set(
                i18n.t(
                    "test.aggregate_peak",
                    value=f"{self._peak_aggregate_mbps:.0f}",
                )
            )
        else:
            self.aggregate_var.set(i18n.t("test.aggregate_idle"))
        self.current_var.set("")
        self._render_summary()


    @staticmethod
    def _region_summaries(
        results: dict[str, speedtest.TestResult]
    ) -> list[dict[str, Any]]:
        groups: dict[str, list[speedtest.TestResult]] = {}
        for result in results.values():
            if result.is_successful:
                groups.setdefault(result.region or "Global CDN", []).append(result)

        summaries: list[dict[str, Any]] = []
        for region, region_results in groups.items():
            ordered = sorted(
                region_results,
                key=lambda item: (
                    item.speed_mb_s,
                    -(item.latency_ms if item.latency_ms is not None else 1e9),
                ),
                reverse=True,
            )
            best = ordered[0]
            summaries.append(
                {
                    "region": region,
                    "best": best,
                    "speed": best.speed_mb_s,
                    "latency": best.latency_ms,
                }
            )
        summaries.sort(
            key=lambda item: (
                item["speed"],
                -(item["latency"] if item["latency"] is not None else 1e9),
            ),
            reverse=True,
        )
        return summaries

    def _reset_results_view(self) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.region_big_var.set(i18n.t("results.testing"))
        self.region_big_label.configure(text_color=ACCENT)
        self.recommend_hint_var.set(i18n.t("results.testing_hint"))
        self.best_server_var.set(i18n.t("results.after"))
        self.copy_region_button.configure(state="disabled")

    def _render_summary(self) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        summaries = self._region_summaries(self._results)
        if not summaries:
            self.region_big_var.set(i18n.t("results.no_success"))
            self.region_big_label.configure(text_color=RED)
            self.recommend_hint_var.set(i18n.t("results.check_connection"))
            self.best_server_var.set(i18n.t("results.no_data"))
            self.copy_region_button.configure(state="disabled")
            return

        for index, summary in enumerate(summaries):
            best: speedtest.TestResult = summary["best"]
            latency = (
                f"{summary['latency']:.0f}"
                if summary["latency"] is not None
                else "—"
            )
            tags = ["best"] if index == 0 else ["even" if index % 2 == 0 else "odd"]
            self.results_tree.insert(
                "",
                "end",
                values=(
                    str(index + 1),
                    i18n.region(summary["region"]),
                    f"{summary['speed'] * 8:.1f}",
                    latency,
                    best.host,
                ),
                tags=tuple(tags),
            )

        top = summaries[0]
        best = top["best"]
        self._best_region = str(top["region"])
        region_text = i18n.region(self._best_region)
        self.region_big_var.set(region_text)
        self.region_big_label.configure(text_color=GREEN)
        self.recommend_hint_var.set(
            i18n.t("results.steam_path", region=region_text)
        )
        latency_text = (
            i18n.t("results.ping", latency=f"{best.latency_ms:.0f}")
            if best.latency_ms is not None
            else ""
        )
        self.best_server_var.set(
            i18n.t(
                "results.best_cdn",
                host=best.host,
                speed=f"{best.speed_mb_s * 8:.1f}",
            )
            + latency_text
        )
        self.copy_region_button.configure(state="normal")
        self.status_var.set(
            i18n.t(
                "results.best_region",
                region=region_text,
                speed=f"{best.speed_mb_s * 8:.1f}",
            )
        )

    def _copy_region(self) -> None:
        if not self._best_region:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(i18n.region(self._best_region))
            self.update_idletasks()
        except tk.TclError as exc:
            messagebox.showerror(i18n.t("test.clipboard_title"), str(exc), parent=self)
            return
        self.status_var.set(
            i18n.t("test.region_copied", region=i18n.region(self._best_region))
        )


    def _save_settings(self) -> None:
        values = dict(self.settings)
        values.update(
            {
                "target_path": str(self._target_path),
                "window_geometry": self.geometry(),
            }
        )
        try:
            config.save_settings(values)
            self.settings = values
        except OSError as exc:
            LOGGER.warning("Could not save settings: %s", exc)

    def _on_close(self) -> None:
        if self._closing:
            return
        if self._running and self._runner is not None:
            if not messagebox.askyesno(
                i18n.t("close.running_title"),
                i18n.t("close.running_text"),
                parent=self,
            ):
                return
            self._closing = True
            self._close_wait_started = time.monotonic()
            self.status_var.set(i18n.t("close.stopping"))
            self._runner.stop()
            self.protocol("WM_DELETE_WINDOW", lambda: None)
            self.after(150, self._wait_for_runner_shutdown)
            return
        self._save_settings()
        self.destroy()

    def _wait_for_runner_shutdown(self) -> None:
        if self._runner is not None and self._runner.is_running:
            if time.monotonic() - self._close_wait_started < 20.0:
                self.after(150, self._wait_for_runner_shutdown)
                return
            LOGGER.warning("Runner did not stop within 20 seconds; forcing exit")
        self._finish_closing()

    def _finish_closing(self) -> None:
        if not self.winfo_exists():
            return
        self._save_settings()
        self.destroy()

    def _report_callback_exception(
        self, exc_type: type[BaseException], exc_value: BaseException, exc_tb: Any
    ) -> None:
        LOGGER.critical(
            "Unhandled Tk callback error", exc_info=(exc_type, exc_value, exc_tb)
        )
        try:
            messagebox.showerror(
                i18n.t("error.internal_title"),
                i18n.t(
                    "error.internal_text",
                    type=exc_type.__name__,
                    value=exc_value,
                    log=config.LOG_FILE,
                ),
                parent=self,
            )
        except tk.TclError:
            pass
