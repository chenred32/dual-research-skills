"""Synthetic fixtures only. No network, credentials or real libraries."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from evidence import HEADERS, audit, report
from install import FILES, install
from validate_json import definitions, check_fields
from verify_release import compare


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

    def test_partial_rounds_in_report(self):
        self.cfg["execution"] = dict(search=dict(tracks={"q": "示例问题"}))
        old = json.loads((self.root / "search.json").read_text(encoding="utf-8"))[0]
        self.write("search.json", [old, dict(old, track="q", phase="map", round=1,
                                          review=dict(new=["s1"], gap="需要原文", next="全文表 1"))])
        self.save()
        report(self.root)
        md = (self.root / "report.md").read_text(encoding="utf-8")
        self.assertIn("有效 1/4 轮", md)
        self.assertIn("需要原文", md)
        wb = load_workbook(self.root / "comparison.xlsx")
        self.addCleanup(wb.close)
        self.assertIsNone(wb["检索日志"]["G2"].value)
        self.assertEqual(wb["检索日志"]["G3"].value, 1)
        self.assertIn("继续检索", wb["待核实"]["B2"].value)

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
        self.assertEqual([row[2] for row in self.check()["交叉验证"]], [1, 1])
        self.e["kind"] = "author_inference"
        self.assertEqual(self.check()["交叉验证"][0][2], 1)
        self.assertEqual(sum(row[2] for row in self.check()["交叉验证"]), 1)

    def test_comparable_groups(self):
        self.second()
        second = self.d["evidence"][1]
        for mismatch in (dict(conditions="pilot"), dict(unit="ppm"), dict(value=None, unit=None),
                         dict(kind="simulation"), dict(conditions="Lab")):
            with self.subTest(mismatch=mismatch):
                second.update(self.e, source="s2")
                second.update(mismatch)
                rows = self.check()["交叉验证"]
                self.assertEqual([r[2] for r in rows], [1, 1])
        self.e.update(unit="mPa", conditions="lab  A")
        second.update(self.e, source="s2", unit="MPa")
        self.assertEqual(len(self.check()["交叉验证"]), 2)
        second.update(unit=" mPa ", conditions=" lab A ")
        self.assertEqual(self.check()["交叉验证"][0][1:3], ["多源待复核", 2])

    def test_opposing_evidence_outside_group(self):
        self.second()
        self.d["evidence"][1].update(conditions="pilot", relation="contradict")
        rows = self.check()["交叉验证"]
        self.assertEqual(rows[0][1:5], ["单一来源", 1, "a/s1", ""])
        self.assertEqual(rows[1][1:5], ["仅有反证", 0, "", "a/s2"])

    def test_leads_are_not_direct_conflicts(self):
        self.second()
        for source, evidence, reason in [
            (dict(access="abstract"), dict(page=None, locator="摘要"), "摘要"),
            (dict(dataset="未披露"), {}, "数据集"),
            (dict(publication_status="preprint"), {}, "预印本"),
            (dict(publication_status="unknown"), {}, "发表状态"),
            ({}, dict(kind="review"), "综述"),
            ({}, dict(kind="analyst_inference"), "推断"),
            ({}, dict(conditions="unknown"), "条件"),
        ]:
            with self.subTest(reason=reason):
                self.d["sources"][1] = dict(self.source, id="s2", doi="10.0000/b", title="B", dataset="b")
                self.d["sources"][1].update(source)
                self.d["evidence"][1] = dict(self.e, source="s2", relation="contradict", **evidence)
                rows = self.check()
                self.assertTrue(all(not r[4] for r in rows["交叉验证"]))
                self.assertIn(reason, rows["证据明细"][1][-1])
                self.assertTrue(any(reason in r[-2] for r in rows["交叉验证"]))
                self.assertTrue(any("a/s2" in r[-1] for r in rows["交叉验证"]))
                self.d["evidence"][1]["relation"] = "support"
                self.assertEqual(sum(r[2] for r in self.check()["交叉验证"]), 1)

    def test_dataset_and_work_across_items(self):
        self.cfg["items"].append(dict(id="b", name="另一个对象"))
        other = dict(self.source, dataset=" SET1 ", doi="https://DX.doi.org/10.0000/%45xample?from=test#fig")
        self.write("results/b.json", dict(self.d, id="b", sources=[other]))
        rows = self.check()
        self.assertEqual(rows["文献对比"][1][5], "10.0000/example")
        self.assertEqual(rows["交叉验证"][0][2:4], [1, "a/s1, b/s1"])
        other.update(dataset="other", title="variant")
        self.write("results/b.json", dict(self.d, id="b", sources=[other]))
        with self.assertRaisesRegex(ValueError, "Conflicting dataset"):
            self.check()
        self.assertEqual(audit(self.root, "a")[1]["交叉验证"][0][2], 1)

    def test_source_identity(self):
        self.source["url"] = "https://doi.org/10.0000/other"
        with self.assertRaisesRegex(ValueError, "DOI"):
            self.check()
        self.source.update(url="https://example.org/a", doi="doi: 10.0000/EXAMPLE")
        self.second(title="B", doi=None, doi_note="待核对", url="https://doi.org/10.0000/example")
        with self.assertRaisesRegex(ValueError, "Conflicting dataset"):
            self.check()

    def test_publication_status(self):
        for status in ("retracted", "typo"):
            self.source["publication_status"] = status
            with self.assertRaisesRegex(ValueError, "publication_status"):
                self.check()
        self.source["publication_status"] = "published"
        self.assertEqual(self.check()["交叉验证"][0][2], 1)

    def test_duplicate_version_metadata(self):
        self.second(doi="10.0000/example", dataset="set1", publication_status="published")
        self.assertIn("题录不同", self.check()["待核实"][0][1])
        self.d["sources"][1]["publication_status"] = "preprint"
        with self.assertRaisesRegex(ValueError, "publication_status"):
            self.check()
        self.d["sources"][1].update(title=self.source["title"], doi="10.0000/b")
        self.assertIn("核对 DOI", self.check()["待核实"][0][1])

    def test_repeated_observations_and_context(self):
        self.d["evidence"].append(dict(self.e, locator="图 2"))
        self.second()
        self.d["evidence"][-1].update(relation="context")
        rows = self.check()
        self.assertEqual(rows["交叉验证"][0][1:5], ["单一来源", 1, "a/s1", ""])
        self.assertIn("背景", rows["证据明细"][-1][-1])
        for invalid in (True, float("inf"), float("nan")):
            self.e["value"] = invalid
            with self.assertRaisesRegex(ValueError, "Invalid value"):
                self.check()

    def test_installed_check_claims(self):
        self.second()
        self.d["evidence"][1]["conditions"] = "pilot"
        self.save()
        target = self.root / "skills"
        install(target)
        script = target / "research" / "evidence.py"
        args = [sys.executable, "-B", "-X", "utf8", str(script)]
        result = subprocess.run([*args, "check", ".", "--claims"], cwd=self.root,
                                check=True, capture_output=True, encoding="utf-8")
        groups = json.loads(result.stdout)
        self.assertEqual([(r["条件"], r["独立支持组数"]) for r in groups], [("lab", 1), ("pilot", 1)])
        self.assertFalse((self.root / "report.md").exists())
        subprocess.run([*args, "report", ".", "--out", "review"], cwd=self.root, check=True)
        wb = load_workbook(self.root / "review" / "comparison.xlsx")
        self.addCleanup(wb.close)
        self.assertEqual(list(wb["交叉验证"].values)[1][2], 1)
        self.assertEqual(wb["交叉验证"].max_row, 3)
        self.assertIn("pilot", (self.root / "review" / "report.md").read_text(encoding="utf-8"))

    def test_conflicting_dataset_is_not_positive_support(self):
        self.second(dataset="SET1")
        self.d["evidence"][1]["relation"] = "contradict"
        self.assertEqual(self.check()["交叉验证"][0][1:5], ["存在冲突", 0, "a/s1", "a/s2"])

    def test_comparison_export(self):
        self.second()
        self.d["evidence"][1].update(relation="contradict", locator="摘要", page=None)
        self.d["sources"][1]["access"] = "abstract"
        self.save()
        report(self.root)
        md = (self.root / "report.md").read_text(encoding="utf-8")
        wb = load_workbook(self.root / "comparison.xlsx")
        self.addCleanup(wb.close)
        for name, headers in HEADERS.items():
            self.assertEqual(list(next(wb[name].values)), headers)
        row = list(wb["交叉验证"].values)[1]
        self.assertEqual(row[2], 1)
        self.assertIn("a/s2", row[-1])
        self.assertIn("反证待核实", md)
        self.assertIn("摘要", list(wb["证据明细"].values)[2][-1])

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
        self.assertEqual(len(FILES), 9)
        manifest = json.loads(Path(__file__).with_name("release.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["files"]), {p.name for p in FILES})
        self.assertEqual(compare(target / "research", manifest), [])
        self.assertIn(manifest["version"], old.read_text(encoding="utf-8"))
        self.assertIn("name: research", old.read_text(encoding="utf-8"))
        self.assertEqual(len(list(target.rglob("SKILL.md"))), 1)
        install(target)
        backups = list(self.root.glob("research-backup-*"))
        self.assertEqual(len(backups), 1)
        install(target, backups[0])
        self.assertEqual(old.read_text(encoding="utf-8"), "original")


if __name__ == "__main__":
    unittest.main()
