import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.search import search


def paper(title, key="", score=10, source="feed", abstract=""):
    return dict(id=key, url="", title=title, sources=[source], abstract=abstract, priority=score)


class SearchTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.reports = []

    def report(self, stamp, papers):
        name = stamp + ".json"
        self.reports.append(dict(date=stamp, file=name))
        (self.root / "index.json").write_text(json.dumps(dict(entries=self.reports)), encoding="utf-8")
        (self.root / name).write_text(json.dumps(dict(date=stamp, papers=papers)), encoding="utf-8")

    def test_versions_and_gaps(self):
        self.report("2026-01-01", [paper("ASR old", "2601.001v1", 80, "A")])
        self.report("2026-01-07", [paper("ASR future", "2601.002")])
        self.report("2026-01-05", [paper("ASR new", "2601.001v2", 10, "B")])
        result = search(self.root, ["asr"], days=2, through="2026-01-06")
        self.assertEqual(result["reports"], ["2026-01-05", "2026-01-01"])
        self.assertEqual((result["matched_rows"], result["unique"]), (2, 1))
        record, = result["results"]
        self.assertEqual([record["priority"], record["title"]], [10, "ASR new"])
        self.assertEqual(record["dates"], result["reports"])
        self.assertEqual(record["sources"], ["A", "B"])

    def test_title_fallback_and_acronyms(self):
        self.report("2026-01-01", [paper("ＡＳＲ 測試"), paper("asr  測試"), paper("ASR: demo"),
                                   paper("ASR: demo", "2601.300"), paper("ASR: demo", "2601.301"),
                                   paper("fastASR"), paper("ASR2")])
        out = search(self.root, ["ASR"], limit=1)
        self.assertEqual((out["matched_rows"], out["unique"], len(out["results"])), (5, 4, 1))

    def test_phrases_and_abstracts(self):
        self.report("2026-01-01", [paper("中文語音模型"), paper("ABC", abstract="Speech\nrecognition")])
        terms = ["語音", "speech recognition"]
        self.assertEqual(search(self.root, terms)["unique"], 2)
        self.assertEqual(search(self.root, terms, title_only=True)["unique"], 1)
        self.assertEqual(search(self.root, [".*"])["results"], [])

    def test_problems_are_not_silently_skipped(self):
        self.report("2026-01-01", [paper("ASR")])
        for opts in (dict(days=0), dict(through="2026-02-30"), dict(through="2025-01-01")):
            with self.assertRaises(ValueError):
                search(self.root, ["ASR"], **opts)
        (self.root / "2026-01-01.json").unlink()
        with self.assertRaisesRegex(ValueError, "2026-01-01.json"):
            search(self.root, ["ASR"])

    def test_author_conflict_stays_separate_across_reports(self):
        self.report("2026-01-01", [
            dict(paper("語音研究", source="A"), authors=["Lee", "Chen"]),
            dict(paper("語音研究", source="B"), authors=["Lee", "Kim"])])
        self.report("2026-01-03", [
            dict(paper("語音研究", source="C"), authors=["Lee"]),
            dict(paper("語音研究", source="D"), authors=[None, " "]),
            dict(paper("語音研究", source="E"), authors=["Lee", "Kim"])])
        result = search(self.root, ["語音研究"])
        self.assertEqual((result["matched_rows"], result["unique"]), (5, 4))
        groups = {tuple(r.get("authors", [])): r for r in result["results"]}
        self.assertEqual(groups[("Lee", "Chen")]["sources"], ["A"])
        self.assertEqual(groups[("Lee", "Kim")]["sources"], ["B", "E"])
        self.assertEqual(groups[("Lee", "Kim")]["dates"], result["reports"])
        self.assertEqual(groups[("Lee",)]["sources"], ["C"])
        self.assertEqual(groups[()]["sources"], ["D"])

    def test_single_unambiguous_byline_enriches_without_replacing_latest_score(self):
        self.report("2026-01-01", [
            dict(paper("ASR", score=99), authors=[{"name": "Lee"}, "Kim"])])
        self.report("2026-01-02", [dict(paper("asr"), authors=["ＬＥＥ"])])
        self.report("2026-01-03", [paper("Asr", score=2)])
        result, = search(self.root, ["asr"])["results"]
        self.assertEqual(result["authors"], ["Lee", "Kim"])
        self.assertEqual((result["title"], result["priority"]), ("Asr", 2))

    def test_abstract_filter_must_not_hide_a_conflicting_byline(self):
        self.report("2026-01-01", [
            dict(paper("Study", source="A", abstract="ASR"), authors=["Chen"]),
            dict(paper("Study", source="B"), authors=["Kim"]),
            paper("Study", source="C", abstract="ASR")])
        out = search(self.root, ["ASR"])
        self.assertEqual((out["matched_rows"], out["unique"]), (2, 2))
        self.assertCountEqual([r["sources"] for r in out["results"]], [["A"], ["C"]])
