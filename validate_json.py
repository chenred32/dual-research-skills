"""Check required field coverage for flat, grouped and legacy research results."""
import argparse
import json
from pathlib import Path

import yaml


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8-sig"))


def definitions(path):
    cfg = read(path)
    if not isinstance(cfg, dict):
        raise ValueError("Invalid field definitions")
    groups = cfg.get("fields")
    if isinstance(groups, dict):
        pairs = groups.items()
    else:
        pairs = [(g["category"], g["fields"]) for g in cfg["field_categories"]]
    specs = {}
    for group, fields in pairs:
        if group in ("uncertain", "_source_file"):
            continue
        if not isinstance(fields, list):
            raise ValueError("Expected a field list for " + str(group))
        for f in fields:
            name = f["name"]
            if not isinstance(name, str) or not name.strip() or name in specs or name in ("uncertain", "_source_file"):
                raise ValueError(f"Invalid or duplicate field {name}")
            if "required" in f and type(f["required"]) is not bool:
                raise ValueError("required must be boolean")
            specs[name] = (group, f.get("required"))
    if not specs:
        raise ValueError("Empty field definitions")
    return specs


def norm(label):
    return str(label).lower().replace(" ", "_").replace("&_", "")


def check_fields(specs, data):
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    aliases = {"technical_characteristics": "technical_features", "performance": "performance_metrics",
               "milestones": "milestone_significance", "milestone_and_significance": "milestone_significance",
               "competition": "competition_ecosystem", "基本信息": "basic_info",
               "技术特征": "technical_features", "性能指标": "performance_metrics",
               "里程碑意义": "milestone_significance", "商业信息": "business_info",
               "竞争与生态": "competition_ecosystem", "历史": "history", "市场定位": "market_positioning"}
    explicit = any(req is not None for _, req in specs.values())
    values = {}
    for name, (group, required) in specs.items():
        if name in data:
            values[name] = data[name]
        else:
            groups = [v for k, v in data.items() if isinstance(v, dict) and
                      aliases.get(norm(k), norm(k)) == aliases.get(norm(group), norm(group)) and name in v]
            if len(groups) > 1:
                raise ValueError("Ambiguous field " + name)
            if groups:
                values[name] = groups[0][name]
        if (required or not explicit) and name not in values:
            raise ValueError("Missing required field " + name)
    return values


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-f", "--fields", type=Path, default=Path("fields.yaml"))
    p.add_argument("-j", "--json", type=Path, nargs="+")
    p.add_argument("-d", "--dir", type=Path, default=Path("results"))
    p.add_argument("-q", "--quiet", action="store_true")
    args = p.parse_args()
    specs = definitions(args.fields)
    paths = args.json or sorted(args.dir.glob("*.json"))
    if not paths:
        p.error("No results to check")
    failed = 0
    for path in paths:
        try:
            values = check_fields(specs, json.loads(path.read_text(encoding="utf-8-sig")))
            if not args.quiet:
                print(f"PASS {path.name} {len(values)}/{len(specs)}")
        except (ValueError, OSError) as exc:
            print(f"FAIL {path.name}: {exc}")
            failed += 1
    print(f"Passed {len(paths)-failed}/{len(paths)}")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
