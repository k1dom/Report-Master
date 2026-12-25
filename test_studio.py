import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from assistant_ai import extract, draft, DRAFT, DEFAULT
from report import generate, read_task, route


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.source = self.path / "a.py"
        self.source.write_text("print(42)", encoding="utf8")
        self.project = dict(
            title="sample",
            task="输出数字",
            source=str(self.source),
            output=str(self.path),
            cases=[dict(input="", expected="41")],
            solution="手写答案",
        )

    def test_parse(self):
        task = "实验名称：前缀和\n必须使用 C++\n样例输入 1\n4 2\n1 2\n样例输出 1\n3\n\n样例输入 2\n1 1\n样例输出 2\n7"
        parsed = extract(task)
        self.assertEqual(parsed["title"], "前缀和")
        self.assertEqual(parsed["language"], "C++")
        self.assertEqual(
            parsed["cases"],
            [{"input": "4 2\n1 2", "expected": "3"}, {"input": "1 1", "expected": "7"}],
        )
        self.assertEqual(extract("题目：上机实验")["cases"], [])

    def test_fences(self):
        self.assertEqual(
            extract("## 输入样例\n```text\n42\n```\n## 输出样例\n```\n84\n```")[
                "cases"
            ],
            [dict(input="42", expected="84")],
        )

    def test_no_http_to_external_hosts(self):
        with self.assertRaises(ValueError):
            extract("实验", ("http://example.com/v1", "model", "secret"))

    def test_model_has_no_authority_over_results(self):
        with patch("assistant_ai.build_opener") as op:
            value = {
                "title": "加法",
                "requirements": "输出",
                "language": "C",
                "cases": [{"expected": "fake"}],
            }
            op.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"choices": [{"message": {"content": json.dumps(value)}}]}
            ).encode()
            self.assertEqual(
                extract("样例输入\n1\n样例输出\n2", (DEFAULT, "local", ""))["cases"],
                [{"input": "1", "expected": "2"}],
            )

    def test_minimal_payload(self):
        with patch(
            "assistant_ai.ask",
            side_effect=[
                dict(initial_values="1", calculations="1+1", final_values="2"),
                dict(
                    solution="a",
                    read_step="x",
                    compute_step="y",
                    write_step="z",
                    reflection="d",
                ),
            ],
        ) as ask:
            result = draft(
                {**self.project, "name": "PRIVATE"},
                {"code": "a", "results": [{"input": "", "status": "未校验"}] * 8},
                (DEFAULT, "local", ""),
            )
            self.assertEqual(result["flow"], "x\ny\nz")
            self.assertIn("无法判定", result["analysis"])
            data = ask.call_args.args[-1]
            self.assertNotIn("PRIVATE", str(data))
            self.assertEqual(len(data["tests"]), 4)

    def test_preserves_manual_and_failure(self):
        with patch("assistant_ai.draft", return_value={k: "自动草稿" for k in DRAFT}):
            out = generate(self.project, ai=(DEFAULT, "local", "sensitive-key"))
        content = read_task(out / "report.docx")
        self.assertIn("手写答案", content)
        self.assertIn("自动草稿", content)
        self.assertIn("不一致", content)
        self.assertNotIn(
            "sensitive-key", (out / "draft.json").read_text(encoding="utf8")
        )
        self.assertNotIn("analysis", self.project)

    def test_offline_fallback(self):
        with patch("assistant_ai.draft", side_effect=RuntimeError("offline")):
            out = generate(self.project, ai=(DEFAULT, "local", ""))
        self.assertTrue((out / "AI-error.txt").exists())
        self.assertTrue((out / "report.docx").exists())
        self.assertFalse((out / "draft.json").exists())

    def test_trace_or_mismatch(self):
        base = dict(
            solution="a",
            read_step="b",
            compute_step="c",
            write_step="d",
            reflection="e",
        )
        record = dict(
            code="a", results=[dict(status="通过", stdout="4\n3\n", input="example")]
        )
        with patch(
            "assistant_ai.ask",
            side_effect=[
                dict(initial_values="x", calculations="incorrect", final_values="3 3"),
                base.copy(),
            ],
        ):
            text = draft(self.project, record, (DEFAULT, "local", ""))
            self.assertIn("待核对", text["walkthrough"])
            self.assertNotIn("incorrect", text["walkthrough"])
        record["results"][0]["stderr"] = "[trace] 7 - 3 = 4"
        with patch("assistant_ai.ask", return_value=base):
            text = draft(self.project, record, (DEFAULT, "local", ""))
            self.assertIn("7 - 3 = 4", text["walkthrough"])

    def test_campus(self):
        d = Document()
        t = d.add_table(2, 4)
        t.cell(0, 0).text = "学 生 姓 名："
        t.cell(0, 2).text = "学生学号"
        t.cell(1, 0).text = "实验项目名称"
        t.cell(1, 1).merge(t.cell(1, 3))
        d.add_paragraph("（三）本次实训方法")
        d.add_paragraph("四、实验结果与分析")
        p = self.path / "school.docx"
        d.save(p)
        out = generate(
            {
                **self.project,
                "template": str(p),
                "aliases": {"本次实训方法": "solution"},
                "name": "测试",
                "student_id": "321",
            }
        )
        doc = Document(out / "report.docx")
        self.assertEqual(doc.tables[0].cell(0, 1).text, "测试")
        self.assertEqual(doc.tables[0].cell(0, 3).text, "321")
        self.assertEqual(doc.tables[0].cell(1, 1).text, "sample")
        self.assertEqual(doc.paragraphs[1].text, "手写答案")
        self.assertIn("不一致", doc.paragraphs[3].text)

    def test_marker_first(self):
        d = Document()
        d.add_paragraph("实验原理")
        d.add_paragraph("{{solution}}")
        self.assertEqual(len(route(d)["solution"]), 1)
        with self.assertRaises(ValueError):
            route(d, {"foo": "unknown"})
