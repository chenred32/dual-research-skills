"""Audit academic projects and render traceable Markdown and Excel outputs."""
import argparse
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from validate_json import check_fields, definitions, read

KINDS = dict(experiment="实验", simulation="模拟", author_inference="作者推断",
             analyst_inference="分析者推断", review="综述转引")
RELATIONS = dict(support="支持", contradict="冲突", context="背景")
HEADERS = {
    "文献对比": ["对象", "来源", "题名", "作者", "年份", "DOI", "原文", "阅读范围", "数据集"],
    "证据明细": ["命题", "来源", "类型", "结果", "值", "单位", "条件", "页码", "定位", "关系"],
    "交叉验证": ["命题", "判定", "独立支持组数", "可核查来源", "冲突来源"],
    "研究字段": ["对象", "分组", "字段", "值"],
    "检索日志": ["日期", "渠道", "检索式", "状态", "说明"],
    "待核实": ["对象", "事项"]
}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def nonempty(v):
    return isinstance(v, str) and bool(v.strip()) and "[uncertain]" not in v.lower()


def token(v):
    require(nonempty(v) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", v), f"Invalid ID: {v}")
    return v


def local(root, name):
    path = (root / name).resolve()
    require(path.is_relative_to(root), "Path outside project")
    return path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def work_id(s):
    u = urlsplit(s["url"])
    require(u.scheme in ("https", "http") and u.hostname and not u.username and not u.password,
            "Invalid article URL")
    require(all(nonempty(s[k]) for k in ("title", "authors", "dataset")), "Missing metadata")
    require(re.fullmatch(r"\d{4}", str(s["year"])), "Invalid year")
    require(s["access"] in ("full", "abstract", "metadata"), "Invalid access")
    doi = s["doi"]
    if doi is not None:
        doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi.strip().lower())
        require(re.fullmatch(r"10\.\d{4,9}/\S+", doi), "Invalid DOI")
        s["doi"] = doi
    else:
        require(nonempty(s.get("doi_note")), "Explain missing DOI")
    return doi or re.sub(r"[\W_]", "", f"{s['title']}{s['authors']}{s['year']}".casefold())


def audit(root, item=None):
    root = Path(root).resolve()
    cfg = read(root / "outline.yaml")
    require(cfg.get("mode", "general") == "academic", "Expected academic mode")
    specs = definitions(root / "fields.yaml")
    folder = local(root, cfg.get("execution", {}).get("output_dir", "results"))
    items = cfg["items"]
    ids = [token(i["id"]) for i in items]
    require(ids and len(ids) == len(set(ids)), "No items or duplicate IDs")
    require(item is None or item in ids, "Unknown item")
    rows = {k: [] for k in HEADERS}
    claims = defaultdict(list)
    seen = {}
    fingerprints = {}
    for obj in items:
        key = obj["id"]
        if item is not None and key != item:
            continue
        path = local(root, folder / (key + ".json"))
        d = load(path)
        require(d["id"] == key, f"Wrong item in {path.name}")
        values = check_fields(specs, d["data"])
        for group in ("sources", "evidence", "uncertain", "gaps"):
            require(isinstance(d[group], list), f"Expected list: {group}")
        require(all(n in specs for n in d["uncertain"]), "Unknown uncertain field")
        for name, v in values.items():
            if name in d["uncertain"] or v is None or v == "" or "[uncertain]" in str(v).lower():
                rows["待核实"].append([key, name])
            else:
                rows["研究字段"].append([key, specs[name][0], name, v])
        for gap in d["gaps"]:
            require(nonempty(gap), "Describe the evidence gap")
            rows["待核实"].append([key, gap])
        require(d["evidence"] or d["gaps"], "No evidence or reason")
        refs = {}
        for s in d["sources"]:
            sid = token(s["id"])
            ref = f"{key}/{sid}"
            require(sid not in refs, f"Duplicate reference {ref}")
            work = work_id(s)
            fingerprint = re.sub(r"[\W_]", "", f"{s['title']}{s['authors']}{s['year']}".casefold())
            prior = fingerprints.get(fingerprint)
            if prior is not None:
                require(prior == s["dataset"], f"Review duplicate title and dataset for {ref}")
            fingerprints[fingerprint] = s["dataset"]
            if work in seen:
                prev, dataset = seen[work]
                require(dataset == s["dataset"], f"Conflicting dataset for {prev} and {ref}")
                rows["待核实"].append([key, f"{ref} 与 {prev} 同文，不重复计数"])
            seen[work] = (ref, s["dataset"])
            refs[sid] = s
            rows["文献对比"].append([obj["name"], ref, s["title"], s["authors"], s["year"],
                                   s["doi"] or s["doi_note"], s["url"], s["access"], s["dataset"]])
        for e in d["evidence"]:
            cid = token(e["claim"])
            s = refs[e["source"]]
            ref = f"{key}/{s['id']}"
            require(s["access"] != "metadata", f"Metadata-only claim {ref}")
            require(all(nonempty(e[k]) for k in ("finding", "conditions", "locator")), f"Missing details {ref}")
            if e["value"] is not None:
                require(type(e["value"]) in (int, float) or nonempty(e["value"]), f"Invalid value {ref}")
                require(nonempty(e["unit"]), f"Missing unit {ref}")
            page = e["page"]
            if s["access"] == "abstract":
                require(page is None and e["locator"].casefold() in ("摘要", "abstract"), "Invalid abstract locator")
            elif page is None:
                require(re.search(r"图|表|节|段|章节|Fig|Table|Section|para|§", e["locator"], re.I),
                        "Provide an unpaginated section or figure")
            else:
                require(nonempty(str(page)) and re.search(r"\d", str(page)), "Invalid page")
            kind, relation = e["kind"], e["relation"]
            rows["证据明细"].append([cid, ref, KINDS[kind], e["finding"], e["value"], e["unit"],
                                   e["conditions"], page, e["locator"], RELATIONS[relation]])
            eligible = (s["access"] == "full" and kind in ("experiment", "simulation")
                        and s["dataset"].strip().casefold() not in ("unknown", "n/a", "未知"))
            claims[cid].append((relation, ref, s["dataset"].strip().casefold(), eligible, kind))
    for cid, group in claims.items():
        support = [(ref, dataset, kind) for rel, ref, dataset, ok, kind in group if ok and rel == "support"]
        conflicts = sorted({ref for rel, ref, *_ in group if rel == "contradict"})
        count = len({ds for _, ds, _ in support})
        status = "多源待复核" if count >= 2 else "单一来源" if count else "证据不足"
        if len({k for _, _, k in support}) > 1:
            status = "实测与模拟分开复核"
        if conflicts:
            status = "存在冲突"
        rows["交叉验证"].append([cid, status, count, ", ".join(sorted({r for r, _, _ in support})),
                                  ", ".join(conflicts)])
    if item is None:
        log = load(root / "search.json")
        require(isinstance(log, list) and log, "Missing search log")
        for entry in log:
            date.fromisoformat(entry["date"])
            require(entry["status"] in ("ok", "unavailable", "restricted", "failed"), "Invalid search status")
            require(all(nonempty(entry[k]) for k in ("channel", "query", "note")), "Incomplete search log")
            rows["检索日志"].append([entry[k] for k in ("date", "channel", "query", "status", "note")])
    return cfg["topic"], rows


