import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from build_operational_map import build_operational_map


class BuildOperationalMapTests(unittest.TestCase):
    def make_inputs(self, temp: Path):
        repo = temp / "repo"
        knowledge = repo / "03_KNOWLEDGE_GRAPH"
        knowledge.mkdir(parents=True)
        command_center = knowledge / "command-center.html"
        command_center.write_text(
            '<html><head><script src="./graphify-code-intelligence.js"></script>'
            '<script id="sach-troi-graphify-data" type="application/json">null</script>'
            '</head><body>operational map</body></html>',
            encoding="utf-8",
        )
        (knowledge / "graphify-code-intelligence.js").write_text(
            "window.SachTroiGraphify = { ready: true };",
            encoding="utf-8",
        )
        graph_json = temp / "graph.json"
        graph_json.write_text(json.dumps({
            "built_at_commit": "0123456789abcdef0123456789abcdef01234567",
            "graph": {"schema_version": 1, "graphify_version": "0.9.124"},
            "nodes": [
                {"id": "a", "label": "A", "source_file": "src/a.js", "source_location": "L1", "file_type": "code", "community": 1, "community_name": "Community 1"},
                {"id": "b", "label": "B", "source_file": "src/b.js", "source_location": "L2", "file_type": "code", "community": 1, "community_name": "Community 1"},
                {"id": "doc", "label": "</script><script>alert(1)</script>", "source_file": "docs/c.md", "source_location": "L3", "file_type": "concept"},
            ],
            "links": [
                {"source": "a", "target": "b", "relation": "imports", "confidence": "EXTRACTED"},
                {"source": "a", "target": "doc", "relation": "rationale_for", "confidence": "INFERRED"},
            ],
        }), encoding="utf-8")
        graph_html = temp / "graph.html"
        graph_html.write_text("<html>native Graphify viewer</html>", encoding="utf-8")
        graph_report = temp / "GRAPH_REPORT.md"
        graph_report.write_text("# Graph report", encoding="utf-8")
        return repo, command_center, graph_json, graph_html, graph_report

    def test_builds_self_contained_command_center_with_code_only_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            repo, command_center, graph_json, graph_html, graph_report = self.make_inputs(temp)
            output = temp / "artifact"
            result = build_operational_map(
                repo_root=repo,
                graph_json=graph_json,
                command_center=command_center,
                output_dir=output,
                graph_html=graph_html,
                graph_report=graph_report,
            )
            self.assertEqual(result, output / "command-center.html")
            html = result.read_text(encoding="utf-8")
            self.assertNotIn('<script src="./graphify-code-intelligence.js"></script>', html)
            self.assertIn("window.SachTroiGraphify", html)
            self.assertTrue((output / "graph.html").is_file())
            self.assertTrue((output / "GRAPH_REPORT.md").is_file())
            self.assertTrue((output / "graph.json").is_file())
            self.assertTrue((output / "graphify-meta.json").is_file())
            self.assertTrue((output / "README.txt").is_file())
            readme = (output / "README.txt").read_text(encoding="utf-8")
            self.assertIn("FAST PATH", readme)
            self.assertIn("Direct dependency panels show direct graph edges", readme)
            self.assertIn("not yet registered as an active JCode tool", readme)

            match = re.search(
                r'<script id="sach-troi-graphify-data" type="application/json">(.*?)</script>',
                html,
                re.DOTALL,
            )
            self.assertIsNotNone(match)
            payload = json.loads(match.group(1))
            self.assertEqual(payload["built_at_commit"], "0123456789abcdef0123456789abcdef01234567")
            self.assertEqual(len(payload["nodes"]), 2)
            self.assertEqual(len(payload["links"]), 1)
            self.assertEqual({node["source_file"] for node in payload["nodes"]}, {"src/a.js", "src/b.js"})
            self.assertNotIn("</script><script>alert(1)", html)

    def test_refuses_to_write_generated_artifact_inside_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            repo, command_center, graph_json, graph_html, graph_report = self.make_inputs(temp)
            with self.assertRaises(ValueError):
                build_operational_map(
                    repo_root=repo,
                    graph_json=graph_json,
                    command_center=command_center,
                    output_dir=repo / "generated",
                    graph_html=graph_html,
                    graph_report=graph_report,
                )

    def test_requires_the_data_placeholder_in_command_center(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            repo, command_center, graph_json, graph_html, graph_report = self.make_inputs(temp)
            command_center.write_text("<html><head></head></html>", encoding="utf-8")
            with self.assertRaises(ValueError):
                build_operational_map(
                    repo_root=repo,
                    graph_json=graph_json,
                    command_center=command_center,
                    output_dir=temp / "artifact",
                    graph_html=graph_html,
                    graph_report=graph_report,
                )


if __name__ == "__main__":
    unittest.main()
