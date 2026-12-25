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
from tkinter.scrolledtext import ScrolledText

from cli import load
from report import generate, read_task
from runner import validate
from studio import INK, NAV, TEAL, Studio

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


class App(Studio):
    def __init__(self, root):
        self.root = root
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
        self.layout(root)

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
            fg=TEAL if bg == "#edf2fc" else "white",
            activebackground="#234ba1",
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
        row = tk.Frame(f, bg="#f2f5fa")
        row.pack(fill="x", pady=1)
        if browse:
            self.button(row, "…", lambda: self.pick(k), NAV).pack(side="right")
        tk.Entry(
            row,
            textvariable=self.vars[k],
            bg="#f2f5fa",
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
        self.mapping()

    def apply(self, d):
        self.aliases = d.get("aliases", {})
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
        self.select(0)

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
        d.update(
            aliases=self.aliases,
            cases=validate(json.loads(self.get("cases"))),
            pdf=self.pdf.get(),
        )
        return d

    def save(self):
        d = self.data()
        p = fd.asksaveasfilename(
            defaultextension=".json", filetypes=[("项目", "*.json")]
        )
        if p:
            if getattr(sys, "frozen", False) and Path(d["source"]).is_relative_to(HOME):
                import uuid

                sample = Path(p).with_name("range-" + uuid.uuid4().hex[:8] + ".cpp")
                sample.write_bytes(Path(d["source"]).read_bytes())
                d["source"] = str(sample)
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
        cfg = self.consent("题目、源码和运行片段") if self.ai.get() else None
        if self.ai.get() and not cfg:
            return
        overwrite = self.replace.get()
        self.busy = True
        self.go.configure(state="disabled")
        self.select(4)
        self.set("log", "")
        shots = self.shots.get()

        def job():
            try:
                out = generate(
                    d,
                    lambda s: self.jobs.put(("log", s)),
                    self.request_capture if shots else None,
                    ai=cfg,
                    overwrite=overwrite,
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
            if kind == "progress":
                self.status.set(obj)
                continue
            if kind == "ready":
                from assistant_ai import DEFAULT

                self.endpoint.set(DEFAULT)
                self.secret.set("")
                self.model.set("local")
                self.busy = False
                self.go.configure(state="normal")
                self.status.set(obj)
                continue
            if kind == "capture":
                text, path, reply = obj
                reply.put(capture(self.root, text, path))
                continue
            if kind in ("error", "done", "parsed"):
                self.busy = False
                self.go.configure(state="normal")
            if kind == "parsed":
                self.preview(obj)
                continue
            if kind == "error":
                self.select(4)
            if kind == "done":
                self.last, pdf = obj
                rec = json.loads(
                    (self.last / "evidence.json").read_text(encoding="utf8")
                )
                obj = "生成完成    ·    " + " / ".join(
                    r["status"] for r in rec["results"][:6]
                )
                if (self.last / "AI-error.txt").exists():
                    obj += " · AI 失败，保留原稿"
                if (self.last / "draft.json").exists():
                    obj += " · AI 草稿待复核"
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
    if sys.argv[1:] in (["--demo", "--trust"], ["--demo", "--trust", "--local-ai"]):
        app.demo()
        root.update()
        data = app.data()
        data.update(output=str(Path.cwd()), pdf=True)
        cfg = None
        if "--local-ai" in sys.argv:
            from assistant_ai import DEFAULT, extract

            app.engine.start(app.status.set)
            cfg = (DEFAULT, "local", "")
            parsed = extract(data["task"], cfg)
            app.status.set(parsed["title"])
        generate(
            data,
            app.status.set,
            lambda text, path: capture(root, text, path),
            ai=cfg,
            overwrite=True,
        )
        app.engine.stop()
        root.destroy()
    else:
        root.mainloop()
