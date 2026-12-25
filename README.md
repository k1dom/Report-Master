# Report Master

[![Report pipeline](https://github.com/k1dom/Report-Master/actions/workflows/tests.yml/badge.svg)](https://github.com/k1dom/Report-Master/actions/workflows/tests.yml)　[English](README.en.md)　[下载 Windows 便携版](https://github.com/k1dom/Report-Master/releases/latest/download/Report-Master.exe)　[查看两页报告](docs/sample.pdf)　[获取 Word 模板](examples/template.docx)

**把源码、测试用例和学校的 Word 模板放在一起，生成一份可以逐条核对的实验报告。**

改完代码后，点一次「运行并生成报告」就能重新编译、比对输出、更新运行截图和文档。每次运行单独存档，方便找回修改前的结果。桌面程序离线工作，无需账号或 API Key。

![桌面版载入区间查询实验](docs/desktop.png)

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
- review.md 列出尚需补充的栏目和人工检查项。程序自动汇总测试结果，题目解答、样例推演和心得由用户或配套 AI 工作流提供。

## 给 Codex 等智能体使用

下载整个仓库，让智能体读取 [SKILL.md](SKILL.md) 并按其中步骤工作。使用智能体时，材料处理范围取决于你所选的服务。可直接使用这段提示词：

> 请按 Report Master 的 SKILL.md 处理我提供的实验要求、可信源码和模板。逐题解答，手算样例，补充边界测试，实际运行，保留输出差异，最后检查 Word 和 PDF。姓名和学号留空。

## 源码运行与批处理

建议 Python 3.11–3.13，桌面版需要 Tk。以下命令从仓库根目录执行。

```sh
python -m pip install -r requirements.txt
python desktop.py
python cli.py examples/template.docx --inspect
python cli.py examples/demo.json --trust --output reports
python -m unittest -v
```

复制 [demo.json](examples/demo.json) 即可维护一个实验。项目文件中的路径相对该文件解析。可添加 template、name、student_id、timeout、pdf 及 task_file，task_file 会覆盖 task。--output 相对当前目录解析。CLI 退出码 0 表示全部通过，2 表示参数错误或 PDF 导出失败，3 表示存在未通过或未校验的用例。其他异常一般返回 1。

Windows 构建便携版可运行 `python -m pip install pyinstaller`，再运行 `python -m PyInstaller Report-Master.spec`。仅在已审阅内置示例后，用 `Report-Master.exe --demo --trust` 在当前目录跑一次打包验收。

工作流设计参考了 [PPT Master](https://github.com/hugohe3/ppt-master) 对模板、分阶段处理和原生可编辑文档的重视。Report Master 独立实现，专注编程实验。
