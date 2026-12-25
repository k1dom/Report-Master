"""Desktop workspace layout and assistant interactions."""

import json
import threading
import tkinter as tk
from tkinter import messagebox as mb
from tkinter.scrolledtext import ScrolledText

from assistant_ai import extract, settings
from report import FIELDS, inspect_template

NAV = "#18263e"
INK = "#172940"
TEAL = "#2859cf"
BG = "#f2f5fa"
MUTED = "#60728d"
PAPER = "#ffffff"
FONT = "Microsoft YaHei UI"


def text(parent, s, size=10, color=INK, strong=False, **kw):
    return tk.Label(
        parent,
        text=s,
        bg=parent["bg"],
        fg=color,
        font=(FONT, size, "bold" if strong else "normal"),
        anchor="w",
        **kw,
    )


class Studio:
    def layout(self, root):
        root.title("Report Master   /   实验报告工作台")
        root.configure(bg=BG)
        root.geometry("1180x786")
        root.minsize(1030, 720)
        root.option_add("*Font", (FONT, 10))
        self.aliases = {}
        self.ai = tk.BooleanVar()
        self.replace = tk.BooleanVar()
        self.endpoint, self.model, self.secret = [
            tk.StringVar(value=s) for s in settings()
        ]
        self.pages = []
        self.nav = []
        side = tk.Frame(root, bg=NAV, width=190)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = tk.Canvas(side, width=184, height=88, bg=NAV, highlightthickness=0)
        logo.pack(pady=(5, 0))
        logo.create_polygon(20, 25, 46, 25, 56, 35, 56, 65, 20, 65, fill="#4579f1")
        for i, length in enumerate((19, 14, 21)):
            logo.create_line(
                27, 39 + 7 * i, 27 + length, 39 + 7 * i, fill="white", width=2
            )
        logo.create_text(
            67,
            44,
            text="Report\nMaster",
            anchor="w",
            font=("Segoe UI", 14, "bold"),
            fill="white",
        )
        text(side, "工作区", 9, "#96abc9").pack(anchor="w", padx=24, pady=(12, 10))
        names = [
            "题目与文件",
            "测试用例",
            "解答与流程",
            "分析与心得",
            "运行记录",
            "模型设置",
        ]
        titles = [
            "实验工作台",
            "测试用例",
            "解答与流程",
            "分析与心得",
            "运行记录",
            "模型设置",
        ]
        for i, name in enumerate(names):
            if i == 5:
                tk.Frame(side, bg="#30425d", height=1).pack(fill="x", padx=20, pady=18)
            b = tk.Button(
                side,
                text=f"{i + 1:02}     {name}",
                command=lambda n=i: self.select(n),
                relief="flat",
                borderwidth=0,
                anchor="w",
                padx=14,
                pady=11,
                cursor="hand2",
                activebackground="#314569",
                activeforeground="white",
            )
            b.pack(fill="x", padx=12, pady=3)
            self.nav.append(b)
        text(side, "v0.2.0    /    DESKTOP", 8, "#99afcd").pack(side="bottom", pady=24)
        top = tk.Frame(root, bg=PAPER, padx=25, pady=14)
        top.pack(fill="x")
        self.heading = text(top, titles[0], 16, INK, True)
        self.heading.pack(side="left")
        self.titles = titles
        for label, cmd in [
            ("保存项目", self.save),
            ("打开项目", self.open),
            ("载入示例", self.demo),
        ]:
            self.button(top, label, cmd, "#edf2fc").pack(side="right", padx=(8, 0))
        bot = tk.Frame(root, bg=PAPER, padx=22, pady=14)
        bot.pack(side="bottom", fill="x")
        self.go = self.button(bot, "  运行并生成报告    →  ", self.start)
        self.go.pack(side="right")
        self.button(bot, "打开目录", self.reveal, "#edf2fc").pack(side="right", padx=10)
        self.indicator = text(bot, "●", 11, "#16836d")
        self.indicator.pack(side="left")
        tk.Label(
            bot,
            textvariable=self.status,
            fg=MUTED,
            bg=PAPER,
            anchor="w",
            justify="left",
            wraplength=460,
        ).pack(side="left", padx=8)
        self.host = tk.Frame(root, bg=BG)
        self.host.pack(fill="both", expand=True, padx=22, pady=18)
        self.text = {}
        for i in range(6):
            self.pages.append(tk.Frame(self.host, bg=BG))
        self.tabs = self
        first = self.pages[0]
        right = tk.Frame(first, bg=PAPER, padx=18, pady=13, width=325)
        right.pack(side="right", fill="y", padx=(16, 0))
        right.pack_propagate(False)
        self.section(right, "项目文件", "01")
        for k, label in [
            ("source", "程序源码"),
            ("template", "学校模板  ·  可选 DOCX"),
            ("output", "输出目录"),
        ]:
            self.field(right, k, label, True)
        self.button(right, "检查模板与自定义匹配", self.inspect, "#edf2fc").pack(
            fill="x", pady=(10, 13)
        )
        tk.Frame(right, bg=BG, height=2).pack(fill="x", pady=(2, 12))
        self.section(right, "生成选项", "02")
        for v, label in [
            (self.pdf, "同时导出 PDF"),
            (self.shots, "截取运行日志窗口"),
            (self.ai, "AI 根据运行结果撰写报告"),
        ]:
            self.check(right, label, v)
        self.button(right, "配置 AI 模型   →", lambda: self.select(5), "#edf2fc").pack(
            fill="x", pady=(10, 0)
        )
        left = tk.Frame(first, bg=PAPER, padx=21, pady=16)
        left.pack(expand=True, fill="both")
        self.section(left, "实验信息")
        self.field(left, "title", "实验名称")
        pair = tk.Frame(left, bg=PAPER)
        pair.pack(fill="x", pady=(2, 10))
        for k in ["name", "student_id"]:
            cell = tk.Frame(pair, bg=PAPER)
            cell.pack(side="left", expand=True, fill="x", padx=(0, 6))
            self.field(cell, k, FIELDS[k] + "  ·  可选")
        bar = tk.Frame(left, bg=PAPER)
        bar.pack(fill="x", pady=(12, 9))
        text(bar, "作业原文", 12, INK, True).pack(side="left")
        self.button(bar, "导入文件", self.import_task, "#edf2fc").pack(side="right")
        self.editor(left, "task")
        tools = tk.Frame(left, bg=PAPER)
        tools.pack(fill="x", pady=(12, 0))
        self.button(tools, "提取题目与样例", lambda: self.parse(False), "#edf2fc").pack(
            side="left"
        )
        self.button(tools, "✦  AI 解析作业", lambda: self.parse(True)).pack(
            side="right"
        )
        specs = [
            ("cases",),
            ("solution", "walkthrough", "flow"),
            ("analysis", "reflection"),
            ("log",),
        ]
        for i, keys in enumerate(specs, 1):
            pane = tk.Frame(self.pages[i], bg=PAPER, padx=22, pady=15)
            pane.pack(fill="both", expand=True)
            if i == 1:
                bar = tk.Frame(pane, bg=PAPER)
                bar.pack(fill="x")
                self.button(bar, "＋ 添加用例", lambda: self.edit_case(None)).pack(
                    side="left"
                )
                self.button(
                    bar, "编辑已有用例", lambda: self.edit_case(0), "#edf2fc"
                ).pack(side="left", padx=10)
                text(
                    pane,
                    "input 是标准输入，expected 是期望输出。省略期望值时仅记录实际输出。",
                    9,
                    MUTED,
                ).pack(anchor="w", pady=8)
            if i == 4:
                self.button(pane, "载入本次 AI 草稿", self.load_draft, "#edf2fc").pack(
                    anchor="e"
                )
            for k in keys:
                label = FIELDS.get(k, "运行日志" if k == "log" else "用例数据")
                self.section(
                    pane, label + ("    /    每行一个步骤" if k == "flow" else "")
                )
                self.editor(pane, k)
        pane = tk.Frame(self.pages[5], bg=PAPER, padx=25, pady=20)
        pane.pack(fill="both", expand=True)
        self.section(pane, "模型连接")
        text(
            pane,
            "支持 Chat Completions 兼容接口。默认连接本机模型，普通报告无需启用 AI。",
            10,
            MUTED,
        ).pack(anchor="w", pady=8)
        for label, var in [
            ("接口根地址（包含 /v1）", self.endpoint),
            ("模型名称", self.model),
            ("API Key（可选，仅本次会话）", self.secret),
        ]:
            self.label(pane, label)
            tk.Entry(
                pane,
                textvariable=var,
                show="*" if var is self.secret else "",
                bg=BG,
                relief="flat",
                fg=INK,
            ).pack(fill="x", ipady=8, pady=(0, 5))
        self.check(pane, "AI 根据运行结果撰写报告", self.ai)
        self.check(pane, "在新报告中重写已填栏目（默认只补空白）", self.replace)
        text(
            pane,
            "本地模式先点击下方启动按钮。密钥与接口不会写入项目文件。\n解析发送题目；撰写还发送源码和前四组运行片段。请先移除敏感数据。",
            10,
            MUTED,
            justify="left",
        ).pack(anchor="w", pady=14)
        from local_ai import Engine

        self.engine = Engine()
        import atexit

        atexit.register(self.engine.stop)
        actions = tk.Frame(pane, bg=PAPER)
        actions.pack(fill="x")
        self.button(actions, "安装 / 启动本地模型", self.boot).pack(side="left")
        self.button(actions, "停止模型", self.stop_model, "#edf2fc").pack(
            side="left", padx=10
        )
        self.button(actions, "返回工作台", lambda: self.select(0), "#edf2fc").pack(
            side="right"
        )
        self.set("cases", json.dumps([{"input": ""}], indent=2))
        self.select(0)
        root.after(75, self.poll)

    def stop_model(self):
        if self.busy:
            return
        self.engine.stop()
        self.status.set("已停止本程序启动的模型")

    def boot(self):
        if self.busy:
            return
        if not mb.askyesno(
            "本地 AI",
            f"启动 Qwen2.5 1.5B（Windows x64）。首次使用从 GitHub 和 Hugging Face 下载约 1.15 GB，保存至 {self.engine.base}。仅监听本机 18082 端口，切换到本机设置将清空当前密钥。继续吗？",
        ):
            return
        self.busy = True
        self.go.configure(state="disabled")

        def job():
            try:
                self.engine.start(lambda s: self.jobs.put(("progress", s)))
                self.jobs.put(("ready", "本地 AI 已就绪"))
            except Exception as e:
                self.jobs.put(("error", str(e)))

        threading.Thread(target=job, daemon=True).start()

    def editor(self, pane, key):
        t = ScrolledText(
            pane,
            wrap="word",
            height=3,
            width=16,
            bg="#f6f8fc",
            fg=INK,
            relief="flat",
            padx=14,
            pady=12,
            undo=True,
            font=("Consolas" if key in ("cases", "log") else FONT, 11),
            spacing2=4,
        )
        t.pack(expand=True, fill="both", pady=(0, 5))
        self.text[key] = t

    def section(self, f, label, n=""):
        bar = tk.Frame(f, bg=PAPER)
        bar.pack(fill="x", pady=(4, 7))
        if n:
            text(bar, n, 10, TEAL, True).pack(side="left", padx=(0, 9))
        text(bar, label, 12, INK, True).pack(side="left")

    def check(self, f, label, v):
        tk.Checkbutton(
            f,
            text=label,
            variable=v,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
            anchor="w",
            cursor="hand2",
        ).pack(fill="x", pady=2)

    def select(self, n):
        for i, p in enumerate(self.pages):
            p.pack_forget()
            self.nav[i].configure(
                bg=TEAL if i == n else NAV, fg="white" if i == n else "#c1cfe6"
            )
        self.pages[n].pack(expand=True, fill="both")
        self.heading.configure(text=self.titles[n])

    def consent(self, what):
        cfg = tuple(x.get().strip() for x in (self.endpoint, self.model, self.secret))
        if not mb.askyesno(
            "确认模型使用范围",
            f"即将发送{what}至以下接口：\n{cfg[0]}\n模型：{cfg[1]}\n请确认内容可共享。远程服务可能计费。继续吗？",
        ):
            return None
        return cfg

    def parse(self, use_ai):
        if self.busy:
            return
        raw = self.get("task")
        cfg = self.consent("作业原文") if use_ai else None
        if use_ai and not cfg:
            return
        self.busy = True
        self.go.configure(state="disabled")
        self.status.set("正在解析作业…")

        def work():
            try:
                self.jobs.put(("parsed", extract(raw, cfg)))
            except Exception as e:
                self.jobs.put(("error", str(e)))

        threading.Thread(target=work, daemon=True).start()

    def preview(self, d):
        self.status.set("解析完成，请核对标题、要求与样例")
        w = tk.Toplevel(self.root)
        w.title("核对解析结果")
        w.configure(bg=PAPER, padx=20, pady=16)
        w.transient(self.root)
        w.grab_set()
        self.section(w, d["title"])
        text(
            w,
            "语言  "
            + d["language"]
            + "    ·    识别到 "
            + str(len(d["cases"]))
            + " 组样例",
            10,
            TEAL,
        ).pack(anchor="w")
        t = ScrolledText(
            w, width=64, height=14, wrap="word", relief="flat", bg=BG, padx=12, pady=10
        )
        t.pack(pady=12)
        t.insert(
            "1.0",
            d["requirements"]
            + "\n\n"
            + json.dumps(d["cases"], ensure_ascii=False, indent=2),
        )
        t.configure(state="disabled")

        def apply():
            self.vars["title"].set(d["title"])
            if d["cases"]:
                self.set("cases", json.dumps(d["cases"], ensure_ascii=False, indent=2))
            self.status.set("已应用标题和识别到的样例，保留作业原文")
            w.destroy()

        self.button(
            w,
            "应用标题，并用识别到的样例替换用例" if d["cases"] else "仅应用标题",
            apply,
        ).pack(side="right")

    def mapping(self):
        p = self.vars["template"].get()
        if not p:
            return mb.showinfo(
                "模板匹配", "当前采用内置 A4 模板。请先选择学校的 DOCX 文件。"
            )
        w = tk.Toplevel(self.root)
        w.title("模板匹配")
        w.configure(bg=PAPER, padx=22, pady=16)
        w.transient(self.root)
        w.grab_set()
        self.section(w, "匹配预览")
        desc = text(
            w,
            inspect_template(p, self.aliases),
            10,
            MUTED,
            wraplength=560,
            justify="left",
        )
        desc.pack(anchor="w", pady=12)
        text(w, "每行填写一条规则，例如  课程设计思路=题目解答", 10, INK).pack(
            anchor="w"
        )
        text(
            w,
            "可选栏目  " + "、".join(FIELDS.values()),
            9,
            MUTED,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=5)
        t = ScrolledText(w, width=62, height=8, bg=BG, relief="flat")
        t.pack(pady=10)
        t.insert("1.0", "\n".join(k + "=" + FIELDS[v] for k, v in self.aliases.items()))

        def update(save):
            names = {v: k for k, v in FIELDS.items()}
            rules = {}
            for row in t.get("1.0", "end").splitlines():
                if not row.strip():
                    continue
                k, _, v = row.partition("=")
                if v.strip() not in names:
                    raise ValueError("请使用列出的栏目名称")
                rules[k.strip()] = names[v.strip()]
            desc.configure(text=inspect_template(p, rules))
            if save:
                self.aliases = rules
                w.destroy()

        self.button(w, "保存到当前项目", lambda: update(True)).pack(side="right")
        self.button(w, "重新预览", lambda: update(False), "#edf2fc").pack(side="left")

    def load_draft(self):
        if not self.last or not (self.last / "draft.json").exists():
            raise ValueError("上次运行没有 AI 草稿")
        if mb.askyesno("载入草稿", "用本次生成的项目替换编辑区内容？请先保存修改。"):
            self.apply(
                json.loads((self.last / "draft.json").read_text(encoding="utf8"))
            )
            self.ai.set(False)
            self.select(2)
