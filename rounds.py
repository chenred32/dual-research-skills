"""Read a research search log and suggest the next step for each independent question."""
import argparse
import json
import re
from datetime import date
from pathlib import Path

from validate_json import read


PROFILES = {
    "quick": (("map",), 2),
    "deep": (("map", "trace", "challenge", "verify"), 7),
    "exhaustive": (("map", "trace", "expand", "challenge", "resolve", "verify"), 10),
}
TASKS = {
    "map": "分清概念、别名和边界，找代表性来源，记录尚待核对的具体主张",
    "trace": "从线索回到原始材料，逐项核对数据、条件、版本和定位",
    "expand": "从已核对来源提取新术语，补查遗漏的时期、方法或独立来源",
    "challenge": "主动寻找反例、失败条件、负面结果及更正，检查来源是否同源",
    "resolve": "对照冲突双方原文，寻找能区分不同解释的独立证据",
    "verify": "从原件独立复核关键数字、适用范围和引用，列出仍能改变结论的缺口",
    "followup": "针对尚未解决的缺口改变检索式、渠道或证据类型，再核对新增材料",
}
STATES = {
    "continue": "继续检索", "review": "本轮待复盘", "complete": "计划已完成",
    "blocked": "受限停止", "limit": "达到轮次上限", "stalled": "连续两轮无新增",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip()) and "[uncertain]" not in value.lower()


def normalize(value):
    return " ".join(value.split()).casefold()


def validate_entry(entry):
    require(isinstance(entry, dict), "Invalid search record")
    date.fromisoformat(entry["date"])
    require(entry["status"] in ("ok", "unavailable", "restricted", "failed"), "Invalid search status")
    require(all(text(entry[k]) for k in ("channel", "query", "note")), "Incomplete search log")


def track_plan(name, question, rounds, phases, limit):
    seen_queries, seen_evidence = set(), set()
    effective = dry = 0
    gap = lead = retry = None
    state = "continue"
    phase = phases[0]
    for number, records in enumerate(rounds.values(), 1):
        prefix = f"{name} round {number}"
        require(all(r["phase"] == phase for r in records), f"{prefix}: expected phase {phase}")
        require(not any("review" in r for r in records[:-1]), f"{prefix}: review belongs on the last entry")
        if "review" not in records[-1]:
            require(number == len(rounds), f"{prefix}: missing review")
            state = "review"
            break
        review = records[-1]["review"]
        require(isinstance(review, dict) and "gap" in review, f"{prefix}: missing gap")
        new, gap, lead = review.get("new"), review["gap"], review.get("next")
        require(isinstance(new, list) and all(map(text, new)), f"{prefix}: new must list evidence IDs")
        require(gap is None or text(gap), f"{prefix}: describe gap or use null")
        require(lead is None or text(lead), f"{prefix}: invalid next query")
        queries = {(normalize(r["channel"]), normalize(r["query"])) for r in records if r["status"] == "ok"}
        fresh = queries - seen_queries
        require(fresh or (not new and gap), f"{prefix}: failed or repeated searches need an unresolved gap")
        retry = None
        if not fresh:
            retry = "更换查询或渠道，避免重复检索" if queries else "核实访问条件，改用可用且获准的来源"
        seen_queries.update(queries)
        evidence = {normalize(v) for v in new}
        if fresh:
            effective += 1
            dry = 0 if evidence - seen_evidence else dry + 1
            seen_evidence.update(evidence)
        phase = phases[effective] if effective < len(phases) else "followup"
        state = "continue"
        if "blocked" in review:
            require(gap and text(review["blocked"]), f"{prefix}: describe restriction and gap")
            state = "blocked"
        elif effective >= len(phases) and not gap and seen_evidence:
            state = "complete"
        elif number >= limit:
            state = "limit"
        elif effective > len(phases) and dry >= 2:
            state = "stalled"
    if rounds and not seen_evidence and not gap and state != "review":
        gap = "尚无可核查的证据，需检查术语和覆盖范围"
    result = dict(track=name, question=question, state=state, attempts=len(rounds), effective=effective,
                  evidence_ids=len(seen_evidence), gap=gap, next_query=lead)
    if state in ("continue", "review"):
        result.update(round=len(rounds) + int(state == "continue"), phase=phase,
                      task=TASKS[phase] if state == "continue" else "合并本轮结果，补记新增证据和缺口")
        if retry and state == "continue":
            result["task"] = retry + "。" + result["task"]
    elif state == "blocked":
        result["reason"] = review["blocked"]
    return result


def plan(config, log):
    require(isinstance(config, dict), "Define execution.search in outline.yaml")
    depth = config.get("depth", "deep")
    require(depth in PROFILES, "Unknown depth")
    phases, default_limit = PROFILES[depth]
    limit = config.get("max_rounds", default_limit)
    require(type(limit) is int and limit > 0, "Invalid max_rounds")
    tracks = config.get("tracks")
    require(isinstance(tracks, dict) and tracks, "Define search tracks")
    for name, question in tracks.items():
        require(text(name) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) and text(question),
                "Invalid track ID or question")
    require(isinstance(log, list), "Expected a search log array")
    grouped = {name: {} for name in tracks}
    for entry in log:
        validate_entry(entry)
        if not {"track", "round", "phase", "review"}.intersection(entry):
            continue  # Legacy entries remain visible, without inventing completed rounds.
        name, number = entry.get("track"), entry.get("round")
        require(name in tracks and entry.get("phase") in TASKS, "Invalid track or phase")
        rounds = grouped[name]
        require(type(number) is int and 1 <= number <= limit and number in (len(rounds), len(rounds) + 1),
                f"{name}: out-of-order or over-budget round")
        rounds.setdefault(number, []).append(entry)
    results = [track_plan(k, q, grouped[k], phases, limit) for k, q in tracks.items()]
    return dict(depth=depth, target=len(phases), max_rounds=limit, tracks=results,
                complete=all(t["state"] == "complete" for t in results))


def project_plan(root):
    cfg = read(root / "outline.yaml")
    require(isinstance(cfg, dict) and isinstance(cfg.get("execution"), dict), "Expected execution.search")
    path = root / "search.json"
    log = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else []
    return plan(cfg.get("execution", {}).get("search"), log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(project_plan(args.root), ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))
