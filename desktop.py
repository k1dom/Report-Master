import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog as fd
from tkinter import messagebox as mb
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from cli import load
from report import FIELDS, generate, inspect_template, read_task
from runner import validate

NAV = "#102b38"
TEAL = "#08786b"
BG = "#f0f4f5"
INK = "#173648"
HOME = Path(__file__).resolve().parent


def snap(win):
    import ctypes

    from PIL import ImageGrab

    win.update_idletasks()
    hwnd = ctypes.windll.user32.GetAncestor(win.winfo_id(), 2)
    return ImageGrab.grab(window=hwnd)


def capture(root, text, path):
    if (
        os.name != "nt"
        or len(text.splitlines()) > 18
        or max(map(len, text.splitlines()), default=0) > 64
    ):
        return False
    w = tk.Toplevel(root)
    w.overrideredirect(True)
    w.configure(bg=NAV)
    try:
        w.geometry("+80+80")
        tk.Label(
            w,
            text="  REPORT MASTER     /     RUN LOG",
            font=("Consolas", 12, "bold"),
            fg="#66e2c5",
            bg=NAV,
            anchor="w",
            pady=9,
        ).pack(fill="x")
        tk.Label(
            w,
            text=text,
            font=("Consolas", 12),
            fg="white",
            bg=NAV,
            justify="left",
            anchor="w",
            padx=22,
            pady=12,
        ).pack(fill="x")
        w.update_idletasks()
        w.geometry(f"{max(720, w.winfo_reqwidth())}x{w.winfo_reqheight()}")
        w.update()
        im = snap(w)
        if not im.getbbox() or im.getextrema()[0][1] < 175:
            return False
        im.save(path)
        return True
    except Exception:
        return False
    finally:
        w.destroy()


