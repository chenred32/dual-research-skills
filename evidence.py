"""Audit academic projects and render traceable Markdown and Excel outputs."""
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

from validate_json import check_fields, definitions, read
from rounds import STATES, plan, validate_entry

KINDS = dict(experiment="实验", simulation="模拟", author_inference="作者推断",
             analyst_inference="分析者推断", review="综述转引")
RELATIONS = dict(support="支持", contradict="冲突", context="背景")
PUBLICATION = dict(published="正式发表", preprint="预印本", unknown="发表状态待核实")
UNKNOWN = {"unknown", "n/a", "na", "none", "null", "not reported", "unspecified",
           "-", "—", "?", "未知", "不明", "未说明", "未披露", "未报告", "待核实", "不详", "不适用"}
HEADERS = {
    "文献对比": ["对象", "来源", "题名", "作者", "年份", "DOI", "原文", "阅读范围", "数据集", "发表状态"],
    "证据明细": ["命题", "来源", "类型", "结果", "值", "单位", "条件", "页码", "定位", "关系", "核查说明"],
    "交叉验证": ["命题", "判定", "独立支持组数", "可核查来源", "冲突来源", "类型", "条件", "单位",
                 "结果性质", "计入的数据集", "同源冲突数据集", "排除说明", "反证待核实"],
    "研究字段": ["对象", "分组", "字段", "值"],
    "检索日志": ["日期", "渠道", "检索式", "状态", "说明", "子问题", "轮次", "阶段", "轮末复盘"],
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


def normalized(text):
    return " ".join(text.split())


def doi_id(value):
    require(nonempty(value), "Invalid DOI")
    doi = re.sub(r"^doi:\s*", "", value.strip(), flags=re.I)
    if re.match(r"^https?://", doi, re.I):
        url = urlsplit(doi)
        require(url.hostname in ("doi.org", "dx.doi.org"), "Invalid DOI resolver")
        doi = unquote(url.path.removeprefix("/"), errors="strict")
    require(re.fullmatch(r"10\.[0-9]{4,9}/\S+", doi), "Invalid DOI")
    return doi.lower()


def work_id(s):
    u = urlsplit(s["url"])
    require(u.scheme in ("https", "http") and u.hostname and not u.username and not u.password,
            "Invalid article URL")
    require(all(nonempty(s[k]) for k in ("title", "authors", "dataset")), "Missing metadata")
    require(re.fullmatch(r"\d{4}", str(s["year"])), "Invalid year")
    require(s["access"] in ("full", "abstract", "metadata"), "Invalid access")
    if "publication_status" in s:
        require(s["publication_status"] in PUBLICATION,
                "Invalid publication_status; record retractions only in the exclusion log")
    doi = s["doi"]
    if doi is not None:
        doi = doi_id(doi)
    else:
        require(nonempty(s.get("doi_note")), "Explain missing DOI")
    if u.hostname in ("doi.org", "dx.doi.org"):
        linked = doi_id(s["url"])
        require(doi is None or doi == linked, f"DOI and URL disagree for {s['id']}")
        doi = linked
    s["doi"] = doi
    fingerprint = tuple(re.sub(r"[\W_]", "", str(s[k]).casefold()) for k in ("title", "authors", "year"))
    return doi or fingerprint, fingerprint


def exclusions(s, e):
    reasons = []
    if e["relation"] == "context":
        reasons.append("仅作背景")
    if s["access"] != "full":
        reasons.append("仅摘要")
    if e["kind"] not in ("experiment", "simulation"):
        reasons.append(KINDS[e["kind"]])
    if s.get("publication_status") in ("preprint", "unknown"):
        reasons.append(PUBLICATION[s["publication_status"]])
    for label, value in (("数据集", s["dataset"]), ("条件", e["conditions"]), ("单位", e["unit"])):
        if value is not None and normalized(value).casefold() in UNKNOWN:
            reasons.append(label + "不明")
    return "、".join(reasons)


def joined(values):
    return ", ".join(sorted(set(values)))


def compare_claims(claims, rows):
    """Compare only like observations. Source labels are local, dataset IDs are global."""
    for cid, groups in claims.items():
        direct = {key for key, group in groups.items() if any(not reason for *_, reason in group)}
        kinds = {key[0] for key in direct}
        # Keep groups with primary evidence ahead of background-only groups.
        for key in sorted(groups, key=lambda key: key not in direct):
            kind, conditions, unit, quantitative = key
            support, opposing = defaultdict(set), defaultdict(set)
            pending, excluded = set(), set()
            for rel, ref, dataset, reason in groups[key]:
                if reason:
                    excluded.add(f"{ref}（{reason}）")
                    if rel == "contradict":
                        pending.add(ref)
                elif rel == "support":
                    support[dataset].add(ref)
                elif rel == "contradict":
                    opposing[dataset].add(ref)
            mixed = support.keys() & opposing.keys()
            counted = support.keys() - opposing.keys()
            count = len(counted)
            status = "多源待复核" if count >= 2 else "单一来源" if count else "证据不足"
            if count == 1 and len(kinds) > 1:
                status = "实测与模拟分开复核"
            if opposing:
                status = "存在冲突" if support else "仅有反证"
            if pending:
                status += "（反证待核实）"
            rows["交叉验证"].append([
                cid, status, count, joined(r for refs in support.values() for r in refs),
                joined(r for refs in opposing.values() for r in refs), KINDS[kind], conditions,
                unit, "定量" if quantitative else "定性", joined(counted), joined(mixed),
                joined(excluded), joined(pending)])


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
    claims = defaultdict(lambda: defaultdict(list))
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
            work, fingerprint = work_id(s)
            dataset = normalized(s["dataset"]).casefold()
            if fingerprint in fingerprints:
                first, prior, prior_work = fingerprints[fingerprint]
                require(prior == dataset, f"Review duplicate title and dataset for {first} and {ref}")
                if work != prior_work:
                    rows["待核实"].append([key, f"{ref} 与 {first} 题录相同，核对 DOI 和版本"])
            else:
                fingerprints[fingerprint] = (ref, dataset, work)
            if work in seen:
                prev, previous_dataset, original, publication = seen[work]
                require(previous_dataset == dataset, f"Conflicting dataset for {prev} and {ref}")
                require(publication == s.get("publication_status", "published"),
                        f"Review publication_status for {prev} and {ref}")
                issue = "题录不同，核对题名、作者和年份" if original != fingerprint else "同文，不重复计数"
                rows["待核实"].append([key, f"{ref} 与 {prev} {issue}"])
            else:
                seen[work] = (ref, dataset, fingerprint, s.get("publication_status", "published"))
            refs[sid] = s
            rows["文献对比"].append([obj["name"], ref, s["title"], s["authors"], s["year"],
                                   s["doi"] or s["doi_note"], s["url"], s["access"], s["dataset"],
                                   PUBLICATION.get(s.get("publication_status"), "未标注")])
        for e in d["evidence"]:
            cid = token(e["claim"])
            s = refs[e["source"]]
            ref = f"{key}/{s['id']}"
            require(s["access"] != "metadata", f"Metadata-only claim {ref}")
            require(all(nonempty(e[k]) for k in ("finding", "conditions", "locator")), f"Missing details {ref}")
            value, unit = e["value"], e["unit"]
            if value is not None:
                require(type(value) is int or (type(value) is float and math.isfinite(value))
                        or nonempty(value), f"Invalid value {ref}")
                require(nonempty(unit), f"Missing unit {ref}")
            elif unit is not None and unit != "":
                require(nonempty(unit), f"Invalid unit {ref}")
            page = e["page"]
            if s["access"] == "abstract":
                require(page is None and e["locator"].casefold() in ("摘要", "abstract"), "Invalid abstract locator")
            elif page is None:
                require(re.search(r"图|表|节|段|章节|Fig|Table|Section|para|§", e["locator"], re.I),
                        "Provide an unpaginated section or figure")
            else:
                require(nonempty(str(page)) and re.search(r"\d", str(page)), "Invalid page")
            kind, relation = e["kind"], e["relation"]
            reason = exclusions(s, e)
            note = "支持候选" if relation == "support" else "直接反证"
            if reason:
                note = f"不计入（{reason}）"
            rows["证据明细"].append([cid, ref, KINDS[kind], e["finding"], value, unit,
                                   e["conditions"], page, e["locator"], RELATIONS[relation], note])
            group = (kind, normalized(e["conditions"]), normalized(unit) if unit else "", value is not None)
            claims[cid][group].append((relation, ref, normalized(s["dataset"]).casefold(), reason))
            if reason and relation == "contradict":
                rows["待核实"].append([key, f"{cid} [{ref}] 反证待核实（{reason}）"])
    compare_claims(claims, rows)
    if item is None:
        log = load(root / "search.json")
        require(isinstance(log, list) and log, "Missing search log")
        search = cfg.get("execution", {}).get("search")
        if search is not None:
            progress = plan(search, log)
            for track in progress["tracks"]:
                if track["state"] != "complete":
                    message = [STATES[track["state"]], f'有效 {track["effective"]}/{progress["target"]} 轮',
                               track["gap"], track.get("reason"), track.get("task"), track["next_query"]]
                    rows["待核实"].append([track["track"], " · ".join(filter(None, message))])
        for entry in log:
            if search is None:
                validate_entry(entry)
            rows["检索日志"].append([entry.get(k) for k in (
                "date", "channel", "query", "status", "note", "track", "round", "phase", "review")])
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
                        "题名", "说明", "原文", "条件", "结果", "值", "事项", "检索式", "DOI", "轮末复盘",
                        "核查说明", "判定", "计入的数据集", "可核查来源", "冲突来源", "排除说明", "反证待核实") else 22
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
    check.add_argument("--claims", action="store_true", help="Print comparison groups as JSON")
    export = cmd.add_parser("report")
    export.add_argument("root", type=Path)
    export.add_argument("--out", default=".")
    export.add_argument("--only", choices=["md", "xlsx"])
    args = parser.parse_args()
    try:
        if args.action == "check":
            _, rows = audit(args.root, args.item)
            if args.claims:
                groups = [dict(zip(HEADERS["交叉验证"], row, strict=True)) for row in rows["交叉验证"]]
                print(json.dumps(groups, ensure_ascii=False, indent=2))
            else:
                print({k: len(v) for k, v in rows.items()})
        else:
            report(args.root, args.out, args.only)
    except (KeyError, TypeError, ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))