def scalar(v):
    if v is None:
        return ""
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return v


def markdown(topic, summary, rows):
    def line(values):
        return "| " + " | ".join(str(scalar(x)).replace("&", "&amp;").replace("<", "&lt;")
                                .replace(">", "&gt;").replace("|", r"\|").replace("\n", "<br>")
                                for x in values) + " |\n"
    out = [f"# {topic}\n\n", summary.strip(), "\n"]
    for name, table in rows.items():
        out.append(f"\n## {name}\n\n")
        if table:
            out += [line(HEADERS[name]), line(["---"] * len(HEADERS[name]))]
            out.extend(line(r) for r in table)
        else:
            out.append("无记录\n")
    return "".join(out)


def excel(path, rows):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    for name, table in rows.items():
        ws = wb.create_sheet(name)
        ws.freeze_panes = "B2"
        for i, row in enumerate([HEADERS[name], *table], 1):
            for j, val in enumerate(row, 1):
                val = scalar(val)
                require(not isinstance(val, str) or len(val) <= 32767, "Cell too long, split the record")
                cell = ws.cell(i, j, val)
                if isinstance(val, str):
                    cell.data_type = "s"
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if i == 1:
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill("solid", fgColor="17465A")
                    ws.column_dimensions[get_column_letter(j)].width = 44 if val in (
                        "题名", "说明", "原文", "条件", "结果", "值", "事项", "检索式", "DOI") else 22
                elif i % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor="EAF5F5")
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def report(root, out=".", only=None):
    root = Path(root).resolve()
    dest = local(root, out)
    topic, rows = audit(root)
    summary = (root / "synthesis.md").read_text(encoding="utf-8-sig")
    require(nonempty(summary), "Missing synthesis")
    cited = set(re.findall(r"\[([\w-]+/[\w-]+)\]", summary))
    sources = {r[1] for r in rows["证据明细"]}
    require(cited <= sources, f"Unsubstantiated references: {cited - sources}")
    require(not sources or cited, "Cite evidence using [item-id/source-id]")
    dest.mkdir(parents=True, exist_ok=True)
    md, book = dest / "report.md", dest / "comparison.xlsx"
    require((only == "xlsx" or not md.exists()) and (only == "md" or not book.exists()),
            "Existing report, select a new --out directory")
    if only != "md":
        excel(book, rows)
    if only != "xlsx":
        md.write_text(markdown(topic, summary, rows), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    cmd = parser.add_subparsers(dest="action", required=True)
    check = cmd.add_parser("check")
    check.add_argument("root", type=Path)
    check.add_argument("--item")
    export = cmd.add_parser("report")
    export.add_argument("root", type=Path)
    export.add_argument("--out", default=".")
    export.add_argument("--only", choices=["md", "xlsx"])
    args = parser.parse_args()
    try:
        if args.action == "check":
            _, rows = audit(args.root, args.item)
            print({k: len(v) for k, v in rows.items()})
        else:
            report(args.root, args.out, args.only)
    except (KeyError, TypeError, ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))
