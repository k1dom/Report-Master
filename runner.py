"""Run one trusted, standalone source file in a fresh working directory."""

import difflib
import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

LIMIT = 256 * 1024
LANG = {
    ".cpp": ("g++", "-std=c++20"),
    ".cc": ("g++", "-std=c++20"),
    ".c": ("gcc", "-std=c17"),
    ".java": ("javac", "-encoding", "UTF-8"),
    ".py": ("python",),
}


def decode(raw):
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        return raw.decode("gb18030", errors="replace")


def execute(args, folder, stdin, timeout):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    start = time.monotonic()
    with tempfile.TemporaryFile() as inp:
        inp.write(stdin.encode())
        inp.seek(0)
        p = subprocess.Popen(
            args,
            cwd=folder,
            stdin=inp,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=flags,
            start_new_session=os.name != "nt",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        buffers = [bytearray(), bytearray()]
        overflow = threading.Event()

        def read(pipe, buf):
            with pipe:
                while chunk := pipe.read1(8192):
                    buf.extend(chunk[: LIMIT + 1 - len(buf)])
                    if len(buf) > LIMIT:
                        overflow.set()
                        break

        threads = [
            threading.Thread(target=read, args=pair, daemon=True)
            for pair in zip([p.stdout, p.stderr], buffers)
        ]
        for t in threads:
            t.start()
        reason = ""
        while p.poll() is None or any(t.is_alive() for t in threads):
            if overflow.is_set() or time.monotonic() - start > timeout:
                reason = "输出超限" if overflow.is_set() else "超时"
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/T", "/F", "/PID", str(p.pid)],
                        capture_output=True,
                        creationflags=flags,
                    )
                else:
                    import signal

                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if p.poll() is None:
                    p.kill()
                break
            time.sleep(0.01)
        p.wait()
        for t in threads:
            t.join(0.5)
        if overflow.is_set():
            reason = "输出超限"
        return dict(
            stdout=decode(buffers[0]).replace("\r\n", "\n"),
            stderr=decode(buffers[1]).replace("\r\n", "\n"),
            exit_code=p.returncode,
            ms=round((time.monotonic() - start) * 1000),
            reason=reason,
        )


def validate(cases):
    if not isinstance(cases, list) or not 1 <= len(cases) <= 50:
        raise ValueError("需要 1–50 个 JSON 测试用例")
    for c in cases:
        if (
            not isinstance(c, dict)
            or set(c) - {"input", "expected", "name"}
            or "input" not in c
            or not all(isinstance(v, str) for v in c.values())
        ):
            raise ValueError("每项须包含字符串 input，可选字符串 expected 和 name")
    return cases


def run(source, cases, notify=print, timeout=5):
    validate(cases)
    if not isinstance(timeout, (int, float)) or not 0 < timeout <= 60:
        raise ValueError("timeout 应在 0 至 60 秒之间")
    src = Path(source).resolve()
    ext = src.suffix.lower()
    if ext not in LANG:
        raise ValueError("仅支持单文件 C / C++ / Java / Python")
    raw = src.read_bytes()
    if len(raw) > 512 * 1024:
        raise ValueError("源码超过 512 KiB")

    def tool(name):
        path = shutil.which(name)
        if not path:
            raise RuntimeError("找不到 " + name + "，请安装后添加到 PATH")
        return str(Path(path).resolve())

    with tempfile.TemporaryDirectory(prefix="report-") as tmp:
        folder = Path(tmp)
        name = src.name if ext == ".java" else "main" + ext
        (folder / name).write_bytes(raw)
        compiler, *opts = LANG[ext]
        build = None
        if ext == ".py":
            args = [tool("python" if os.name == "nt" else "python3"), name]
        else:
            notify("正在编译 " + src.name)
            exe = folder / "app.exe"
            cmd = [tool(compiler), *opts, name]
            if ext == ".java":
                args = [tool("java"), "-Dfile.encoding=UTF-8", "-cp", ".", src.stem]
            else:
                cmd += ["-o", str(exe)]
                if ext == ".c" and os.name != "nt":
                    cmd.append("-lm")
                args = [str(exe)]
            build = execute(cmd, folder, "", 45)
            if build["exit_code"] or build["reason"]:
                raise RuntimeError(
                    "编译失败 " + build["reason"] + "\n" + build["stderr"][:4000]
                )
        results = []
        for i, c in enumerate(cases, 1):
            notify(f"运行用例 {i} / {len(cases)}")
            r = execute(args, folder, c["input"], timeout)
            status = r["reason"] or ("运行错误" if r["exit_code"] else "未校验")
            if status == "未校验" and "expected" in c:
                a, b = [
                    s.replace("\r\n", "\n").removesuffix("\n")
                    for s in (c["expected"], r["stdout"])
                ]
                status = "通过" if a == b else "不一致"
                if a != b:
                    r["diff"] = "\n".join(
                        difflib.unified_diff(
                            a.split("\n"),
                            b.split("\n"),
                            "expected",
                            "actual",
                            lineterm="",
                        )
                    )
            results.append({**c, **r, "status": status})
        return dict(
            source=src.name,
            sha256=hashlib.sha256(raw).hexdigest(),
            code=decode(raw),
            compiler=compiler,
            build=build,
            results=results,
        )


def transcript(i, r):
    lines = [
        f"#{i:02}  {r.get('name', '')}    {r['status']}    {r['ms']} ms    exit {r['exit_code']}"
    ]
    for k, title in [
        ("input", "stdin"),
        ("stdout", "stdout"),
        ("stderr", "stderr"),
        ("expected", "expected"),
        ("diff", "diff"),
    ]:
        if k in r and (r[k] or k in ("input", "stdout", "expected")):
            lines.extend(["─ " + title + " ─", r[k].removesuffix("\n") or "（空）"])
    return "\n".join(lines)
