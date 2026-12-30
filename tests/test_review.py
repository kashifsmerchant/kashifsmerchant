from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from contract_navigator import compare, ingest, load_policy, review
from contract_navigator.cli import main
from contract_navigator.exports import export, safe_cell
from contract_navigator.search import ask, resolve_selector

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT / "examples/supply.txt"
SECOND = ROOT / "examples/amendment.txt"
SECURITY = ROOT / "examples/security.json"


class LocalCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def save(self, text, name="sample.txt"):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return path


class InputTests(LocalCase):
    def test_numbered_lines_and_utf8_bom(self):
        doc = ingest(self.save("\ufeff  A   title\n\n Price\t is £10."))
        self.assertEqual(doc["blocks"][1], {"id": "E002", "location": "Line 3", "text": "Price is £10."})
        self.assertEqual(doc["blocks"][0]["text"], "A title")
        self.assertEqual(len(doc["sha256"]), 64)

    def word(self, xml):
        target = self.folder / "test.docx"
        with ZipFile(target, "w") as z:
            z.writestr("word/document.xml", xml)
        return target

    def test_nested_word_table_and_split_runs(self):
        path = self.word(
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p/><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Net</w:t></w:r><w:r>'
            '<w:t> 10</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
        self.assertEqual(ingest(path)["blocks"][0]["location"], "Paragraph 2")
        self.assertIn("payment", [i["id"] for i in review(path)["issues"] if i["reason"] == "min"])

    def test_docx_rejects_entities_and_pending_edits(self):
        for xml in ['<!DOCTYPE document><document/>',
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    '<w:body><w:p><w:ins/></w:p></w:body></w:document>']:
            with self.assertRaises(ValueError):
                ingest(self.word(xml))

    def test_empty_binary_too_long_and_unsupported_formats(self):
        for text, name in [("  ", "empty.md"), ("\x00", "data.txt"), ("x"*25_001, "large.txt"),
                           ("x", "x.docx"), ("x", "contract.doc")]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                ingest(self.save(text, name))

    def test_pdf_missing_extra(self):
        with patch.dict("sys.modules", {"pypdf": None}), self.assertRaisesRegex(ValueError, "dependency"):
            ingest(self.save("x", "test.pdf"))

    @unittest.skipUnless(find_spec("pypdf"), "Install .[pdf] to exercise real PDF extraction")
    def test_pdf_text_with_blank_page(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        content = DecodedStreamObject()
        content.set_data(b"BT /F1 13 Tf 90 710 Td (Payment terms Net 15) Tj ET")
        page[NameObject("/Contents")] = content
        writer.add_blank_page(width=612, height=792)
        path = self.folder / "offer.pdf"
        writer.write(path)
        result = review(path)
        self.assertEqual(result["evidence"][0]["text"], "Payment terms Net 15")
        self.assertEqual(result["evidence"][0]["location"], "Page 1, line 1")
        self.assertTrue(any("Page 2" in w for w in result["warnings"]))


class EngineTests(LocalCase):
    def test_contract_risk_sort_and_citations(self):
        report = review(FIRST)
        self.assertEqual(len(report["issues"]), 6)
        self.assertEqual([r["severity"] for r in report["issues"][:2]], ["high", "high"])
        by_id = {b["id"]: b["text"] for b in report["evidence"]}
        self.assertIn("72 hours", by_id[report["issues"][0]["evidence"][0]])
        due = next(d for d in report["dates"] if d["kind"] == "derived")
        self.assertEqual(due["date"], "2027-10-02")
        self.assertEqual(due["evidence"], ["E002", "E004"])
        self.assertEqual(review(FIRST), report)

    def test_leap_year_arithmetic_and_ambiguous_mentions(self):
        path = self.save("Term ends 2028-03-01.\nNon-renewal requires 1 day written notice.\n"
                         "Signed 12/04/2027. An exhibit refers to February 31, 2028.")
        result = review(path)
        self.assertEqual(result["dates"][0]["date"], "2028-02-29")
        self.assertEqual(len(result["warnings"]), 2)

    def test_unreliable_notice_dates_are_withheld(self):
        for contract in (
            "Term ends 2028-04-01.\nTerm ends 2029-04-01.\nRenewal notice 90 days before expiry.",
            "Term ends 2028-04-01.\nNon-renewal requires 90 days notice or 45 days notice.",
            "Term ends 2028-04-01.\nNon-renewal requires 90 business days notice.",
            "Term ends 2028-04-01.\nNon-renewal requires 0 days notice.",
            "Non-renewal requires 90 days notice.",
        ):
            with self.subTest(contract=contract):
                report = review(self.save(contract))
                self.assertFalse(any(d["kind"] == "derived" for d in report["dates"]))

    def test_absent_and_unmeasured_are_distinct(self):
        report = review(self.save("A security incident must be reported promptly."), SECURITY)
        self.assertEqual([i["reason"] for i in report["issues"]], ["unmeasured", "missing"])
        self.assertEqual(report["issues"][1]["evidence"], [])

    def test_equal_thresholds_do_not_raise_exceptions(self):
        report = review(self.save("Invoices payable within 30 days.\nSecurity incident within 48 hours."))
        self.assertFalse(any(i["id"] in ("payment", "incident") for i in report["issues"]))

    def test_playbook_validation(self):
        valid = load_policy(SECURITY)["rules"][0]
        invalid = [
            [valid, valid], [{**valid, "severity": "critical"}], [{**valid, "match": []}],
            [{**valid, "max": True}], [{**valid, "metric": "unregistered"}],
            [{**valid, "min": 30, "max": 5}], [{**valid, "unknown": "x"}],
        ]
        for rules in invalid:
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                load_policy(self.save(json.dumps({"name": "Audit", "rules": rules}), "test.json"))

    def test_comparison_shows_risk_reductions_and_calendar_changes(self):
        diff = compare(review(FIRST), review(SECOND))
        self.assertEqual(len(diff["topics"]), 5)
        self.assertIn("2027-12-01 · Review non-renewal notice", diff["dates_added"])
        self.assertIn("2027-10-02 · Review non-renewal notice", diff["dates_removed"])
        self.assertEqual(diff["topics"][0]["after"]["issues"], [])
        with self.assertRaisesRegex(ValueError, "same playbook"):
            compare(review(FIRST), review(SECOND, SECURITY))

    def test_compare_ignores_renumbering_reports_removed_clause(self):
        text = FIRST.read_text(encoding="utf-8")
        self.assertFalse(compare(review(FIRST), review(self.save("Cover\n"+text)))["topics"])
        shorter = "\n".join(line for line in text.splitlines() if "assign" not in line)
        self.assertEqual(compare(review(FIRST), review(self.save(shorter)))["topics"][0]["kind"], "removed")

    def test_selector_rejects_invented_quotes_and_extraneous_fields(self):
        report = review(FIRST)
        result = ask(report, "liability", lambda q, c: [{"id": c[0]["id"], "quote": "unlimited liability"}])
        self.assertEqual(result["matches"][0]["location"], "Line 7")
        for fake in ([], [{"id": "E007", "quote": "limited to $10"}],
                     [{"id": "E999", "quote": "unlimited liability"}],
                     [{"id": "E007", "quote": "liability", "reason": "other"}]):
            if fake:
                with self.assertRaises(ValueError):
                    ask(report, "liability", lambda q, c: fake)
            else:
                self.assertEqual(ask(report, "liability", lambda q, c: [])["status"], "no_matching_evidence")
        with self.assertRaises(ValueError):
            resolve_selector("bad-module-spec")

    def test_ollama_adapter_contract_without_network(self):
        from examples.ollama_selector import select

        with patch("examples.ollama_selector.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            picked = {"id": "E007", "quote": "unlimited liability"}
            response.read.return_value = json.dumps({
                "message": {"content": json.dumps({"matches": [picked]})}
            }).encode()
            answer = ask(review(FIRST), "liability", select)
            self.assertEqual(answer["matches"][0]["quote"], picked["quote"])
            client.assert_called_once_with("127.0.0.1", 11434, timeout=90)
            client.return_value.close.assert_called_once()
            response.status = 503
            with self.assertRaisesRegex(ValueError, "HTTP 503"):
                ask(review(FIRST), "liability", select)

    def test_unmatched_question_does_not_call_model(self):
        reply = ask(review(FIRST), "Earthquake exclusions", lambda *_: self.fail("unexpected call"))
        self.assertEqual(reply["status"], "no_matching_evidence")


class ExportTests(LocalCase):
    def test_private_no_overwrite_export(self):
        dest = export(review(SECOND), self.folder / "out", review(FIRST))
        self.assertEqual({f.name for f in dest.iterdir()}, {"review.json", "report.html", "changes.csv",
                         "risks.csv", "clauses.csv", "calendar.ics", "dates.csv"})
        saved = json.loads((dest / "review.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["review"], review(SECOND))
        with self.assertRaises(ValueError):
            export(review(FIRST), dest)

    def test_untrusted_markup_and_spreadsheet_formulas(self):
        text = '=Payment terms Net 15 </script><img src=x onerror=alert(1)>'
        dest = export(review(self.save(text)), self.folder / "out")
        html = (dest / "report.html").read_text(encoding="utf-8")
        self.assertNotIn("</script><img", html)
        self.assertNotIn("SCRIPT_NONCE", html)
        self.assertIn("\\u003c/script", html)
        with (dest / "clauses.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(list(csv.reader(f))[1][3], "'" + text)
        for s in ("=1+1", "   +123", "-3", "\t=1", "@SUM", "＝1"):
            self.assertTrue(safe_cell(s).startswith("'"))

    def test_calendar_excludes_unclassified_dates_and_content(self):
        report = review(self.save("Effective date Oct 3, 2027.\nSigning memo dated 2026-11-05."))
        output = export(report, self.folder / "review")
        calendar = (output / "calendar.ics").read_bytes()
        self.assertEqual(calendar.count(b"BEGIN:VEVENT"), 1)
        self.assertIn(b"DTSTART;VALUE=DATE:20271003\r\n", calendar)
        self.assertNotIn(b"Signing", calendar)
        self.assertIn(b"CLASS:PRIVATE", calendar)

    def test_portable_example_uses_only_fictional_inputs(self):
        html = (ROOT / "examples/report.html").read_text(encoding="utf-8")
        data = html.split('<script type="application/json" id="data">', 1)[1].split("</script>", 1)[0]
        bundle = json.loads(data)
        self.assertEqual(bundle["baseline"], review(FIRST))
        self.assertEqual(bundle["review"], review(SECOND))
        self.assertEqual(html.count("data:application/octet-stream;base64,"), 6)
        self.assertNotIn("<script src=", html)

    def test_all_cli_workflows_and_input_errors(self):
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
            self.assertEqual(main(["ask", str(FIRST), "liability"]), 0)
            self.assertIn("unlimited liability", output.getvalue())
            self.assertEqual(main(["review", str(FIRST), "--playbook", str(SECURITY),
                                   "--out", str(self.folder / "r")]), 0)
            self.assertEqual(main(["compare", str(FIRST), str(SECOND), "--out", str(self.folder / "c")]), 0)
            self.assertEqual(main(["review", str(FIRST), "--out", str(self.folder / "r")]), 2)
            self.assertIn("new output folder", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
