"""Window UI for Voice Chat Translator (customtkinter, dark theme)."""
import ctypes
import json
import os
import queue
import socket
import sys
import threading
import traceback

import customtkinter as ctk

import app as vct

hotkeys = vct.hotkeys
games = vct.games

BG, CARD, FIELD = "#0e1014", "#171a21", "#20242e"
TEXT, MUTED = "#e8eaf0", "#8a92a6"
ACCENT, ACCENT_HOVER = "#4f7cff", "#6a90ff"
GREEN, GREEN_HOVER, RED, RED_HOVER, AMBER, GREY = "#2fbf71", "#3bd183", "#e5484d", "#f0636a", "#f5a524", "#5b6274"
FONT = "Microsoft YaHei UI"
MIC = {"network": "网络麦克风", "local": "本机麦克风"}
MODELS = {"haiku": "快速", "sonnet": "均衡（推荐）", "opus": "最强"}
ICON = os.path.join(vct.HERE, "icon.ico")


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent; just picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def save_config(changes):
    cfg = vct.load_config()
    cfg.update(changes)
    with open(vct.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


class Gui:
    def __init__(self, root):
        self.root = root
        self.app = None
        self.busy = ""        # "" or the status text of the transition in progress
        self.capturing = False
        self.logs = queue.Queue()
        vct.LOG_SINK = self.logs.put
        cfg = vct.load_config()
        self.hotkey = cfg["hotkey"]
        try:
            hotkeys.parse(self.hotkey)
        except ValueError:
            self.hotkey = "right alt"

        root.title("Voice Chat Translator")
        root.configure(fg_color=BG)
        root.resizable(False, False)
        f = lambda size, weight="normal": ctk.CTkFont(family=FONT, size=size, weight=weight)
        pad = {"padx": 18}

        # ---- header: title + status pill ----
        head = ctk.CTkFrame(root, fg_color="transparent")
        head.pack(fill="x", pady=(18, 12), **pad)
        ctk.CTkLabel(head, text="Voice Chat Translator", font=f(19, "bold"), text_color=TEXT).pack(side="left")
        self.pill = ctk.CTkLabel(head, text="  ● 已停止  ", font=f(12), text_color=GREY, fg_color=CARD,
                                 corner_radius=12, height=26)
        self.pill.pack(side="right")

        # ---- card: connection ----
        c1 = ctk.CTkFrame(root, fg_color=CARD, corner_radius=14)
        c1.pack(fill="x", pady=(0, 10), **pad)
        c1.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(c1, text="本机 IP", font=f(12), text_color=MUTED).grid(row=0, column=0, sticky="w", padx=(16, 0), pady=(14, 0))
        ctk.CTkLabel(c1, text="端口", font=f(12), text_color=MUTED).grid(row=0, column=2, sticky="w", padx=(0, 16), pady=(14, 0))
        self.ip = local_ip()
        ctk.CTkLabel(c1, text=self.ip, font=ctk.CTkFont(family="Consolas", size=24, weight="bold"),
                     text_color=TEXT).grid(row=1, column=0, sticky="w", padx=(16, 8), pady=(0, 4))
        self.copy_btn = ctk.CTkButton(c1, text="复制", width=52, height=26, font=f(12), fg_color=FIELD,
                                      hover_color="#2b303c", text_color=MUTED, corner_radius=8, command=self.copy_ip)
        self.copy_btn.grid(row=1, column=1, sticky="w")
        self.port = ctk.StringVar(value=str(cfg["network_port"]))
        self.port_box = ctk.CTkEntry(c1, textvariable=self.port, width=96, height=36, justify="center",
                                     font=ctk.CTkFont(family="Consolas", size=18, weight="bold"),
                                     fg_color=FIELD, border_width=0, text_color=TEXT, corner_radius=8)
        self.port_box.grid(row=1, column=2, padx=(0, 16), pady=(0, 4))
        self.mic = ctk.CTkSegmentedButton(c1, values=list(MIC.values()), font=f(13), height=34, corner_radius=8,
                                          fg_color=FIELD, unselected_color=FIELD, unselected_hover_color="#2b303c",
                                          selected_color=ACCENT, selected_hover_color=ACCENT_HOVER, text_color=TEXT)
        self.mic.set(MIC.get(cfg["mic_source"], MIC["local"]))
        self.mic.grid(row=2, column=0, columnspan=3, sticky="we", padx=16, pady=(10, 16))

        # ---- card: game + hotkey ----
        c2 = ctk.CTkFrame(root, fg_color=CARD, corner_radius=14)
        c2.pack(fill="x", pady=(0, 10), **pad)
        c2.grid_columnconfigure((0, 1), weight=1, uniform="half")
        ctk.CTkLabel(c2, text="游戏", font=f(12), text_color=MUTED).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))
        ctk.CTkLabel(c2, text="热键（点击后直接按键）", font=f(12), text_color=MUTED).grid(row=0, column=1, sticky="w", padx=(8, 16), pady=(14, 4))
        self.game_keys = list(games.PROFILES)
        labels = [games.PROFILES[k][0] for k in self.game_keys]
        self.game = ctk.CTkOptionMenu(c2, values=labels, font=f(14), dropdown_font=f(13), height=38, corner_radius=8,
                                      fg_color=FIELD, button_color=FIELD, button_hover_color="#2b303c",
                                      dropdown_fg_color=FIELD, dropdown_hover_color=ACCENT, text_color=TEXT)
        self.game.set(games.PROFILES[cfg["game"] if cfg["game"] in games.PROFILES else "general"][0])
        self.game.grid(row=1, column=0, sticky="we", padx=(16, 8), pady=(0, 16))
        # customtkinter's built-in arrow is a chunky chevron: hide it and overlay a thin icon-font one.
        self.game.configure(button_hover_color=FIELD)
        self.game._canvas.itemconfigure("dropdown_arrow", state="hidden")
        self.game_arrow = ctk.CTkLabel(self.game, text="\ue70d", font=ctk.CTkFont(family="Segoe MDL2 Assets", size=11),
                                       text_color=MUTED, fg_color=FIELD, width=16, height=16)
        self.game_arrow.place(relx=1.0, rely=0.5, x=-12, anchor="e")
        self.game_arrow.bind("<Button-1>", lambda e: self.game._clicked() if self.game.cget("state") == "normal" else None)
        self.hk_btn = ctk.CTkButton(c2, text=hotkeys.pretty(self.hotkey), font=f(14, "bold"), height=38, corner_radius=8,
                                    fg_color=FIELD, hover_color="#2b303c", text_color=TEXT, border_width=1,
                                    border_color="#2f3543", command=self.capture_hotkey)
        self.hk_btn.grid(row=1, column=1, sticky="we", padx=(8, 16), pady=(0, 16))

        ctk.CTkLabel(c2, text="翻译模型", font=f(12), text_color=MUTED).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 4))
        self.model = ctk.CTkSegmentedButton(c2, values=list(MODELS.values()), font=f(13), height=34, corner_radius=8,
                                            fg_color=FIELD, unselected_color=FIELD, unselected_hover_color="#2b303c",
                                            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER, text_color=TEXT,
                                            dynamic_resizing=False)
        for i in range(len(MODELS)):  # equal-width segments regardless of label length
            self.model.grid_columnconfigure(i, weight=1, uniform="seg")
        self.model.set(MODELS.get(cfg["claude_model"], MODELS["sonnet"]))
        self.model.grid(row=3, column=0, columnspan=2, sticky="we", padx=16, pady=(0, 16))

        # ---- main button ----
        self.button = ctk.CTkButton(root, text="启动", font=f(17, "bold"), height=52, corner_radius=14,
                                    fg_color=GREEN, hover_color=GREEN_HOVER, text_color="#07130c", command=self.on_button)
        self.button.pack(fill="x", pady=(2, 12), **pad)

        # ---- log ----
        self.text = ctk.CTkTextbox(root, width=470, height=200, font=f(12), fg_color=CARD, text_color="#c9cedb",
                                   corner_radius=14, border_spacing=10, wrap="word", activate_scrollbars=True)
        self.text.pack(fill="both", expand=True, pady=(0, 18), **pad)
        self.text.tag_config("src", foreground=MUTED)
        self.text.tag_config("out", foreground="#7fe3a8")
        self.text.tag_config("warn", foreground=AMBER)
        self.text.configure(state="disabled")

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.tick()

    # ---- actions ----
    def copy_ip(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.ip)
        self.copy_btn.configure(text="已复制")
        self.root.after(1200, lambda: self.copy_btn.configure(text="复制"))

    def capture_hotkey(self):
        if self.capturing or self.app or self.busy:
            return
        self.capturing = True
        self.hk_btn.configure(text="请按下按键…  Esc 取消", border_color=ACCENT, text_color=ACCENT)

        def work():
            combo = hotkeys.capture(timeout=8, cancel=lambda: not self.capturing)
            if combo:
                self.hotkey = combo
                save_config({"hotkey": combo})
            self.capturing = False

        threading.Thread(target=work, daemon=True).start()

    def on_button(self):
        if self.busy or self.capturing:
            return
        if self.app:
            self.stop()
        else:
            self.start()

    def start(self):
        try:
            port = int(self.port.get())
            assert 1024 <= port <= 65535
        except (ValueError, AssertionError):
            self.logs.put("⚠ 端口必须是 1024-65535 之间的数字")
            return
        source = "network" if self.mic.get() == MIC["network"] else "local"
        label = self.game.get()
        game = next((k for k in self.game_keys if games.PROFILES[k][0] == label), "general")
        model = next((k for k, v in MODELS.items() if v == self.model.get()), "sonnet")
        cfg = save_config({"network_port": port, "mic_source": source, "hotkey": self.hotkey, "game": game,
                           "claude_model": model})
        self.busy = "正在启动…"

        def work():
            try:
                a = vct.App(cfg)
                a.bind_hotkeys()
                self.app = a
                vct.log("就绪。在聊天框里按 [%s] 开始说话，再按一次结束。" % hotkeys.pretty(cfg["hotkey"]))
            except Exception as e:
                vct.log("⚠ 启动失败:", e)
            finally:
                self.busy = ""

        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        a, self.app = self.app, None
        self.busy = "正在停止…"

        def work():
            try:
                a.close()
                vct.log("已停止")
            except Exception as e:
                vct.log("⚠ 停止时出错:", e)
            finally:
                self.busy = ""

        threading.Thread(target=work, daemon=True).start()

    def on_close(self):
        self.capturing = False
        if self.app:
            try:
                self.app.close()
            except Exception:
                pass
        self.root.destroy()

    # ---- periodic UI refresh ----
    def tick(self):
        lines = []
        while True:
            try:
                lines.append(self.logs.get_nowait())
            except queue.Empty:
                break
        if lines:
            self.text.configure(state="normal")
            for line in lines:
                tag = "out" if "翻译:" in line else "warn" if "⚠" in line else None if "识别:" in line else "src"
                if tag:
                    self.text.insert("end", line + "\n", tag)
                else:
                    self.text.insert("end", line + "\n")
            if int(self.text.index("end-1c").split(".")[0]) > 500:
                self.text.delete("1.0", "200.0")
            self.text.see("end")
            self.text.configure(state="disabled")

        a = self.app
        running = a is not None
        if self.busy:
            color, status = AMBER, self.busy
        elif not running:
            color, status = GREY, "已停止"
        elif a.mic.recording:
            color, status = RED, "录音中"
        elif a.cfg["mic_source"] == "network" and not a.mic.connected:
            color, status = AMBER, "等待麦克风连接"
        elif a.cfg["mic_source"] == "network":
            color, status = GREEN, "麦克风已连接"
        else:
            color, status = GREEN, "运行中"
        locked = bool(running or self.busy)
        # Redrawing widgets every tick makes customtkinter flicker: only touch
        # them when something they show has actually changed.
        view = (status, color, running, bool(self.busy), self.capturing, self.hotkey)
        if view == getattr(self, "_view", None):
            self.root.after(150, self.tick)
            return
        self._view = view
        self.pill.configure(text="  ● %s  " % status, text_color=color)

        if not self.busy:
            if running:
                self.button.configure(text="停止", fg_color=RED, hover_color=RED_HOVER, text_color="#ffffff")
            else:
                self.button.configure(text="启动", fg_color=GREEN, hover_color=GREEN_HOVER, text_color="#07130c")
        self.button.configure(state="disabled" if (self.busy or self.capturing) else "normal")
        state = "disabled" if locked else "normal"
        self.port_box.configure(state=state)
        self.mic.configure(state=state)
        self.game.configure(state=state)
        self.model.configure(state=state)
        if not self.capturing:
            self.hk_btn.configure(text=hotkeys.pretty(self.hotkey), border_color="#2f3543",
                                  text_color=MUTED if locked else TEXT, state=state)
        self.root.after(150, self.tick)


def main():
    try:  # own taskbar identity (and icon) instead of the generic Python one
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VoiceChatTranslator")
    except Exception:
        pass
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    g = Gui(root)
    if os.path.isfile(ICON):
        root.after(300, lambda: root.iconbitmap(ICON))  # after ctk sets its default icon
    if "--start" in sys.argv:
        root.after(400, g.on_button)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # started with pythonw (no console): leave a trace on disk
        with open(os.path.join(vct.HERE, "gui_error.log"), "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        raise
