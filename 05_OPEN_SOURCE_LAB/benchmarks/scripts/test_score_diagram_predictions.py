#!/usr/bin/env python3
"""Unit tests for geometry scoring; oracle data tests the scorer, not a detector."""
import importlib.util, json, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("score_diagram_predictions.py")
spec = importlib.util.spec_from_file_location("score_diagram_predictions", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ScorerTests(unittest.TestCase):
    def setUp(self):
        self.truth = {"cases":[{"id":"positive","nodes":[
            {"label":"A","center":[10,10]},{"label":"B","center":[30,10]}],
            "edges":[{"source":"A","target":"B","polyline":[[15,10],[25,10]]}]},
            {"id":"negative","nodes":[],"edges":[]}]}

    def test_perfect_oracle_predictions_score_one(self):
        pred = {"cases":[{"id":"positive","nodes":[{"center":[10,10]},{"center":[30,10]}],
            "edges":[{"source":"A","target":"B","polyline":[[15,10],[25,10]]}]},
            {"id":"negative","nodes":[],"edges":[]}]}
        result = module.evaluate(self.truth,pred,1,1)
        self.assertEqual(result["nodes"]["f1"],1)
        self.assertEqual(result["edges"]["f1"],1)
        self.assertFalse(result["detectorExecuted"])

    def test_empty_predictions_are_all_false_negatives(self):
        result = module.evaluate(self.truth,{"cases":[]},1,1)
        self.assertEqual((result["nodes"]["tp"],result["nodes"]["fp"],result["nodes"]["fn"]),(0,0,2))
        self.assertEqual((result["edges"]["tp"],result["edges"]["fp"],result["edges"]["fn"]),(0,0,1))

    def test_false_positive_and_missed_node(self):
        pred={"cases":[{"id":"positive","nodes":[{"center":[100,100]}],"edges":[]}]}
        result=module.evaluate(self.truth,pred,1,1)
        self.assertEqual((result["nodes"]["tp"],result["nodes"]["fp"],result["nodes"]["fn"]),(0,1,2))

    def test_connector_direction_must_match(self):
        pred={"cases":[{"id":"positive","nodes":[],"edges":[
            {"source":"B","target":"A","polyline":[[25,10],[15,10]]}]}]}
        result=module.evaluate(self.truth,pred,1,1)
        self.assertEqual((result["edges"]["tp"],result["edges"]["fp"],result["edges"]["fn"]),(0,1,1))

if __name__ == "__main__":
    unittest.main(verbosity=2)
