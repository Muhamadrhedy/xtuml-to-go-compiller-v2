"""Polished Tkinter GUI for the xtUML to Go compiler.

Theme: Deep Navy #0C2C55, Teal #296374, Soft Cyan #629FAF, Warm Ivory #EDEEDC.
"""
import os
import json
import tkinter as tk
from tkinter import ttk, filedialog
from .compiler import compile_source, CompileError
from .parser import parse
from .visualizer import build_scene, draw_scene, export_scene, behavioral_action_offset

# Color Hunt palette
NAVY = "#0C2C55"
TEAL = "#296374"
CYAN = "#629FAF"
IVORY = "#EDEEDC"
WHITE = "#FFFFFF"
INK = "#17283D"
MUTED = "#607487"
BORDER = "#D5DFDF"
EDITOR = "#101B2B"
EDITOR_FG = "#E7EEF5"
SUCCESS = "#296374"
ERROR = "#9E3D42"
WARNING = "#8A6B2E"

SAMPLE = r"""@startuml
class Student {
    +name: String
    +nim: String
    -age: Integer
    +IsAdult(): Boolean
    +ChangeName(newName: String): String
}

class Order {
    +id: String
    +total: Float
}

state_machine OrderLifecycle for Order {
    initial Pending
    state Pending
    state Paid
    state Cancelled
    transition Pending on Pay -> Paid action MarkPaid
    transition Pending on Cancel -> Cancelled
}
@enduml
"""


