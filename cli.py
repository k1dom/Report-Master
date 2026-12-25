import argparse
import json
from pathlib import Path

from report import generate, inspect_template, read_task


def load(path):
    p = Path(path).resolve()
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    for key in ["source", "output", "template", "task_file"]:
        if data.get(key):
            data[key] = str((p.parent / data[key]).resolve())
    if data.get("task_file"):
        data["task"] = read_task(data["task_file"])
    return data


def main():
    parser = argparse.ArgumentParser(
        description="Report Master | trusted single-file programs only"
    )
    parser.add_argument("project", type=Path)
    parser.add_argument(
        "--trust",
        action="store_true",
        help="execute reviewed local code without sandboxing",
    )
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--output")
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="inspect a docx template without execution",
    )
    parser.add_argument(
        "--parse",
        action="store_true",
        help="extract assignment as JSON without execution",
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        help="send assignment and, when running, source and test excerpts to configured model",
    )
    parser.add_argument(
        "--rewrite",
        action="store_true",
        help="replace filled sections in generated copy",
    )
    args = parser.parse_args()
    from assistant_ai import extract, settings

    ai = settings() if args.ai else None
    if args.parse:
        print(
            json.dumps(
                extract(read_task(args.project), ai), ensure_ascii=False, indent=2
            )
        )
        return
    if args.inspect:
        print(inspect_template(args.project))
        return
    if not args.trust:
        parser.error("Review code and inputs before specifying --trust")
    data = load(args.project)
    if args.pdf:
        data["pdf"] = True
    if args.output:
        data["output"] = args.output
    dest = generate(data, ai=ai, overwrite=args.rewrite)
    print(dest)
    if (dest / "AI-error.txt").exists():
        raise SystemExit(4)
    if data.get("pdf") and not (dest / "report.pdf").exists():
        raise SystemExit(2)
    record = json.loads((dest / "evidence.json").read_text(encoding="utf8"))
    if any(r["status"] != "通过" for r in record["results"]):
        raise SystemExit(3)


if __name__ == "__main__":
    main()
