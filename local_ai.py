"""Optional portable llama.cpp runtime. Verified archives only, no system installation."""

import hashlib, os, sys, tempfile, subprocess, time, zipfile
from pathlib import Path
from urllib.request import urlopen, build_opener, ProxyHandler

MODEL = (
    "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf",
    "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
)
ENGINE = (
    "https://github.com/ggml-org/llama.cpp/releases/download/b13710/llama-b13710-bin-win-vulkan-x64.zip",
    "0fc304dd213c509effb10065311497023d1e708f69e0a7aee3a666812d4fd0e4",
)
BASE = (
    Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    / "ReportMaster-AI"
)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(spec, path, notify):
    url, expected = spec
    if path.is_file():
        if digest(path) == expected:
            return
        raise RuntimeError(path.name + " 校验不通过，请移走损坏的文件再试")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            with urlopen(url, timeout=90) as resp:
                while chunk := resp.read(1024 * 1024):
                    stream.write(chunk)
                    notify(f"下载 {path.name}   ·   {stream.tell() // 1048576} MiB")
            stream.close()
            if digest(temp) != expected:
                raise RuntimeError("下载文件校验失败")
            temp.replace(path)
        finally:
            stream.close()
            temp.unlink(missing_ok=True)


class Engine:
    def __init__(self, base=BASE):
        self.base = base
        self.process = None
        self.folder = None

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None
        if self.folder:
            self.folder.cleanup()
            self.folder = None

    def start(self, notify):
        if sys.platform != "win32":
            raise RuntimeError("内置启动器仅支持 Windows x64，其他平台请填写兼容接口")
        if self.process and self.process.poll() is None:
            return
        self.stop()
        self.base.mkdir(exist_ok=True, parents=True)
        engine = self.base / "llama.zip"
        model = self.base / "model.gguf"
        notify("检查本地模型与运行时")
        fetch(ENGINE, engine, notify)
        fetch(MODEL, model, notify)
        notify("正在加载 Qwen2.5 1.5B")
        self.folder = tempfile.TemporaryDirectory(prefix="report-ai-")
        work = Path(self.folder.name)
        try:
            with zipfile.ZipFile(engine) as z:
                z.extractall(work)
            server = next(work.rglob("llama-server.exe"))
            with (self.base / "server.log").open("wb") as log:
                self.process = subprocess.Popen(
                    [
                        str(server),
                        "-m",
                        str(model),
                        "-a",
                        "local",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "18082",
                        "-c",
                        "12288",
                        "-np",
                        "1",
                        "--offline",
                        "--no-webui",
                        "--no-mmproj",
                    ],
                    stdout=log,
                    stderr=log,
                    stdin=subprocess.DEVNULL,
                    cwd=server.parent,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            client = build_opener(ProxyHandler({}))
            for _ in range(150):
                time.sleep(0.4)
                if self.process.poll() is not None:
                    break
                try:
                    with client.open("http://127.0.0.1:18082/health", timeout=1) as r:
                        if r.status == 200 and self.process.poll() is None:
                            return
                except OSError:
                    pass
            raise RuntimeError(
                "模型未能启动，请检查端口 18082、显卡驱动和 ReportMaster-AI/server.log"
            )
        except Exception:
            self.stop()
            raise