class App:
    def __init__(self, root):
        self.root = root
        root.title("Report Master  ·  实验报告工作台")
        root.configure(bg=BG)
        root.geometry("1080x740")
        root.minsize(860, 640)
        root.option_add("*Font", ("Microsoft YaHei UI", 10))
        self.vars = {
            k: tk.StringVar()
            for k in ("title", "name", "student_id", "source", "template", "output")
        }
        self.vars["output"].set(str(Path.home() / "Documents" / "ReportMaster"))
        self.pdf = tk.BooleanVar()
        self.shots = tk.BooleanVar(value=os.name == "nt")
        self.status = tk.StringVar(
            value="准备就绪    ·    可以先载入示例，体验完整流程"
        )
        self.last = None
        self.jobs = queue.Queue()
        self.busy = False
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            padding=(13, 9),
            background=BG,
            foreground=INK,
            font=("Microsoft YaHei UI", 10),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", TEAL)],
            foreground=[("selected", "white")],
        )
        top = tk.Frame(root, bg=NAV)
        top.pack(fill="x")
        tk.Label(
            top, text="  R / M", font=("Consolas", 18, "bold"), fg="#5ee2c0", bg=NAV
        ).pack(side="left", padx=10, pady=16)
        tk.Label(
            top, text="Report Master", font=("Segoe UI", 17, "bold"), fg="white", bg=NAV
        ).pack(side="left")
        for title, cmd in [
            ("保存项目", self.save),
            ("打开项目", self.open),
            ("载入示例", self.demo),
        ]:
            self.button(top, title, cmd, "#214453").pack(side="right", padx=7, pady=12)
        bottom = tk.Frame(root, bg="white")
        bottom.pack(side="bottom", fill="x")
        self.go = self.button(bottom, "  运行并生成报告  →  ", self.start)
        self.go.pack(side="right", padx=16, pady=14)
        self.button(bottom, "打开目录", self.reveal, NAV).pack(side="right")
        tk.Label(
            bottom,
            textvariable=self.status,
            bg="white",
            fg=TEAL,
            anchor="w",
            wraplength=480,
            justify="left",
        ).pack(side="left", padx=20)
        body = tk.Frame(root, bg=BG)
        body.pack(expand=True, fill="both", padx=20, pady=18)
        left = tk.Frame(body, bg="white", padx=18, pady=14, width=350)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.label(left, "01    实验与文件", True)
        self.field(left, "title", "实验名称")
        pair = tk.Frame(left, bg="white")
        pair.pack(fill="x")
        for k in ["name", "student_id"]:
            cell = tk.Frame(pair, bg="white")
            cell.pack(side="left", expand=True, fill="x")
            self.field(cell, k, FIELDS[k])
        for key, label in [
            ("source", "单文件源码"),
            ("template", "Word 模板  ·  可选"),
            ("output", "输出位置"),
        ]:
            self.field(left, key, label, True)
        self.button(left, "检查模板匹配", self.inspect, NAV).pack(anchor="w", pady=9)
        for text, v in [
            ("导出 PDF（Word / LibreOffice）", self.pdf),
            ("截取运行日志窗口（Windows）", self.shots),
        ]:
            tk.Checkbutton(
                left,
                text=text,
                variable=v,
                bg="white",
                activebackground="white",
                fg=INK,
            ).pack(anchor="w")
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", expand=True, fill="both", padx=(18, 0))
        self.tabs = ttk.Notebook(right)
        self.tabs.pack(expand=True, fill="both")
        self.text = {}
        for tab, keys in [
            ("02   题目", ["task"]),
            ("03   用例", ["cases"]),
            ("04   解答", ["solution", "walkthrough", "flow"]),
            ("05   分析", ["analysis", "reflection"]),
            ("日志", ["log"]),
        ]:
            frame = tk.Frame(self.tabs, bg="white", padx=16, pady=12)
            self.tabs.add(frame, text=tab)
            if tab.startswith("02"):
                self.button(
                    frame, "导入要求   TXT / MD / DOCX / PDF", self.import_task
                ).pack(anchor="w", pady=6)
            if "cases" in keys:
                self.label(
                    frame, "逐条编辑，或直接修改下方 JSON 数组。未填预期时仅记录输出。"
                )
                bar = tk.Frame(frame, bg="white")
                bar.pack(fill="x")
                self.button(bar, "＋ 添加用例", lambda: self.edit_case(None)).pack(
                    side="left"
                )
                self.button(bar, "编辑已有用例", lambda: self.edit_case(0), NAV).pack(
                    side="left", padx=8
                )
            for k in keys:
                label = FIELDS.get(k, "运行记录" if k == "log" else "测试用例")
                self.label(
                    frame, label + ("   ·   每行一个步骤" if k == "flow" else ""), True
                )
                t = ScrolledText(
                    frame,
                    wrap="word",
                    height=3,
                    width=20,
                    bg="#f6f9fa",
                    fg=INK,
                    relief="flat",
                    padx=12,
                    pady=10,
                    undo=True,
                    font=("Consolas" if k == "cases" else "Microsoft YaHei UI", 11),
                )
                t.pack(expand=True, fill="both", pady=(0, 5))
                self.text[k] = t
        self.set("cases", json.dumps([{"input": ""}], indent=2))
        root.after(75, self.poll)

    def label(self, f, text, strong=False):
        tk.Label(
            f,
            text=text,
            fg=INK if strong else "#486473",
            bg="white",
            font=(
                "Microsoft YaHei UI",
                11 if strong else 9,
                "bold" if strong else "normal",
            ),
        ).pack(anchor="w", pady=(7, 3))

    def button(self, f, text, cmd, bg=TEAL):
        return tk.Button(
            f,
            text=text,
            command=lambda: self.safe(cmd),
            bg=bg,
            fg="white",
            activebackground="#16535c",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=5,
        )

    def safe(self, cmd):
        try:
            cmd()
        except Exception as e:
            mb.showerror("Report Master", str(e))

    def field(self, f, k, label, browse=False):
        self.label(f, label)
        row = tk.Frame(f, bg="#eff4f6")
        row.pack(fill="x", pady=1)
        if browse:
            self.button(row, "…", lambda: self.pick(k), NAV).pack(side="right")
        tk.Entry(
            row,
            textvariable=self.vars[k],
            bg="#eff4f6",
            fg=INK,
            relief="flat",
            width=10,
        ).pack(side="left", fill="x", expand=True, padx=7, ipady=6)

    def pick(self, k):
        p = (
            fd.askdirectory()
            if k == "output"
            else fd.askopenfilename(
                filetypes=[
                    (
                        "文件",
                        "*.docx" if k == "template" else "*.py *.c *.cpp *.cc *.java",
                    )
                ]
            )
        )
        if p:
            self.vars[k].set(p)

    def set(self, k, text):
        t = self.text[k]
        t.delete("1.0", "end")
        t.insert("1.0", text)

    def get(self, k):
        return self.text[k].get("1.0", "end-1c")

    def edit_case(self, index):
        cases = json.loads(self.get("cases"))
        if index is not None:
            from tkinter.simpledialog import askinteger

            num = askinteger(
                "选择用例",
                "用例编号（从 1 开始）",
                minvalue=1,
                maxvalue=len(cases),
                parent=self.root,
            )
            if num is None:
                return
            index = num - 1
        c = {} if index is None else cases[index]
        w = tk.Toplevel(self.root)
        w.title("测试用例")
        w.configure(bg="white", padx=18, pady=14)
        w.transient(self.root)
        w.grab_set()
        fields = {}
        for key, title in [
            ("name", "名称（可选）"),
            ("input", "标准输入"),
            ("expected", "期望输出（留空则不校验）"),
        ]:
            self.label(w, title)
            t = ScrolledText(
                w, height=1 if key == "name" else 6, width=54, font=("Consolas", 11)
            )
            t.insert("1.0", c.get(key, ""))
            t.pack()
            fields[key] = t

        def save():
            item = {k: t.get("1.0", "end-1c") for k, t in fields.items()}
            if not item["expected"]:
                item.pop("expected")
            if index is None:
                cases.append(item)
            else:
                cases[index] = item
            self.set("cases", json.dumps(cases, ensure_ascii=False, indent=2))
            w.destroy()

        self.button(w, "保存用例", save).pack(pady=8)

    def import_task(self):
        p = fd.askopenfilename(filetypes=[("题目", "*.txt *.md *.docx *.pdf")])
        if p:
            self.set("task", read_task(p))

    def inspect(self):
        p = self.vars["template"].get()
        mb.showinfo("模板匹配", inspect_template(p) if p else "当前采用内置 A4 模板")

    def apply(self, d):
        for k, v in self.vars.items():
            v.set(d.get(k, ""))
        for k in self.text:
            self.set(
                k,
                d.get(k, "")
                if k != "cases"
                else json.dumps(d[k], ensure_ascii=False, indent=2),
            )
        self.pdf.set(d.get("pdf", False))
        self.tabs.select(0)

    def demo(self):
        d = load(HOME / "examples" / "demo.json")
        d["output"] = self.vars["output"].get()
        self.apply(d)
        self.status.set("示例已就绪    ·    需要 g++，可在用例页查看两组输入")

    def open(self):
        p = fd.askopenfilename(filetypes=[("项目", "*.json")])
        if p:
            self.apply(load(p))

    def data(self):
        d = {k: v.get().strip() for k, v in self.vars.items()}
        d.update({k: self.get(k) for k in self.text if k not in ("log", "cases")})
        d.update(cases=validate(json.loads(self.get("cases"))), pdf=self.pdf.get())
        return d

    def save(self):
        d = self.data()
        p = fd.asksaveasfilename(
            defaultextension=".json", filetypes=[("项目", "*.json")]
        )
        if p:
            Path(p).write_text(
                json.dumps(d, ensure_ascii=False, indent=2), encoding="utf8"
            )

    def reveal(self):
        if not self.last:
            raise ValueError("尚未生成报告")
        if os.name == "nt":
            os.startfile(self.last)
        else:
            subprocess.Popen(
                ["open" if sys.platform == "darwin" else "xdg-open", str(self.last)]
            )

    def start(self):
        d = self.data()
        if not all(d[k] for k in ("title", "source", "output")):
            raise ValueError("请填写实验名称、源码与输出位置")
        if not mb.askyesno(
            "确认运行可信代码",
            f"即将以当前用户权限执行以下源码，无沙箱隔离。请仅使用已检查的源码和可信模板。\n\n{d['source']}\n\n继续吗？",
        ):
            return
        self.busy = True
        self.go.configure(state="disabled")
        self.tabs.select(4)
        self.set("log", "")
        shots = self.shots.get()

        def job():
            try:
                out = generate(
                    d,
                    lambda s: self.jobs.put(("log", s)),
                    self.request_capture if shots else None,
                )
                self.jobs.put(("done", (out, d["pdf"])))
            except Exception as e:
                self.jobs.put(("error", str(e)))

        threading.Thread(target=job, daemon=True).start()

    def request_capture(self, text, path):
        reply = queue.Queue()
        self.jobs.put(("capture", (text, path, reply)))
        return reply.get(timeout=20)

    def poll(self):
        while not self.jobs.empty():
            kind, obj = self.jobs.get()
            if kind == "capture":
                text, path, reply = obj
                reply.put(capture(self.root, text, path))
                continue
            if kind in ("error", "done"):
                self.busy = False
                self.go.configure(state="normal")
            if kind == "done":
                self.last, pdf = obj
                rec = json.loads(
                    (self.last / "evidence.json").read_text(encoding="utf8")
                )
                obj = "生成完成    ·    " + " / ".join(
                    r["status"] for r in rec["results"][:6]
                )
                if pdf and not (self.last / "report.pdf").exists():
                    obj += "   ·   PDF 导出失败"
            self.text["log"].insert("end", obj + "\n\n")
            self.text["log"].see("end")
            self.status.set(obj[:55])
        self.root.after(75, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: mb.showinfo("请稍候", "任务进行中") if app.busy else root.destroy(),
    )
    if sys.argv[1:] == ["--demo", "--trust"]:
        app.demo()
        root.update()
        data = app.data()
        data.update(output=str(Path.cwd()), pdf=True)
        generate(data, app.status.set, lambda text, path: capture(root, text, path))
        root.destroy()
    else:
        root.mainloop()
