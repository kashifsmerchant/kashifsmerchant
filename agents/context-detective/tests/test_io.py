import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from context_detective import InputError, load_traces, load_corpus
from context_detective.__main__ import main

HERE = Path(__file__).parents[1] / "examples"


class InputTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.doc = {"id": "d", "source": "manual", "text": "terms"}

    def test_json_array_jsonl_and_ndjson(self):
        for name in ("records.jsonl", "records.ndjson", "records.json"):
            path = self.path / name
            path.write_text("\n" + json.dumps([self.doc] if name.endswith(".json") else self.doc),
                            encoding="utf-8-sig")
            self.assertEqual(load_corpus(path), [self.doc])

    def test_no_silent_permission_typo_or_invalid_fields(self):
        for changes in [
            {"permissons": ["private"]}, {"tenant": None}, {"permissions": "staff"},
            {"valid_from": "2025-02-29"}, {"valid_from": "2025-01-01", "expires_at": "2025-01-01"},
            {"id": " x "}, {"facts": {"bad": ["abc"]}}, {"facts": {"bad": None}},
        ]:
            path = self.path / "input.json"
            path.write_text(json.dumps([{**self.doc, **changes}]), encoding="utf-8")
            with self.subTest(changes=changes), self.assertRaises(InputError):
                load_corpus(path)

    def test_no_duplicate_keys_or_identifiers(self):
        path = self.path / "input.json"
        for content in ['[{"id":"a","id":"b"}]', json.dumps([self.doc, self.doc])]:
            path.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(InputError, "duplicate"):
                load_corpus(path)

    def test_trace_shape(self):
        record = load_traces(HERE / "traces.jsonl")[0]
        for change in [{"claims": [15]}, {"retrieved": ["d", "d"]}, {"as_of": "yesterday"}]:
            path = self.path / "broken.json"
            path.write_text(json.dumps([{**record, **change}]), encoding="utf-8")
            with self.assertRaisesRegex(InputError, "traces record 1"):
                load_traces(path)

    def test_jsonl_error_includes_line(self):
        path = self.path / "broken.jsonl"
        path.write_text('\n\n{"id":', encoding="utf-8")
        with self.assertRaisesRegex(InputError, "line 3"):
            load_traces(path)


class CliTest(unittest.TestCase):
    def call(self, *options):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(HERE / "traces.jsonl"), "--corpus", str(HERE / "corpus.json"), *options])
        return code, out.getvalue(), err.getvalue()

    def test_stdout_json_and_failure_gate(self):
        code, payload, err = self.call("--json", "-", "--fail-on", "error")
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertEqual(json.loads(payload)["summary"]["supported"], 1)

    def test_html_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            html, data = Path(d) / "review.html", Path(d) / "review.json"
            code, summary, err = self.call("--html", str(html), "--json", str(data))
            self.assertEqual((code, err), (0, ""))
            self.assertIn("Supported claims", summary)
            self.assertIn("returns-conflict", html.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["top_k"], 3)

    def test_input_or_output_collision_fails(self):
        for options in [("--json", str(HERE / "corpus.json")), ("--html", "a", "--json", "a")]:
            code, _, err = self.call(*options)
            self.assertEqual(code, 1)
            self.assertIn("differ", err)

    def test_invalid_depth(self):
        code, _, err = self.call("--top-k", "-1")
        self.assertEqual(code, 1)
        self.assertIn("positive integer", err)
