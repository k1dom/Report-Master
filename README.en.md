# Report Master

[中文](README.md) · [Windows x64](https://github.com/k1dom/Report-Master/releases/latest/download/Report-Master.exe) · [Sample PDF](docs/sample.pdf) · [Template](examples/template.docx)

Turn a trusted program, its test cases and a school Word template into an editable programming lab report. The desktop app and report labels are currently in Chinese. Local operation requires no cloud account.

## Run from source

Use Python 3.11–3.13 and install the compiler or interpreter for your submissions. Tk is required for the desktop UI.

    python -m pip install -r requirements.txt
    python desktop.py
    python cli.py examples/template.docx --inspect
    python cli.py examples/demo.json --trust --output reports
    python -m unittest -v

Review code before passing --trust. Execution runs with your permissions without sandboxing. Use only trusted templates. The example requires g++ with C++20. Single-file C17, Java and Python programs are also supported. For optional --pdf export install LibreOffice with soffice on PATH or Microsoft Word on Windows.

Copy examples/demo.json to create a project. File paths resolve relative to the project JSON. Add template to point to a DOCX file. Each test takes input and optional expected strings. Missing expectations are explicitly marked unverified. The CLI returns 3 for failed or unverified tests, 2 for argument or PDF export errors.

Outputs include report.docx, optional report.pdf, per-case transcripts, review.md and evidence.json with source, digest and execution results. Windows desktop mode can capture the app's own short log windows. CLI uses plain text. Review the contents before sharing. Provide explanations and worked examples yourself or follow SKILL.md with an agent. The optional Windows launcher downloads a verified llama.cpp runtime and Qwen2.5 1.5B weights (about 1.15 GB) next to the EXE. Start it in the model settings panel. Review AI-generated calculations before use.


## v0.2

Use the assignment preview to extract labeled examples, or opt into model-assisted parsing. Save custom heading aliases with a project. DOCX tables with an empty cell next to a recognized label are supported. AI writing fills empty sections by default. Review draft.json before regenerating.

    python cli.py examples/assignment.md --parse
    python cli.py examples/demo.json --trust --ai --rewrite --output reports

Configure REPORT_MASTER_URL, REPORT_MASTER_MODEL and REPORT_MASTER_KEY for a JSON-capable Chat Completions endpoint. The default server is local on port 18082. With --ai, parsing sends assignment text. Writing also sends source and up to four case excerpts. Remote providers require HTTPS and may charge for requests. No credentials are stored in a project. Exit 4 means AI failed and the original report was retained.