class AppDialog(tk.Toplevel):
    """A themed modal dialog used instead of native messagebox popups."""
    def __init__(self, parent, title, message, kind="info", detail=None):
        super().__init__(parent)
        self.parent = parent
        self.kind = kind
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.configure(bg=IVORY)
        self.result = False

        accent = {"success": TEAL, "error": ERROR, "warning": WARNING, "info": NAVY}.get(kind, NAVY)
        symbol = {"success": "✓", "error": "!", "warning": "!", "info": "i"}.get(kind, "i")

        outer = tk.Frame(self, bg=IVORY, padx=0, pady=0)
        outer.pack(fill="both", expand=True)
        top = tk.Frame(outer, bg=accent, height=8)
        top.pack(fill="x")
        top.pack_propagate(False)

        body = tk.Frame(outer, bg=IVORY, padx=24, pady=20)
        body.pack(fill="both", expand=True)
        headline = tk.Frame(body, bg=IVORY)
        headline.pack(fill="x")
        icon = tk.Label(headline, text=symbol, bg=accent, fg=WHITE,
                        font=("Segoe UI", 17, "bold"), width=2, height=1,
                        padx=3, pady=3)
        icon.pack(side="left", anchor="n", padx=(0, 12))
        title_label = tk.Label(headline, text=title, bg=IVORY, fg=NAVY,
                               font=("Segoe UI", 13, "bold"), anchor="w")
        title_label.pack(side="left", fill="x", expand=True, pady=(4, 0))
        msg = tk.Label(body, text=message, bg=IVORY, fg=INK,
                       font=("Segoe UI", 10), justify="left", anchor="w",
                       wraplength=440)
        msg.pack(fill="x", pady=(16, 8))

        if detail:
            detail_box = tk.Frame(body, bg="#F7F7EC", highlightbackground=BORDER,
                                  highlightthickness=1, padx=10, pady=8)
            detail_box.pack(fill="x", pady=(2, 8))
            tk.Label(detail_box, text=detail, bg="#F7F7EC", fg=ERROR if kind == "error" else MUTED,
                     font=("Consolas", 9), justify="left", anchor="w",
                     wraplength=430).pack(fill="x")

        actions = tk.Frame(body, bg=IVORY)
        actions.pack(fill="x", pady=(14, 0))
        button = tk.Button(actions, text="Mengerti", command=self._close,
                           bg=accent, fg=WHITE, activebackground=TEAL,
                           activeforeground=WHITE, relief="flat", bd=0,
                           font=("Segoe UI", 10, "bold"), padx=20, pady=8,
                           cursor="hand2")
        button.pack(side="right")
        self.bind("<Return>", lambda _event: self._close())
        self.bind("<Escape>", lambda _event: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.update_idletasks()
        width = max(390, self.winfo_reqwidth())
        height = self.winfo_reqheight()
        px = parent.winfo_rootx() + max(0, (parent.winfo_width() - width) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{px}+{py}")
        self.grab_set()
        self.focus_force()

    def _close(self):
        self.result = True
        self.destroy()


class CompilerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("xtUML → Go Compiler")
        self.geometry("1380x850")
        self.minsize(1040, 680)
        self.configure(bg=IVORY)
        self._configure_styles()
        self._build()
        self.source.insert("1.0", SAMPLE)
        self._set_log("Ready. Load a model or edit the example, then select Compile.", "info")

    def _configure_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=IVORY)
        style.configure("Panel.TFrame", background=WHITE)
        style.configure("TLabel", background=IVORY, foreground=INK, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=IVORY, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("PanelTitle.TLabel", background=WHITE, foreground=NAVY,
                        font=("Segoe UI", 10, "bold"))
        style.configure("TEntry", padding=(8, 6), fieldbackground=WHITE,
                        foreground=INK, font=("Segoe UI", 10))
        style.configure("TButton", padding=(12, 8), font=("Segoe UI", 10),
                        background=WHITE, foreground=NAVY, bordercolor=BORDER)
        style.map("TButton", background=[("active", "#DCE8E8"), ("pressed", "#C8DCDD")],
                  foreground=[("disabled", "#9AA8B2")])
        style.configure("Primary.TButton", padding=(14, 8), font=("Segoe UI", 10, "bold"),
                        background=TEAL, foreground=WHITE, bordercolor=TEAL)
        style.map("Primary.TButton", background=[("active", NAVY), ("pressed", NAVY)],
                  foreground=[("active", WHITE), ("pressed", WHITE)])
        style.configure("TSeparator", background=BORDER)

    def _build(self):
        # Brand header
        header = tk.Frame(self, bg=NAVY, padx=24, pady=18)
        header.pack(fill="x")
        title_row = tk.Frame(header, bg=NAVY)
        title_row.pack(fill="x")
        tk.Label(title_row, text="xtUML", bg=NAVY, fg=WHITE,
                 font=("Segoe UI", 22, "bold")).pack(side="left")
        tk.Label(title_row, text="  →  Go Compiler", bg=NAVY, fg="#B9D8E0",
                 font=("Segoe UI", 22, "bold")).pack(side="left")
        tk.Label(header, text="MODEL PARSER   •   SEMANTIC ANALYSIS   •   GO CODE GENERATION",
                 bg=NAVY, fg="#D1E1E8", font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 0))

        toolbar = tk.Frame(self, bg=IVORY, padx=20, pady=12)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Open UML", command=self.open_file).pack(side="left", padx=(0, 7))
        ttk.Button(toolbar, text="Load example", command=self.load_example).pack(side="left", padx=7)
        ttk.Button(toolbar, text="Compile  ▶", style="Primary.TButton",
                   command=self.compile).pack(side="left", padx=7)
        ttk.Button(toolbar, text="Save Go", command=self.save_go).pack(side="left", padx=7)
        tk.Frame(toolbar, bg=BORDER, width=1, height=30).pack(side="left", padx=13)
        ttk.Label(toolbar, text="Package").pack(side="left", padx=(0, 7))
        self.package = tk.StringVar(value="main")
        ttk.Entry(toolbar, textvariable=self.package, width=13).pack(side="left")
        tk.Label(toolbar, text="  •  Save your generated code as a .go file",
                 bg=IVORY, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=12)

        # Editor/output panels
        panes_wrap = tk.Frame(self, bg=IVORY, padx=20, pady=0)
        panes_wrap.pack(fill="both", expand=True, pady=(0, 12))
        panes = ttk.Panedwindow(panes_wrap, orient="horizontal")
        panes.pack(fill="both", expand=True)
        left = tk.Frame(panes, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        right = tk.Frame(panes, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        panes.add(left, weight=1)
        panes.add(right, weight=1)
        self._make_panel_header(left, "01", "UML / xtUML SOURCE", "Edit model input")
        self._make_panel_header(right, "02", "GENERATED GO", "Read-only output")

        editor_area = tk.Frame(left, bg=EDITOR)
        editor_area.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        self.source = tk.Text(editor_area, wrap="none", undo=True, font=("Consolas", 11),
                              bg=EDITOR, fg=EDITOR_FG, insertbackground=WHITE,
                              selectbackground=TEAL, selectforeground=WHITE,
                              padx=16, pady=14, relief="flat", bd=0,
                              tabs=(28,), spacing1=1, spacing3=1)
        src_y = ttk.Scrollbar(editor_area, orient="vertical", command=self.source.yview)
        src_x = ttk.Scrollbar(editor_area, orient="horizontal", command=self.source.xview)
        self.source.configure(yscrollcommand=src_y.set, xscrollcommand=src_x.set)
        self.source.grid(row=0, column=0, sticky="nsew")
        src_y.grid(row=0, column=1, sticky="ns")
        src_x.grid(row=1, column=0, sticky="ew")
        editor_area.rowconfigure(0, weight=1); editor_area.columnconfigure(0, weight=1)

        self.result_tabs = ttk.Notebook(right)
        self.result_tabs.pack(fill="both", expand=True, padx=1, pady=(0, 1))

        output_tab = tk.Frame(self.result_tabs, bg=WHITE)
        self.result_tabs.add(output_tab, text="Go Output")
        output_area = tk.Frame(output_tab, bg=WHITE)
        output_area.pack(fill="both", expand=True)
        self.output = tk.Text(output_area, wrap="none", font=("Consolas", 11),
                              bg=WHITE, fg=INK, insertbackground=NAVY,
                              selectbackground=CYAN, selectforeground=WHITE,
                              padx=16, pady=14, relief="flat", bd=0,
                              state="disabled", spacing1=1, spacing3=1)
        out_y = ttk.Scrollbar(output_area, orient="vertical", command=self.output.yview)
        out_x = ttk.Scrollbar(output_area, orient="horizontal", command=self.output.xview)
        self.output.configure(yscrollcommand=out_y.set, xscrollcommand=out_x.set)
        self.output.grid(row=0, column=0, sticky="nsew")
        out_y.grid(row=0, column=1, sticky="ns")
        out_x.grid(row=1, column=0, sticky="ew")
        output_area.rowconfigure(0, weight=1); output_area.columnconfigure(0, weight=1)

        preview_tab = tk.Frame(self.result_tabs, bg=WHITE)
        self.result_tabs.add(preview_tab, text="Diagram Preview")
        preview_tools = tk.Frame(preview_tab, bg=IVORY, padx=8, pady=7)
        preview_tools.pack(fill="x")
        self.layout_mode = tk.StringVar(value="hybrid")
        ttk.Label(preview_tools, text="Layout").pack(side="left", padx=(0, 5))
        ttk.Combobox(preview_tools, textvariable=self.layout_mode, values=("hybrid", "manual"),
                     state="readonly", width=9).pack(side="left")
        ttk.Button(preview_tools, text="Auto Layout", command=self.auto_layout).pack(side="left", padx=5)
        ttk.Button(preview_tools, text="Save Positions", command=self.save_layout).pack(side="left", padx=5)
        ttk.Button(preview_tools, text="Load Positions", command=self.load_layout).pack(side="left", padx=5)
        ttk.Button(preview_tools, text="Export Active", command=self.export_active).pack(side="left", padx=5)
        ttk.Button(preview_tools, text="Export All", command=self.export_all).pack(side="left", padx=5)
        tk.Frame(preview_tools, bg=BORDER, width=1, height=24).pack(side="left", padx=8)
        ttk.Button(preview_tools, text="−", width=3,
                   command=lambda: self.zoom_diagram(0.8)).pack(side="left", padx=2)
        self.zoom_label = tk.StringVar(value="100%")
        ttk.Label(preview_tools, textvariable=self.zoom_label, width=5,
                  anchor="center").pack(side="left", padx=2)
        ttk.Button(preview_tools, text="+", width=3,
                   command=lambda: self.zoom_diagram(1.25)).pack(side="left", padx=2)
        ttk.Button(preview_tools, text="100%", command=self.reset_zoom).pack(side="left", padx=2)

        self.diagram_tabs = ttk.Notebook(preview_tab)
        self.diagram_tabs.pack(fill="both", expand=True)
        self.diagram_canvases = {}
        self.diagram_scenes = {}
        self.diagram_positions = {"class": {}, "behavioral": {}}
        self.diagram_zoom = {"class": 1.0, "behavioral": 1.0}
        self._drag_data = {}
        for key, label in (("class", "Class Diagram"), ("behavioral", "Behavioral Diagram")):
            tab = tk.Frame(self.diagram_tabs, bg="#F8FAF8")
            self.diagram_tabs.add(tab, text=label)
            canvas = tk.Canvas(tab, bg="#F8FAF8", highlightthickness=0,
                               xscrollincrement=20, yscrollincrement=20)
            sy = ttk.Scrollbar(tab, orient="vertical", command=canvas.yview)
            sx = ttk.Scrollbar(tab, orient="horizontal", command=canvas.xview)
            canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            canvas.grid(row=0, column=0, sticky="nsew")
            sy.grid(row=0, column=1, sticky="ns")
            sx.grid(row=1, column=0, sticky="ew")
            tab.rowconfigure(0, weight=1); tab.columnconfigure(0, weight=1)
            self.diagram_canvases[key] = canvas
            canvas.bind("<ButtonPress-1>", lambda e, k=key: self._drag_start(e, k))
            canvas.bind("<B1-Motion>", lambda e, k=key: self._drag_move(e, k))
            canvas.bind("<ButtonRelease-1>", lambda e, k=key: self._drag_end(e, k))
            canvas.bind("<Control-MouseWheel>", lambda e, k=key: self._wheel_zoom(e, k))
            canvas.bind("<Control-Button-4>", lambda e, k=key: self._wheel_zoom_linux(e, k, 1.25))
            canvas.bind("<Control-Button-5>", lambda e, k=key: self._wheel_zoom_linux(e, k, 0.8))

        self.diagram_tabs.bind("<<NotebookTabChanged>>", self._on_diagram_tab_changed)

        # Status and log area
        bottom = tk.Frame(self, bg=IVORY, padx=20, pady=0)
        bottom.pack(fill="x", pady=(0, 16))
        status_card = tk.Frame(bottom, bg="#F7F7EC", highlightbackground=BORDER, highlightthickness=1)
        status_card.pack(fill="x")
        status_top = tk.Frame(status_card, bg="#F7F7EC", padx=12, pady=8)
        status_top.pack(fill="x")
        self.status_dot = tk.Label(status_top, text="●", bg="#F7F7EC", fg=CYAN,
                                   font=("Segoe UI", 10, "bold"))
        self.status_dot.pack(side="left", padx=(0, 7))
        self.status = tk.StringVar(value="Ready — load a model and click Compile.")
        tk.Label(status_top, textvariable=self.status, bg="#F7F7EC", fg=INK,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left", fill="x", expand=True)
        self.log = tk.Text(status_card, height=3, font=("Consolas", 9), bg="#E4EBE8",
                           fg=INK, relief="flat", padx=12, pady=8, wrap="word", bd=0)
        self.log.pack(fill="x", padx=1, pady=(0, 1))
        self.log.configure(state="disabled")

    def _make_panel_header(self, parent, number, title, subtitle):
        bar = tk.Frame(parent, bg=WHITE, padx=14, pady=11)
        bar.pack(fill="x")
        badge = tk.Label(bar, text=number, bg=TEAL, fg=WHITE,
                         font=("Segoe UI", 9, "bold"), padx=7, pady=3)
        badge.pack(side="left", padx=(0, 10))
        text_frame = tk.Frame(bar, bg=WHITE)
        text_frame.pack(side="left", fill="x", expand=True)
        tk.Label(text_frame, text=title, bg=WHITE, fg=NAVY,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(text_frame, text=subtitle, bg=WHITE, fg=MUTED,
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(1, 0))
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

    def _set_log(self, text, kind="info"):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("1.0", text or "No warnings.")
        self.log.configure(state="disabled")
        color = {"success": SUCCESS, "error": ERROR, "warning": WARNING, "info": CYAN}.get(kind, CYAN)
        self.status_dot.configure(fg=color)

    def _dialog(self, title, message, kind="info", detail=None):
        AppDialog(self, title, message, kind=kind, detail=detail)

    def open_file(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Open UML / xtUML model",
            filetypes=[("UML / text", "*.puml *.plantuml *.xtuml *.txt"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
            self.source.delete("1.0", "end")
            self.source.insert("1.0", content)
            self.status.set(f"Model loaded: {os.path.basename(path)}")
            self._set_log(f"Loaded source file: {path}", "success")
        except (OSError, UnicodeError) as exc:
            self.status.set("Unable to open source file.")
            self._set_log(f"OPEN ERROR\n{exc}", "error")
            self._dialog("Could not open file", "The selected file could not be opened.", "error", str(exc))

    def load_example(self):
        self.source.delete("1.0", "end")
        self.source.insert("1.0", SAMPLE)
        self.status.set("Example model loaded. Ready to compile.")
        self._set_log("Example model loaded into the source editor.", "success")

    def compile(self):
        package_name = self.package.get().strip() or "main"
        try:
            result = compile_source(self.source.get("1.0", "end-1c"), package_name)
        except CompileError as exc:
            error_text = str(exc)
            self.status.set("Compilation failed — review the source model.")
            self._set_log("COMPILER ERROR\n" + error_text, "error")
            self._dialog("Compilation failed", "The model could not be compiled. Check the syntax and try again.",
                         "error", error_text)
            return
        except Exception as exc:  # Keep unexpected failures visible and user-friendly.
            self.status.set("Compilation stopped unexpectedly.")
            self._set_log("UNEXPECTED ERROR\n" + str(exc), "error")
            self._dialog("Unexpected compiler error", "An unexpected error occurred during compilation.",
                         "error", str(exc))
            return

        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", result.output)
        self.output.configure(state="disabled")
        # Build every diagram from the same parsed IR; retain positions across recompiles.
        model = parse(self.source.get("1.0", "end-1c"))
        self.current_model = model
        self._refresh_diagrams()
        logs = [f"SUCCESS — {result.class_count} class(es) translated and diagrams refreshed."]
        if result.warnings:
            logs.extend(["", "WARNINGS:"] + ["• " + warning for warning in result.warnings])
        self._set_log("\n".join(logs), "warning" if result.warnings else "success")
        self.status.set(f"Compilation successful — {result.class_count} class(es) translated.")
        self._dialog("Compilation successful", f"The model was translated into Go.\n\nClasses generated: {result.class_count}",
                     "warning" if result.warnings else "success",
                     "Warnings were reported. Review the messages below the editor." if result.warnings else None)


    def _refresh_diagrams(self):
        if not hasattr(self, "current_model"):
            return
        for key in ("class", "behavioral"):
            scene = build_scene(key, self.current_model, self.diagram_positions[key])
            self.diagram_scenes[key] = scene
            canvas = self.diagram_canvases[key]
            draw_scene(canvas, scene)
            self._apply_canvas_zoom(key)

    def _apply_canvas_zoom(self, key):
        """Scale diagram geometry and text from a freshly rendered 100% scene."""
        canvas = self.diagram_canvases[key]
        zoom = self.diagram_zoom[key]
        if abs(zoom - 1.0) < 1e-9:
            return

        # Scale coordinates/shapes first. Canvas.scale affects text positions,
        # but Tkinter does not scale glyph sizes automatically.
        canvas.scale("all", 0, 0, zoom, zoom)
        for item in canvas.find_all():
            if canvas.type(item) != "text":
                continue
            try:
                font_spec = canvas.itemcget(item, "font")
                font_parts = canvas.tk.splitlist(font_spec)
                if len(font_parts) < 2:
                    continue
                # Tk font tuple: (family, size, ...). Keep family/style intact.
                size = int(font_parts[1])
                scaled_size = max(1, round(abs(size) * zoom))
                if size < 0:
                    scaled_size = -scaled_size
                new_font = (font_parts[0], scaled_size, *font_parts[2:])
                canvas.itemconfigure(item, font=new_font)
            except (tk.TclError, ValueError, TypeError, IndexError):
                # Some platform-specific font descriptions are not tuples.
                continue

        bounds = canvas.bbox("all")
        if bounds:
            canvas.configure(scrollregion=(0, 0, max(900, bounds[2] + 100),
                                            max(500, bounds[3] + 100)))

    def zoom_diagram(self, factor):
        key = self._active_diagram_key()
        self.diagram_zoom[key] = min(2.5, max(0.4, self.diagram_zoom[key] * factor))
        self.zoom_label.set(f"{round(self.diagram_zoom[key] * 100)}%")
        self._refresh_diagrams()

    def reset_zoom(self):
        key = self._active_diagram_key()
        self.diagram_zoom[key] = 1.0
        self.zoom_label.set("100%")
        self._refresh_diagrams()

    def _wheel_zoom(self, event, key):
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        self.diagram_zoom[key] = min(2.5, max(0.4, self.diagram_zoom[key] * factor))
        self.zoom_label.set(f"{round(self.diagram_zoom[key] * 100)}%")
        self._refresh_diagrams()
        return "break"

    def _wheel_zoom_linux(self, event, key, factor):
        self.diagram_zoom[key] = min(2.5, max(0.4, self.diagram_zoom[key] * factor))
        self.zoom_label.set(f"{round(self.diagram_zoom[key] * 100)}%")
        self._refresh_diagrams()
        return "break"

    def _active_diagram_key(self):
        return ("class", "behavioral")[self.diagram_tabs.index(self.diagram_tabs.select())]

    def _on_diagram_tab_changed(self, _event=None):
        key = self._active_diagram_key()
        self.zoom_label.set(f"{round(self.diagram_zoom[key] * 100)}%")

    def _drag_start(self, event, key):
        canvas = self.diagram_canvases[key]
        item = canvas.find_withtag("current")
        if not item:
            return
        tags = canvas.gettags(item[0])
        node_tag = next((t for t in tags if t.startswith("node:")), None)
        if not node_tag:
            return
        node_id = node_tag[5:]
        scene = self.diagram_scenes.get(key)
        node = next((n for n in scene.nodes if n.id == node_id), None) if scene else None
        if node:
            self._drag_data[key] = {"id": node_id, "x": canvas.canvasx(event.x), "y": canvas.canvasy(event.y),
                                    "node_x": node.x, "node_y": node.y}

    def _drag_move(self, event, key):
        data = self._drag_data.get(key)
        if not data:
            return
        canvas = self.diagram_canvases[key]
        dx = canvas.canvasx(event.x) - data["x"]
        dy = canvas.canvasy(event.y) - data["y"]
        self.diagram_positions[key][data["id"]] = (data["node_x"] + dx, data["node_y"] + dy)
        self._refresh_diagrams()

    def _drag_end(self, event, key):
        self._drag_data.pop(key, None)

    def auto_layout(self):
        key = self._active_diagram_key()
        self.diagram_positions[key] = {}
        self._refresh_diagrams()
        self.status.set(f"Auto layout applied to {key} diagram.")

    def save_layout(self):
        path = filedialog.asksaveasfilename(parent=self, title="Save diagram positions",
            defaultextension=".json", filetypes=[("JSON layout", "*.json")])
        if not path:
            return
        payload = {k: {nid: list(pos) for nid, pos in values.items()}
                   for k, values in self.diagram_positions.items()}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        self.status.set(f"Diagram positions saved: {os.path.basename(path)}")

    def load_layout(self):
        path = filedialog.askopenfilename(parent=self, title="Load diagram positions",
            filetypes=[("JSON layout", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
            # Accept both the current integrated layout and legacy layouts
            # saved when State and Action were separate tabs.
            class_values = payload.get("class", {})
            if isinstance(class_values, dict):
                self.diagram_positions["class"] = {
                    str(nid): (float(pos[0]), float(pos[1]))
                    for nid, pos in class_values.items()
                    if isinstance(pos, list) and len(pos) == 2
                }
            behavioral_values = payload.get("behavioral", {})
            if not isinstance(behavioral_values, dict):
                behavioral_values = {}
            for legacy_key in ("state", "action"):
                legacy_values = payload.get(legacy_key, {})
                if isinstance(legacy_values, dict):
                    for nid, pos in legacy_values.items():
                        if isinstance(pos, list) and len(pos) == 2:
                            # Legacy Action tab coordinates are shifted into
                            # the right-hand Action Flow column.
                            x = float(pos[0]) + (behavioral_action_offset(self.current_model) if legacy_key == "action" and hasattr(self, "current_model") else 0)
                            behavioral_values[str(nid)] = [x, float(pos[1])]
            self.diagram_positions["behavioral"] = {
                str(nid): (float(pos[0]), float(pos[1]))
                for nid, pos in behavioral_values.items()
                if isinstance(pos, list) and len(pos) == 2
            }
            self._refresh_diagrams()
            self.status.set(f"Diagram positions loaded: {os.path.basename(path)}")
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self._dialog("Could not load layout", "The layout file is invalid or unreadable.", "error", str(exc))

    def export_active(self):
        if not self.diagram_scenes:
            self._dialog("No diagram", "Compile a model before exporting.", "info")
            return
        key = self._active_diagram_key()
        path = filedialog.asksaveasfilename(parent=self, title="Export active diagram",
            defaultextension=".png", filetypes=[("PNG image", "*.png"), ("SVG vector", "*.svg")])
        if not path:
            return
        fmt = os.path.splitext(path)[1].lower().lstrip(".")
        try:
            export_scene(self.diagram_scenes[key], path, fmt)
            self.status.set(f"{key.title()} diagram exported: {os.path.basename(path)}")
        except Exception as exc:
            self._dialog("Export failed", "The diagram could not be exported.", "error", str(exc))

    def export_all(self):
        if not self.diagram_scenes:
            self._dialog("No diagrams", "Compile a model before exporting.", "info")
            return
        folder = filedialog.askdirectory(parent=self, title="Choose export folder")
        if not folder:
            return
        try:
            for key, scene in self.diagram_scenes.items():
                for fmt in ("png", "svg"):
                    export_scene(scene, os.path.join(folder, f"{key}_diagram.{fmt}"), fmt)
            self.status.set(f"All diagrams exported as PNG and SVG to {folder}")
        except Exception as exc:
            self._dialog("Export failed", "One or more diagrams could not be exported.", "error", str(exc))

    def save_go(self):
        content = self.output.get("1.0", "end-1c")
        if not content.strip():
            self.status.set("Nothing to save — compile a model first.")
            self._set_log("SAVE INFO\nNo generated Go code is available yet.", "warning")
            self._dialog("Nothing to save yet", "Compile a model first. The generated Go code will appear in the output panel.", "info")
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save generated Go source",
            defaultextension=".go",
            filetypes=[("Go source", "*.go"), ("All files", "*.*")]
        )
        if not path:
            self.status.set("Save cancelled.")
            self._set_log("Save operation cancelled by user.", "info")
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content + "\n")
            filename = os.path.basename(path)
            self.status.set(f"Saved successfully: {filename}")
            self._set_log(f"SAVE SUCCESS\nGo source saved to: {path}", "success")
            self._dialog("File saved successfully", f"Your generated Go source has been saved.\n\nFile: {filename}",
                         "success", path)
        except OSError as exc:
            self.status.set("Save failed — check the destination and permissions.")
            self._set_log("SAVE ERROR\n" + str(exc), "error")
            self._dialog("Could not save file", "The Go source could not be saved. Check the folder and file permissions.",
                         "error", str(exc))


def main():
    CompilerApp().mainloop()
