"""Synthetic feed records only. Do not run crawlers."""
from copy import deepcopy
from itertools import permutations
import unittest

from scripts.crawl import make_paper, merge, priority


def record(key, title, source, abstract="", **metadata):
    return make_paper(arxiv_id=key, title=title, authors=["A"], source=source,
                      abstract=abstract, **metadata)


class MergeTests(unittest.TestCase):
    def test_unambiguous_match_enriches_id_in_either_order(self):
        numbered = record("2612.01234v2", "Audio Study", "HF", upvotes=6)
        lacking = record("", "AUDIO   study", "Scholar", "neural codec",
                         tracked_author="A", citations=20)
        for feed in ([numbered, lacking], [lacking, numbered, lacking]):
            original = deepcopy(feed)
            out, = merge(iter(feed))
            self.assertEqual(feed, original)
            self.assertEqual(out["id"], "2612.01234")
            self.assertEqual(out["url"], numbered["url"])
            self.assertEqual(out["sources"], ["HF", "Scholar"])
            self.assertEqual(out["abstract"], "neural codec")
            self.assertEqual(priority(out), 10 + 15 + 3 + 20 + 2)

    def test_ambiguous_missing_id_is_kept_separate(self):
        rows = [record("2612.00001", "Study", "A"),
                record("2612.00002", "Study", "B"),
                record("", "study", "C")]
        for order in permutations(rows):
            self.assertCountEqual(merge(order), rows)

    def test_no_id_group_keeps_sources_without_shadowing_id(self):
        paper = record("2612.00001", "Study", "A")
        primary, extra = merge([paper, record("", paper["id"], "B"),
                                record("", paper["id"], "C", "ASR")])
        self.assertEqual(primary, paper)
        self.assertEqual(extra["sources"], ["B", "C"])
        self.assertEqual(extra["abstract"], "ASR")

    def test_alternate_title_on_same_id_can_receive_metadata(self):
        out, = merge([record("2612.00001", "Study", "A"),
                      record("2612.00001", "Revised Study", "B"),
                      record("", "Revised Study", "C")])
        self.assertEqual(out["title"], "Study")
        self.assertEqual(out["sources"], ["A", "B", "C"])

    def test_conflicting_authors_never_transfer_abstract_or_bonus(self):
        for key in ("", "2612.00001"):
            a = dict(record(key, "夜市語音辨識", "A", "攤商訪談"), authors=["林甲"])
            b = dict(record("", "夜市語音辨識", "B", "環境噪音的調查"), authors=["徐乙"])
            for order in permutations([a, b]):
                result = merge(order)
                self.assertCountEqual(result, [a, b])
                self.assertEqual([priority(r) for r in result], [0, 0])

    def test_incomplete_author_list_cannot_bridge_distinct_works(self):
        for key in ("", "2612.00001"):
            for missing in ([], ["Lee"]):
                rows = [dict(record(key, "Study", "A"), authors=["Lee", "Kim"]),
                        dict(record("", "Study", "B"), authors=missing),
                        dict(record("", "Study", "C"), authors=["Lee", "Chen"])]
                for order in permutations(rows):
                    self.assertCountEqual(merge(order), rows)

    def test_unambiguous_prefix_and_absent_names_enrich_the_same_record(self):
        for key in ("", "2612.00001"):
            rows = [dict(record(key, "Study", "A"), authors=None),
                    dict(record("", "Study", "B"), authors=[" ＬＥＥ "]),
                    dict(record("", "Study", "C"), authors=[{"name": "Lee"}, "Kim"])]
            for order in permutations(rows):
                result, = merge(order)
                self.assertEqual(result["id"], key)
                self.assertEqual(result["authors"], ["Lee", "Kim"])
                self.assertCountEqual(result["sources"], ["A", "B", "C"])
