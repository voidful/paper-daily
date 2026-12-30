"""離線搜尋本機日報，依命中日期合併論文。只使用 Python 標準函式庫。"""
import argparse
from datetime import date
import json
import math
from pathlib import Path
import re
import unicodedata

if __package__:
    from .byline import names, resolve, signature
else:
    from byline import names, resolve, signature


DATA = Path(__file__).resolve().parents[1] / "data"


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def pattern(term):
    text = normalize(term)
    if not text:
        raise ValueError("搜尋詞不可空白")
    # Avoid ASR matching fASRoad. Chinese queries can match inside a phrase.
    start = r"(?<![a-z0-9])" if re.match("[a-z0-9]", text) else ""
    end = r"(?![a-z0-9])" if re.match("[a-z0-9]", text[-1]) else ""
    return re.compile(start + re.escape(text) + end)


def read_json(path):
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path.name} 無法讀取或解析，{exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError(f"{path.name} 應為 JSON 物件")
    return obj


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("日期格式應為 YYYY-MM-DD")
    return date.fromisoformat(value).isoformat()


def reports(directory, days, through):
    entries = read_json(directory / "index.json").get("entries")
    if not isinstance(entries, list):
        raise ValueError("index.json 缺少 entries 陣列")
    available = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("index.json 包含無效項目")
        stamp = day(entry.get("date"))
        if stamp in available or entry.get("file") != stamp + ".json":
            raise ValueError(f"index.json 日期重複或檔名不符，請檢查 {stamp}")
        available.add(stamp)
    selected = sorted((s for s in available if not through or s <= through), reverse=True)[:days]
    if not selected:
        raise ValueError("所選日期以前沒有可用的日報，請確認 --through 和資料目錄")
    return selected


def identity(row):
    if row["id"]:
        return "id", re.sub(r"v\d+$", "", row["id"])
    if row["url"]:
        return "url", row["url"]
    return "title", normalize(row["title"])


def search(directory, terms, days=3, through=None, title_only=False, limit=10):
    if days < 1 or limit < 1:
        raise ValueError("--days 和 --limit 需為正整數")
    queries = [pattern(t) for t in terms]
    dates = reports(directory, days, day(through) if through is not None else None)
    merged = {}
    matches = []
    bylines = {}
    for stamp in dates:
        report = read_json(directory / (stamp + ".json"))
        if report.get("date") != stamp or not isinstance(report.get("papers"), list):
            raise ValueError(f"{stamp}.json 日期不符或缺少 papers 陣列")
        for position, row in enumerate(report["papers"], 1):
            if (not isinstance(row, dict)
                    or any(not isinstance(row.get(k), str) for k in ("id", "url", "title", "abstract"))
                    or not row["title"].strip()
                    or not isinstance(row.get("sources"), list)
                    or not all(isinstance(s, str) for s in row["sources"])
                    or type(row.get("priority")) not in (int, float)
                    or not math.isfinite(row["priority"])):
                raise ValueError(f"{stamp}.json 第 {position} 筆論文格式錯誤")
            fields = [normalize(row["title"])]
            if not title_only:
                fields.append(normalize(row["abstract"]))
            key = identity(row)
            if key[0] == "title":
                # A namesake can rule out an uncertain match even if its
                # own abstract does not contain the query.
                bylines.setdefault(key, set()).add(signature(row))
            if any(q.search(text) for text in fields for q in queries):
                matches.append((stamp, key, row))

    # Resolve across all selected days before allowing a missing or
    # truncated author list to match a more complete one.
    resolved = {key: resolve(keys) for key, keys in bylines.items()}
    for stamp, key, row in matches:
        if key[0] == "title":
            key = (*key, resolved[key][signature(row)])
        if key not in merged:
            merged[key] = {k: row[k] for k in ("id", "title", "url", "priority")}
            merged[key].update(dates=[], sources=[])
        result = merged[key]
        authors = names(row.get("authors"))
        if authors and (not result.get("authors") or
                        (key[0] == "title" and len(authors) > len(result["authors"]))):
            result["authors"] = authors
        if stamp not in result["dates"]:
            result["dates"].append(stamp)
        result["sources"] = sorted(set(result["sources"]).union(row["sources"]))

    # Date traversal is newest first. Keep the latest matching title and
    # priority instead of adding scores every time a daily feed repeats.
    ranked = sorted(merged.values(), key=lambda r: (-r["priority"], normalize(r["title"]), r["id"], r["url"]))
    return dict(terms=terms, title_only=title_only, reports=dates, matched_rows=len(matches),
                unique=len(ranked), results=ranked[:limit])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="+", help="命中任一搜尋詞，片語請加引號")
    parser.add_argument("--days", type=int, default=3, help="最近幾份日報，預設 3")
    parser.add_argument("--through", help="最後日期 YYYY-MM-DD，含當天")
    parser.add_argument("--title-only", action="store_true", help="只搜尋標題，預設包含摘要")
    parser.add_argument("--limit", type=int, default=10, help="合併後最多列幾篇，預設 10")
    parser.add_argument("--data-dir", type=Path, default=DATA, help="含 index.json 的資料目錄")
    parser.add_argument("--json", action="store_true", help="輸出 JSON，包含實際查詢日期")
    args = parser.parse_args()
    try:
        out = search(args.data_dir, args.terms, args.days, args.through, args.title_only, args.limit)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print(f"日報 {', '.join(out['reports'])}")
    print(f"命中 {out['matched_rows']} 筆，合併後 {out['unique']} 篇，列出 {len(out['results'])} 篇")
    for i, row in enumerate(out["results"], 1):
        print(f"{i}. {row['title']}  (priority {row['priority']:g})")
        if row.get("authors"):
            print("   " + ", ".join(row["authors"]))
        print("   " + (row["url"] or row["id"] or "未提供連結或編號"))
        print(f"   {', '.join(row['dates'])} · {', '.join(row['sources'])}")


if __name__ == "__main__":
    main()
