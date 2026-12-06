"""Exercise the installed preview with synthetic history graphs and invalid inputs."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipapp


ROOT = Path(__file__).resolve().parents[1]
HEADER = "revision\taction\treason\n"


def node(revision, parents=(), pinned=False):
    """Describe a synthetic revision with optional parents and a pin."""
    return {"id": revision, "parents": list(parents), "pinned": pinned}


class PreviewTest(unittest.TestCase):
    """Run each report through the installed command outside its source directory."""

    def setUp(self):
        """Build the executable zipapp and reserve an isolated input path."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.app = self.work / "design-history-preview"
        self.history = self.work / "history.json"
        zipapp.create_archive(ROOT / "src", self.app, interpreter=sys.executable)

    def invoke(self):
        """Capture the exit code, output, and diagnostics from the installed app."""
        return subprocess.run([self.app, self.history], cwd=self.work, text=True, capture_output=True, timeout=5)

    def test_example_stays_unchanged(self):
        """Report stable results twice without changing the source history."""
        before = (ROOT / "examples/history.json").read_bytes()
        self.history.write_bytes(before)
        expected = (ROOT / "examples/expected.tsv").read_text()
        for _ in range(2):
            result = self.invoke()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, expected)
            self.assertEqual(self.history.read_bytes(), before)

    def test_shared_ancestors_and_unpinned_sibling(self):
        """Protect shared ancestors and keep a pin's reason even when another version needs it."""
        self.history.write_text(json.dumps([
            node("edit", ("pinned", "base"), True), node("base"),
            node("test", ("base",)), node("pinned", ("base",), True),
        ]))
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, HEADER + "base\tkeep\tdependency of a pinned revision\n"
                         "edit\tkeep\tpinned\npinned\tkeep\tpinned\ntest\tcandidate\tno pinned revision depends on it\n")

    def test_invalid_graphs_produce_no_candidates(self):
        """Reject absent parents, repeated revisions and cycles before output begins."""
        cases = [
            ([node("A", ("B",), True)], "A has unknown parent B"),
            ([node("A"), node("A")], "repeated revision ID"),
            ([node("A", ("B",)), node("B", ("A",)), node("C", pinned=True)], "dependency cycle"),
        ]
        for graph, expected in cases:
            with self.subTest(expected=expected):
                self.history.write_text(json.dumps(graph))
                result = self.invoke()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(expected, result.stderr)
