# Report Master

[![Report pipeline](https://github.com/k1dom/Report-Master/actions/workflows/tests.yml/badge.svg)](https://github.com/k1dom/Report-Master/actions/workflows/tests.yml)　[English](README.en.md)　[下载 Windows 便携版](https://github.com/k1dom/Report-Master/releases/latest/download/Report-Master.exe)　[查看示例报告](docs/sample.pdf)　[获取 Word 模板](examples/template.docx)

**把源码、测试用例和学校的 Word 模板放在一起，生成一份可以逐条核对的实验报告。**

改完代码后，点一次「运行并生成报告」就能重新编译、比对输出、更新运行截图和文档。每次运行单独存档，方便找回修改前的结果。默认在本机处理。可选本地 AI，无需账号或 API Key。

![桌面版载入区间查询实验](docs/desktop.png)

示例 PDF 来自本机实际运行，AI 初稿经人工复核，补充了复杂度并修订心得。

## v0.2 · 从作业原文开始

1. 在「题目与文件」里导入[示例题目](examples/assignment.md)或粘贴作业。点「提取题目与样例」即可离线识别常见的中英文输入输出标题。点「AI 解析作业」可梳理小题、语言和限制。先核对预览，再决定是否替换标题与用例。原题保持不变。
2. 选择可信源码和学校 DOCX 模板。点「检查模板与自定义匹配」查看匹配项与文末追加项。在空白右邻单元格填写对应值，保留左边的标签。可输入「本次实训方法=题目解答」建立专属匹配规则，再保存项目供下次使用。
3. 开启 AI 撰写后，程序先编译、运行，再分别请求样例推演和解题草稿。流程图由输入、处理、输出三步组成。用例结论和首个差异行由程序计算。默认只补空白，已填写的示例请在「模型设置」选择重写再体验。
4. 在「运行记录」点「载入本次 AI 草稿」，核对、修改，再重新生成。载入后自动关闭 AI 撰写。每份 draft.json 都可作为项目打开，含本地路径和个人填写的内容，请勿直接公开。

### 用真实计算步骤核对推演

示例程序用标准错误流输出以 `[trace] ` 开头的计算步骤，这些行不参与标准输出比对。AI 模式在首组通过时优先采用这些步骤。没有标记时，模型尝试推演，若首组已通过但模型结论与截取的输出无法逐项匹配，报告会提示人工补充。结论一致也不代表所有中间过程正确。标记内容由运行程序提供，请复核。

### 模型选择与隐私

Windows x64 用户可打开「模型设置 → 安装 / 启动本地模型」。首次从 [Hugging Face](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) 和 [GitHub](https://github.com/ggml-org/llama.cpp) 下载约 1.15 GB 的 Qwen2.5 1.5B Q4_K_M 和 llama.cpp Vulkan 运行时，校验后存入程序旁的 ReportMaster-AI 文件夹。请放在可写位置。需要可用的 Vulkan 驱动和足够内存。模型监听 127.0.0.1:18082，其他本机进程也可访问。退出时关闭本程序启动的服务。下次使用需点启动，已缓存文件会复用。模型文件不随 EXE 分发。

也可填写支持 JSON 模式的 Chat Completions 兼容接口、模型名和密钥。远程接口要求 HTTPS。默认模型名 local 用于内置服务，其他服务请填实际模型名。密钥只在会话中使用，项目文件无法配置接口。

解析请求最多包含题目前 10000 个字符。撰写请求包含标题、题目前 3000 字符、源码前 5500 字符、前四组用例的输入、期望、实际输出、状态及错误片段（每项最多 420 字符）。材料中可能含隐私，请在确认发送前检查。模型会出错，尤其是手算与复杂度。检查 review.md 和原始记录；调用失败时保留已有内容并输出 AI-error.txt。

## 第一次运行

1. 下载 Windows x64 便携版，双击启动。程序未做代码签名，发布页提供 SHA-256。桌面本身不要求安装 Python。
2. 点击「载入示例」。示例用 C++20 实现区间求和，需要 PATH 上有 g++。没有 g++ 时可以换成自己的 Python 程序和对应测试数据。
3. 在「用例」页选择「编辑已有用例」。试着把第一组期望输出中的 4 改成 5，再运行，观察报告中的差异。改回 4 再运行，对照两次输出。
4. 需要 PDF 时勾选导出。运行后点击「打开目录」，先看 review.md，再打开 report.docx。

**仅运行可信的代码和模板。** 程序以当前用户权限运行。临时工作目录、超时和输出限制无法隔离恶意代码。报告与证据含源码、测试输入和可能的个人信息，请检查后再分享。

## 换成自己的实验

| 输入 | 支持范围 |
| --- | --- |
| 题目 | 粘贴文本，或提取 TXT、Markdown、DOCX 正文与表格、文字型 PDF。扫描件需先 OCR |
| 单文件源码 | C17 用 gcc，C++20 用 g++，Java 用 javac 和 java，Python 用 python 或 python3。工具链需自行加入 PATH |
| 用例 | 表单或 JSON。标准输入，期望输出可选。支持 1 至 50 组 |
| Word 模板 | 可不选。支持 DOCX 正文及表格。旧版 DOC 请先另存为 DOCX |
| 导出 | 可编辑 Word。PDF 需要 PATH 中的 LibreOffice soffice 或 Windows 桌面版 Microsoft Word |

程序按 UTF-8 写入标准输入。比对时统一 CRLF，允许末尾相差一个换行，其余空格保留。未提供 expected 的用例标为「未校验」。要校验空输出，请在 JSON 中明确写入空字符串。超时默认每组 5 秒，编译 45 秒，每路输出最多保留约 256 KiB。仅支持标准输入输出与单文件源码，不支持包声明、多文件工程或交互判题。各用例启动独立进程，共用本轮临时目录。

### 模板怎么填

先点击「检查模板匹配」。程序优先处理占位符，其次识别独立的中文标题，例如“一、实验要求”“实验结果”“实验心得”。无法匹配的正文栏目会追加到末尾。对固定表格建议使用[示例模板](examples/template.docx)中的方式。

| 位置 | 标记 |
| --- | --- |
| 基本信息 | `{{title}}`、`{{name}}`、`{{student_id}}` |
| 内容 | `{{task}}`、`{{solution}}`、`{{walkthrough}}` |
| 单独占一段 | `{{flow}}`、`{{code}}`、`{{results}}` |
| 分析 | `{{analysis}}`、`{{reflection}}` |

段落内替换沿用首个文字片段的样式。请把图片与标记分开，不处理文本框或页眉页脚中的占位符。复杂合并表格、固定行高、长代码可能需要手动调整。程序流程按每行一步生成可编辑的顺序图，分支条件需自行写明。

### 每次生成能拿到什么

- report.docx 与可选 report.pdf。PDF 转换失败时保留 Word 和 PDF-error.txt。
- case-01.txt 等运行记录。Windows 桌面版可截取本工具的运行日志窗口，不抓整个桌面。长输出、截图失败或命令行模式使用文本，报告正文每组最多显示 4000 字符。
- evidence.json 保存源码、SHA-256、编译结果、输入、期望值、实际输出、退出码、耗时和差异。耗时含进程启动时间。
- review.md 列出尚需补充的栏目和人工检查项。可手写正文、使用内置 AI 或交给配套 Skill。

## 给 Codex 等智能体使用

下载整个仓库，让智能体读取 [SKILL.md](SKILL.md) 并按其中步骤工作。使用智能体时，材料处理范围取决于你所选的服务。可直接使用这段提示词：

> 请按 Report Master 的 SKILL.md 处理我提供的实验要求、可信源码和模板。逐题解答，手算样例，补充边界测试，实际运行，保留输出差异，最后检查 Word 和 PDF。姓名和学号留空。

## 源码运行与批处理

建议 Python 3.11–3.13，桌面版需要 Tk。以下命令从仓库根目录执行。

```sh
python -m pip install -r requirements.txt
python desktop.py
python cli.py examples/assignment.md --parse
python cli.py examples/template.docx --inspect
python cli.py examples/demo.json --trust --output reports
python -m unittest -v
```

复制 [demo.json](examples/demo.json) 即可维护一个实验。项目文件中的路径相对该文件解析。可添加 template、name、student_id、timeout、pdf 及 task_file，task_file 会覆盖 task。--output 相对当前目录解析。CLI 退出码 0 表示全部通过，2 表示参数错误或 PDF 导出失败，3 表示存在未通过或未校验的用例。其他异常一般返回 1。

Windows 构建便携版可运行 `python -m pip install pyinstaller`，再运行 `python -m PyInstaller Report-Master.spec`。仅在已审阅内置示例后，用 `Report-Master.exe --demo --trust` 在当前目录跑一次打包验收。

工作流设计参考了 [PPT Master](https://github.com/hugohe3/ppt-master) 对模板、分阶段处理和原生可编辑文档的重视。Report Master 独立实现，专注编程实验。


### 命令行 AI 模式

使用环境变量 REPORT_MASTER_URL、REPORT_MASTER_MODEL、REPORT_MASTER_KEY 配置模型。默认连接已启动的本地服务。仅在允许发送上述内容时添加 --ai。

    python cli.py examples/assignment.md --parse --ai
    python cli.py examples/demo.json --trust --ai --rewrite --output reports

--rewrite 允许覆盖新报告中的已有栏目，原项目文件保持不变。AI 失败返回 4。仅 Windows 便携版可使用 Report-Master.exe --demo --trust --local-ai 自测，这会在缺少模型时下载，并在当前目录输出报告。
