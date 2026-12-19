# SPDX-License-Identifier: MPL-2.0
"""Small Tk front end to the same validated authoring pipeline as the CLI."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .audio import find_tool
from .builder import Build, build, inspect
from .game import find_game

BASE = Path(__file__).resolve().parent.parent
BG = "#f0f3f7"
INK = "#14263f"
ACCENT = "#145e61"
MUTED = "#445973"


class Window:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.busy = False
        self.values = {}
        self.root.title("HD2-EmoteSync")
        self.root.configure(bg=BG)
        root.resizable(True, True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        family = (
            "Microsoft YaHei UI"
            if root.tk.call("tk", "windowingsystem") == "win32"
            else "TkDefaultFont"
        )
        style.configure(".", font=(family, 10), foreground=INK, background=BG)
        style.configure("TEntry", padding=6, fieldbackground="white", bordercolor="#c7d2e0")
        style.configure(
            "TButton", padding=(12, 6), borderwidth=0, background="#dce6ef", foreground=INK
        )
        style.map("TButton", background=[("active", "#d1dde8")])
        style.configure(
            "Build.TButton",
            foreground="white",
            background=ACCENT,
            font=(family, 11, "bold"),
            padding=(24, 9),
        )
        style.map("Build.TButton", background=[("disabled", "#698385"), ("active", "#0c4b4d")])
        style.configure("TNotebook.Tab", padding=(17, 8), font=(family, 10, "bold"))
        style.map(
            "TNotebook.Tab", foreground=[("selected", ACCENT)], background=[("selected", "white")]
        )
        style.configure("Tip.TLabel", foreground=MUTED, font=(family, 9))
        style.configure("TProgressbar", background=ACCENT, troughcolor="#d8e1ea", thickness=4)
        bar = tk.Frame(root, bg=INK, padx=22, pady=14)
        bar.grid(row=0, column=0, sticky="ew")
        tk.Label(bar, text="HD2-EmoteSync", font=(family, 17, "bold"), bg=INK, fg="white").pack(
            side="left"
        )
        tk.Label(
            bar, text="WWISE  /  " + __version__, font=(family, 10, "bold"), bg=INK, fg="#f4ce68"
        ).pack(side="right")
        self.tabs = ttk.Notebook(root)
        self.tabs.grid(row=1, column=0, padx=18, pady=(16, 8), sticky="nsew")
        self.info = self.page("制作 Mod  ·  Build")
        self.options = self.page("同步与音频  ·  Timing")
        self.camera = self.page("镜头  ·  Camera")
        auto = find_game()
        self.field(self.info, 0, "游戏目录  Game", "game", str(auto or ""), "directory")
        self.field(self.info, 1, "名称  Name", "name", "Stereo Salute")
        self.field(self.info, 2, "作者  Author", "author", "")
        self.field(self.info, 3, "音频  Audio", "audio", "", "audio")
        self.field(self.info, 4, "动作  Motion", "motion", "", "motion")
        self.field(
            self.info, 5, "保存到  ZIP", "output", str(Path.cwd() / "dist" / "Salute.zip"), "output"
        )
        self.tip(
            self.info,
            6,
            "留空音频和动作，生成 12 秒示例。只选音频时保留游戏原版敬礼。\nLeave both empty for a demo. With audio alone, use the stock salute.",
        )
        self.var("codec", "auto")
        self.choice(
            self.options,
            0,
            "编码  Codec",
            "codec",
            [("自动  Auto", "auto"), ("PCM", "pcm"), ("Vorbis", "vorbis")],
        )
        self.field(self.options, 1, "动作起播点  Cue (s)", "cue", "0.20")
        self.field(self.options, 2, "剪去开头  Trim (s)", "trim", "0")
        self.field(self.options, 3, "增益  Gain (dB)", "gain", "0")
        self.fit = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self.options, text="补齐或裁到动作结束  ·  Fit audio to dance", variable=self.fit
        ).grid(row=4, column=1, columnspan=2, sticky="w", pady=6)
        self.field(
            self.options,
            5,
            "WwiseConsole",
            "wwise",
            str(find_tool("WwiseConsole") or ""),
            "executable",
        )
        self.field(
            self.options, 6, "FFmpeg", "ffmpeg", str(find_tool("ffmpeg") or ""), "executable"
        )
        self.tip(
            self.options,
            7,
            "Auto 直接使用 WEM，其他音频转 PCM。原版敬礼起播点固定为 0.533 秒。\nWEM files pass through. Vorbis encoding uses WwiseConsole.",
        )
        self.field(self.camera, 0, "镜头文件  JSON", "camera", "", "camera")
        self.var("camera_mode", "standalone")
        self.choice(
            self.camera,
            1,
            "启动方式  Mode",
            "camera_mode",
            [("独立  Standalone", "standalone"), ("沿用 IAS  Addon", "addon")],
        )
        ttk.Button(
            self.camera,
            text="使用示例分镜  ·  Use sample shots",
            command=lambda: self.values["camera"].set(str(BASE / "examples" / "camera.json")),
        ).grid(row=2, column=1, columnspan=2, sticky="w", pady=8)
        self.tip(
            self.camera,
            3,
            "留空镜头文件会保留游戏视角。自动运镜仅适用于自定义舞蹈。\n独立运镜占用启动入口，已有 IAS 引导时选 Addon。\n\nA camera needs a custom motion. Leave JSON empty for the game view.\nStandalone owns the boot script. Choose Addon with an IAS host.",
        )
        footer = ttk.Frame(root, padding=(20, 0, 20, 16))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.message = tk.StringVar(
            value="生成文件后，在 HD2MM 导入 ZIP。  ·  Import the result in HD2MM."
        )
        self.status = ttk.Label(
            footer, textvariable=self.message, style="Tip.TLabel", wraplength=610
        )
        self.status.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(1, 7))
        self.progress = ttk.Progressbar(footer, mode="indeterminate")
        self.progress.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.inspect_button = ttk.Button(footer, text="检查 ZIP  ·  Inspect", command=self.verify)
        self.inspect_button.grid(row=2, column=0, sticky="w")
        self.action = ttk.Button(
            footer, text="生成 Mod  ·  Build ZIP", style="Build.TButton", command=self.submit
        )
        self.action.grid(row=2, column=1, sticky="e")
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())

    def page(self, name):
        page = ttk.Frame(self.tabs, padding=(14, 12))
        page.columnconfigure(1, weight=1)
        self.tabs.add(page, text=name)
        return page

    def var(self, key, value):
        self.values[key] = tk.StringVar(value=value)
        return self.values[key]

    def field(self, page, row, label, key, value, kind=None):
        ttk.Label(page, text=label).grid(row=row, column=0, padx=(0, 13), pady=5, sticky="w")
        field = ttk.Entry(page, width=40, textvariable=self.var(key, value))
        field.grid(row=row, column=1, columnspan=1 if kind else 2, sticky="ew", pady=4)
        if kind:
            ttk.Button(page, text="选择…", command=lambda: self.browse(key, kind)).grid(
                row=row, column=2, padx=(9, 0), pady=4
            )

    def choice(self, page, row, label, key, choices):
        ttk.Label(page, text=label).grid(row=row, column=0, sticky="w", pady=9)
        frame = ttk.Frame(page)
        frame.grid(row=row, column=1, columnspan=2, sticky="w")
        for txt, val in choices:
            ttk.Radiobutton(frame, text=txt, variable=self.values[key], value=val).pack(
                side="left", padx=(0, 10)
            )

    def tip(self, page, row, txt):
        ttk.Label(page, text=txt, style="Tip.TLabel", justify="left").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(10, 3)
        )

    def browse(self, key, kind):
        patterns = {
            "audio": "*.wav *.wem *.flac *.mp3 *.ogg *.opus *.m4a *.aac *.aif *.aiff",
            "motion": "*.animation *.931e336d7646cc26 *.patch_* *.zip",
            "camera": "*.json",
            "executable": "*.exe",
        }
        if kind == "directory":
            path = filedialog.askdirectory(parent=self.root)
        elif kind == "output":
            path = filedialog.asksaveasfilename(
                parent=self.root,
                defaultextension=".zip",
                filetypes=[("HD2MM", "*.zip")],
                confirmoverwrite=False,
            )
        else:
            path = filedialog.askopenfilename(
                parent=self.root, filetypes=[(kind, patterns[kind]), ("All files", "*")]
            )
        if path:
            self.values[key].set(path)

    def settings(self):
        fields = {k: v.get().strip() for k, v in self.values.items()}

        def path(key):
            return Path(fields[key]).expanduser() if fields[key] else None

        if not fields["game"] or not fields["output"]:
            raise ValueError("请选择游戏目录和输出文件。 Choose game and output paths.")
        if not fields["author"] and (fields["audio"] or fields["motion"]):
            raise ValueError("请填写作者署名。 Enter your author credit.")
        return Build(
            game=path("game"),
            output=path("output"),
            name=fields["name"],
            author=fields["author"] or "HD2-EmoteSync",
            audio=path("audio"),
            motion=path("motion"),
            camera=path("camera"),
            camera_mode=fields["camera_mode"] if path("camera") else "standalone",
            cue=float(fields["cue"]) if path("motion") else None,
            trim_start=float(fields["trim"]),
            gain_db=float(fields["gain"]),
            fit=self.fit.get(),
            codec=fields["codec"],
            wwise=path("wwise"),
            ffmpeg=path("ffmpeg"),
        )

    def submit(self):
        if self.busy:
            return
        try:
            cfg = self.settings()
            if cfg.output.exists():
                if not messagebox.askyesno(
                    "替换 ZIP · Replace?", str(cfg.output), parent=self.root
                ):
                    return
                from dataclasses import replace

                cfg = replace(cfg, force=True)
            self.start(
                lambda: build(cfg, lambda msg: self.events.put(("progress", msg))), cfg.output
            )
        except (ValueError, OSError) as exc:
            messagebox.showerror("HD2-EmoteSync", str(exc), parent=self.root)

    def verify(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(filetypes=[("HD2MM", "*.zip")], parent=self.root)
        if path:
            self.start(lambda: inspect(Path(path)), Path(path))

    def start(self, fn, path):
        self.busy = True
        self.message.set("处理中…  Working…")
        self.progress.start(15)
        for btn in [self.action, self.inspect_button]:
            btn.configure(state="disabled")

        def work():
            try:
                result = fn()
                self.events.put(
                    (
                        "ok",
                        f"{path}\n\n{result['codec'].upper()}  ·  {result['audio_seconds']} s  ·  {result['channels']} ch\n{result['name']}",
                    )
                )
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=work, daemon=False).start()
        self.root.after(75, self.poll)

    def poll(self):
        while not self.events.empty():
            status, msg = self.events.get_nowait()
            if status == "progress":
                self.message.set(msg)
                continue
            self.busy = False
            self.progress.stop()
            for btn in [self.action, self.inspect_button]:
                btn.configure(state="normal")
            good = status == "ok"
            self.message.set(
                "校验通过  ·  Verified" if good else "未完成  ·  Check the selected files"
            )
            (messagebox.showinfo if good else messagebox.showerror)(
                "HD2-EmoteSync", msg, parent=self.root
            )
            return
        self.root.after(75, self.poll)

    def close(self):
        if not self.busy:
            self.root.destroy()
        else:
            self.message.set("正在处理文件，请在完成后关闭。  ·  Please wait for the current job.")


def launch():
    root = tk.Tk()
    Window(root)
    root.mainloop()
