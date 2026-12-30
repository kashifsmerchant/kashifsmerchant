import json
import unittest
from copy import deepcopy
from pathlib import Path

from context_detective import (
    InputError, bm25, diagnose, load_corpus, load_traces, render_html
)

HERE = Path(__file__).parents[1] / "examples"


def demo():
    return diagnose(load_traces(HERE / "traces.jsonl"), load_corpus(HERE / "corpus.json"))


class AnalysisTest(unittest.TestCase):
    def setUp(self):
        self.doc = {
            "id": "guide", "source": "Volume 3", "text": "Delivery in two days.",
            "facts": {"shipping.days": 2},
        }
        self.claim = {
            "text": "Your delivery takes two days.", "facts": {"shipping.days": 2},
            "citations": ["guide"],
        }
        self.trace = {
            "id": "t1", "as_of": "2025-03-01", "query": "delivery",
            "retrieved": ["guide"], "claims": [self.claim],
        }

    def report(self, extra=None, **options):
        corpus = [self.doc] + (extra or [])
        return diagnose([self.trace], corpus, **options)

    def issues(self, extra=None):
        return set(self.report(extra)["summary"]["issue_counts"])

    def test_default_is_reproducible(self):
        self.assertEqual(json.loads(json.dumps(demo())), demo())
        stats = demo()["summary"]
        self.assertEqual((stats["traces"], stats["claims"], stats["supported"]), (4, 5, 1))
        self.assertEqual((stats["gained"], stats["lost"]), (1, 0))
        self.assertEqual((stats["missing_before"], stats["missing_after"]), (1, 0))

    def test_clean_case(self):
        self.assertEqual(self.issues(), set())
        result = self.report()["traces"][0]
        self.assertTrue(result["claims"][0]["supported"])
        self.assertEqual(result["evidence"][0]["source"], "Volume 3")

    def test_validity_half_open(self):
        self.doc.update(valid_from="2025-03-01", expires_at="2025-04-01")
        self.assertFalse(self.issues())
        self.trace["as_of"] = "2025-04-01"
        self.assertIn("expired", self.issues())
        self.trace["as_of"] = "2025-02-28"
        self.assertIn("future", self.issues())

    def test_tenant_and_all_permissions_required(self):
        self.doc.update(tenant="north", permissions=["sales", "support"])
        self.assertIn("denied", self.issues())
        self.trace.update(tenant="north", permissions=["support"])
        self.assertIn("denied", self.issues())
        self.trace["permissions"].append("sales")
        self.assertFalse(self.issues())
        self.trace["tenant"] = "south"
        self.assertIn("denied", self.issues())
        self.assertNotIn("Volume 3", json.dumps(self.report()))

    def test_no_conflict_from_hidden_material(self):
        extra = [dict(self.doc, id="hidden", tenant="different", facts={"shipping.days": 8})]
        self.assertFalse(self.issues(extra))
        self.assertNotIn("hidden", json.dumps(self.report(extra)))

    def test_conflict_in_unretrieved_evidence(self):
        extra = [dict(self.doc, id="rival", facts={"shipping.days": 4})]
        self.assertEqual(self.issues(extra), {"conflict"})
        result = self.report(extra)["traces"][0]
        fact = result["claims"][0]["facts"][0]
        self.assertEqual(fact["matching_citations"], ["guide"])
        self.assertEqual(fact["disagreeing_sources"], ["rival"])
        self.assertFalse(result["claims"][0]["available_after"])
        self.claim["facts"]["shipping.days"] = 8
        self.assertEqual(self.issues(extra), {"conflict"})

    def test_citation_outside_context_is_not_support(self):
        self.trace["retrieved"] = []
        self.trace["required_sources"] = ["guide"]
        report = self.report()
        self.assertEqual(self.issues(), {"outside_context", "empty", "unsupported", "required_missing"})
        self.assertEqual(report["summary"]["supported"], 0)
        self.assertEqual(report["summary"]["gained"], 1)

    def test_missing_id_repeated_across_claims_is_flagged_once(self):
        self.trace["claims"].append(deepcopy(self.claim))
        self.doc["id"] = "replacement"
        stats = self.report()["summary"]
        self.assertEqual(stats["issue_counts"]["unknown"], 1)
        self.assertEqual(stats["issue_counts"]["unsupported"], 2)

    def test_no_facts_or_citation_never_passes(self):
        del self.claim["facts"]
        self.claim["citations"] = []
        self.assertEqual(self.issues(), {"unverified", "uncited"})
        self.assertEqual(self.report()["summary"]["supported"], 0)

    def test_boolean_is_not_a_number(self):
        self.doc["facts"]["shipping.days"] = 1
        self.claim["facts"]["shipping.days"] = True
        self.assertEqual(self.issues(), {"contradicted"})

    def test_multidocument_claim_needs_each_citation(self):
        self.claim["facts"]["shipping.region"] = "Texas"
        self.trace["retrieved"].append("region")
        extra = [dict(self.doc, id="region", facts={"shipping.region": "Texas"})]
        self.assertEqual(self.issues(extra), {"unsupported"})
        self.claim["citations"].append("region")
        self.assertFalse(self.issues(extra))

    def test_loss_is_reported_even_for_clean_run(self):
        self.trace["query"] = "nonsense"
        result = self.report()
        self.assertEqual(result["summary"]["lost"], 1)
        self.assertEqual(result["traces"][0]["replay"]["candidates"], [])

    def test_ranker_cannot_see_excluded_sources_or_mutate_inputs(self):
        hidden = dict(self.doc, id="secret", permissions=["pii"])
        old = dict(self.doc, id="old", expires_at="2024-01-01")
        def ranker(query, docs):
            self.assertEqual(query, "delivery")
            self.assertEqual(docs, [self.doc])
            docs[0]["facts"]["shipping.days"] = 50
            return {"guide": 0.25}
        result = self.report([hidden, old], ranker=ranker)
        self.assertEqual(result["summary"]["supported"], 1)
        self.assertEqual(self.doc["facts"]["shipping.days"], 2)

    def test_ranker_bad_scores_and_invalid_ids_fail_closed(self):
        for scores in [{"blocked": 2}, {"guide": float("nan")}, {"guide": False}, []]:
            with self.subTest(scores=scores), self.assertRaises(InputError):
                self.report(ranker=lambda *_: scores)
        with self.assertRaises(InputError):
            self.report(top_k=0)

    def test_top_k_ties_broken_by_id(self):
        extra = [dict(self.doc, id="a")]
        replay = self.report(extra, top_k=1)["traces"][0]["replay"]
        self.assertEqual(replay["added"], ["a"])
        self.assertEqual(replay["removed"], ["guide"])

    def test_bm25_uses_frequency_length_and_unicode(self):
        docs = [{"id": "a", "text": "CAFÉ CAFÉ"}, {"id": "b", "text": "café costs one dollar"}]
        scores = bm25("café", docs)
        self.assertGreater(scores["a"], scores["b"])
        self.assertEqual(bm25("!", docs), {})
        self.assertEqual(bm25("coffee", []), {})

    def test_no_raw_content_and_escape_html(self):
        self.trace["id"] = '<script>alert("quoted")</script>'
        self.trace["query"] = "confidential query"
        self.doc["facts"] = self.claim["facts"] = {"thing": "sensitive value"}
        result = self.report()
        page = render_html(result)
        self.assertNotIn(self.trace["id"], page)
        self.assertIn("&lt;script&gt;", page)
        for sample in [self.trace["query"], self.claim["text"], self.doc["text"], "sensitive value"]:
            self.assertNotIn(sample, page)
            self.assertNotIn(sample, json.dumps(result))
