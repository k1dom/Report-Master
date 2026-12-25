import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from report import generate, read_task, inspect_template
from runner import run, validate


class ReportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "test sample.py"
        self.file.write_text("print(input())", encoding="utf8")
        self.cfg = dict(
            title="示例",
            source=str(self.file),
            output=str(self.root),
            cases=[dict(input="abc", expected="abc")],
        )

    def result(self, code, **kw):
        self.file.write_text(code, encoding="utf8")
        return run(self.file, self.cfg["cases"], **kw)["results"][0]

    def test_bad_cases(self):
        for cases in [[], [{}], [dict(input=1)], [dict(input="", expect="a")]]:
            with self.assertRaises(ValueError):
                validate(cases)

    def test_timeout(self):
        self.assertEqual(
            self.result("while True: pass", timeout=0.25)["status"], "超时"
        )

    def test_limit(self):
        self.assertEqual(self.result("print('a'*400000)")["status"], "输出超限")

    def test_error(self):
        self.assertEqual(self.result("raise ValueError()")["status"], "运行错误")

    def test_unchecked(self):
        self.cfg["cases"] = [dict(input="")]
        self.assertEqual(self.result("print(1)")["status"], "未校验")

    def test_diff(self):
        self.assertIn("+ABC", self.result("print(input().upper())")["diff"])

    def test_template(self):
        d = Document()
        d.add_paragraph("一、实验要求")
        d.add_paragraph("保留这段文本")
        p = d.add_table(1, 1).cell(0, 0).paragraphs[0]
        p.add_run("姓名 {{na")
        p.add_run("me}} 学号 {{student_id}}")
        d.add_paragraph("{{results}}")
        path = self.root / "模板.docx"
        d.save(path)
        original = path.read_bytes()
        self.assertIn("姓名", inspect_template(path))
        self.cfg.update(
            template=str(path), task="读取一行", name="测试", student_id="007"
        )
        out = generate(self.cfg)
        content = read_task(out / "report.docx")
        self.assertIn("姓名 测试 学号 007", content)
        self.assertIn("读取一行\n保留这段文本", content)
        self.assertIn("待补充", content)
        self.assertNotIn("{{", content)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(
            json.loads((out / "evidence.json").read_text(encoding="utf8"))["results"][
                0
            ]["status"],
            "通过",
        )

    def test_pdf_fallback(self):
        with patch("report.pdf_export", side_effect=RuntimeError("offline")):
            out = generate({**self.cfg, "pdf": True})
        self.assertTrue((out / "report.docx").exists())
        self.assertTrue((out / "PDF-error.txt").exists())

    @unittest.skipUnless(shutil.which("gcc"), "gcc absent")
    def test_compile_failure(self):
        p = self.root / "x.c"
        p.write_text("not valid")
        with self.assertRaisesRegex(RuntimeError, "编译失败"):
            run(p, self.cfg["cases"])

    def test_toolchains(self):
        for compiler, name, code in [
            ("gcc", "test.c", '#include <stdio.h>\nint main(void){puts("abc");}'),
            ("g++", "test.cpp", '#include <iostream>\nint main(){std::cout<<"abc";}'),
            (
                "javac",
                "Main.java",
                'public class Main { public static void main(String[] args){System.out.println("abc");}}',
            ),
        ]:
            if not shutil.which(compiler):
                continue
            with self.subTest(name=name):
                p = self.root / name
                p.write_text(code)
                self.assertEqual(
                    run(p, self.cfg["cases"])["results"][0]["status"], "通过"
                )


if __name__ == "__main__":
    unittest.main()
