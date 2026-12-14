"""Synthetic fixtures only. No network, credentials or real libraries."""
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from evidence import audit, report
from install import FILES, install
from validate_json import definitions, check_fields


class Study(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "results").mkdir()
        self.cfg = dict(topic="示例", mode="academic", items=[dict(id="a", name="对象")])
        self.fields = self.root / "fields.yaml"
        self.write("fields.yaml", {"fields": {"实验": [{"name": "result"}]}})
        self.write("search.json", [dict(date="2025-02-01", channel="test", query="demo",
                                       status="ok", note="合成数据")])
        self.source = dict(id="s1", year=2025, authors="A", title="=1+1", url="https://example.org/demo",
                           doi="https://doi.org/10.0000/EXAMPLE", dataset="set1", access="full")
        self.e = dict(claim="x", source="s1", kind="experiment", finding="a|b", value=0,
                      unit="%", conditions="lab", page=2, locator="表 1", relation="support")
        self.d = dict(id="a", data={"实验": {"result": 0}}, sources=[self.source],
                      evidence=[self.e], uncertain=[], gaps=[])
        self.summary = self.root / "synthesis.md"
        self.summary.write_text("示例 [a/s1]", encoding="utf-8")

    def write(self, path, obj):
        (self.root / path).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def save(self):
        self.write("outline.yaml", self.cfg)
        self.write("results/a.json", self.d)

    def check(self):
        self.save()
        return audit(self.root)[1]

    def second(self, **kwargs):
        self.d["sources"].append(dict(self.source, **dict({"id": "s2", "doi": "10.0000/b",
                                                          "title": "B", "dataset": "set2"}, **kwargs)))
        self.d["evidence"].append(dict(self.e, source="s2"))

    def test_render_and_no_overwrite(self):
        self.save()
        report(self.root)
        md = (self.root / "report.md").read_text(encoding="utf-8")
        self.assertIn(r"a\|b", md)
        wb = load_workbook(self.root / "comparison.xlsx")
        self.assertEqual(len(wb.sheetnames), 6)
        self.assertEqual(wb["文献对比"]["C2"].data_type, "s")
        self.assertEqual(wb["证据明细"]["E2"].value, 0)
        wb.close()
        with self.assertRaises(ValueError):
            report(self.root)

    def test_no_double_count(self):
        self.second(doi="10.0000/example", dataset="set1")
        self.assertEqual(self.check()["交叉验证"][0][2], 1)
        self.d["sources"][1]["doi"] = "10.0000/other"
        self.assertEqual(self.check()["交叉验证"][0][2], 1)

    def test_duplicate_without_doi(self):
        self.second(doi=None, doi_note="未获取", title=self.source["title"])
        with self.assertRaisesRegex(ValueError, "duplicate title"):
            self.check()

    def test_conflict(self):
        self.second()
        self.assertEqual(self.check()["交叉验证"][0][1], "多源待复核")
        self.e["relation"] = "contradict"
        self.assertEqual(self.check()["交叉验证"][0][1], "存在冲突")

    def test_kinds(self):
        self.second()
        self.e["kind"] = "simulation"
        self.assertEqual(self.check()["交叉验证"][0][1], "实测与模拟分开复核")
        self.e["kind"] = "author_inference"
        self.assertEqual(self.check()["交叉验证"][0][2], 1)

    def test_abstract(self):
        self.source["access"] = "abstract"
        with self.assertRaises(ValueError):
            self.check()
        self.e.update(page=None, locator="摘要")
        self.assertEqual(self.check()["交叉验证"][0][2], 0)
        self.source["access"] = "metadata"
        with self.assertRaises(ValueError):
            self.check()

    def test_no_doi(self):
        self.source["doi"] = None
        with self.assertRaises(ValueError):
            self.check()
        self.source["doi_note"] = "未分配"
        self.check()

    def test_invalid_refs(self):
        self.save()
        self.summary.write_text("引用 [a/s99]", encoding="utf-8")
        with self.assertRaises(ValueError):
            report(self.root)
        self.e["source"] = "wrong"
        with self.assertRaises(KeyError):
            self.check()

    def test_mode_and_scope(self):
        del self.cfg["mode"]
        with self.assertRaises(ValueError):
            self.check()
        self.cfg.update(mode="academic", execution={"output_dir": "../other"})
        with self.assertRaises(ValueError):
            self.check()

    def test_legacy(self):
        self.write("fields.yaml", {"field_categories": [{"category": "Technical Features", "fields": [
            {"name": "x", "required": True}, {"name": "y"}]}]})
        specs = definitions(self.fields)
        for data in ({"x": 0}, {"technical_characteristics": {"x": 0}}):
            self.assertEqual(check_fields(specs, data), {"x": 0})
        with self.assertRaises(ValueError):
            check_fields(specs, {"y": 1})

    def test_missing(self):
        self.e["unit"] = ""
        with self.assertRaises(ValueError):
            self.check()
        self.e["unit"] = "%"
        self.d["data"] = {}
        with self.assertRaises(ValueError):
            self.check()
        self.write("fields.yaml", {"fields": {}})
        with self.assertRaises(ValueError):
            definitions(self.fields)

    def test_install_restore(self):
        target = self.root / "skills"
        old = target / "research" / "SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_text("original", encoding="utf-8")
        install(target)
        self.assertTrue(all((target / k).is_file() for k in FILES))
        self.assertEqual({p.name for p in target.iterdir()}, {"research"})
        self.assertEqual(len(FILES), 8)
        self.assertIn("name: research", old.read_text(encoding="utf-8"))
        self.assertEqual(len(list(target.rglob("SKILL.md"))), 1)
        install(target)
        backups = list(self.root.glob("research-backup-*"))
        self.assertEqual(len(backups), 1)
        install(target, backups[0])
        self.assertEqual(old.read_text(encoding="utf-8"), "original")


if __name__ == "__main__":
    unittest.main()
