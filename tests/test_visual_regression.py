import json
import tempfile
import unittest
from pathlib import Path

from xtuml_go.compiler import compile_source, CompileError
from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene, build_behavioral_scene, export_scene
from xtuml_go.visual_qa import inspect_scene

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
POSITIVE = [
    "01_full_feature_model.xtuml",
    "02_class_relationships.xtuml",
    "03_state_machine.xtuml",
    "04_action_language.xtuml",
    "05_parser_smoke.xtuml",
    "action_language.xtuml",
    "state_machine_enhanced.xtuml",
    "student_order.xtuml",
]
NEGATIVE = [
    "negative_01_unknown_parent.xtuml",
    "negative_02_invalid_cardinality.xtuml",
    "negative_03_missing_state_action.xtuml",
]

class VisualRegressionTests(unittest.TestCase):
    def test_all_positive_examples_compile_and_build_all_scenes(self):
        for filename in POSITIVE:
            with self.subTest(example=filename):
                source = (EXAMPLES / filename).read_text(encoding="utf-8")
                compile_source(source)
                model = parse(source)
                scenes = {
                    "class": build_scene("class", model),
                    "state": build_scene("state", model),
                    "action": build_scene("action", model),
                    "behavioral": build_behavioral_scene(model),
                }
                for name, scene in scenes.items():
                    qa = inspect_scene(scene)
                    self.assertEqual(qa.missing_endpoints, 0, (filename, name, qa))
                    self.assertEqual(qa.overlapping_node_pairs, 0, (filename, name, qa))
                    self.assertEqual(qa.orthogonal_route_violations, 0, (filename, name, qa))
                    self.assertEqual(qa.obstacle_collisions, 0, (filename, name, qa))

    def test_all_negative_examples_are_rejected(self):
        for filename in NEGATIVE:
            with self.subTest(example=filename):
                source = (EXAMPLES / filename).read_text(encoding="utf-8")
                with self.assertRaises(CompileError):
                    compile_source(source)

    def test_behavioral_scene_preserves_all_state_and_action_edges(self):
        source = (EXAMPLES / "01_full_feature_model.xtuml").read_text(encoding="utf-8")
        model = parse(source)
        state = build_scene("state", model)
        action = build_scene("action", model)
        behavioral = build_behavioral_scene(model)
        expected = len(state.edges) + len(action.edges) + sum(
            1 for edge in behavioral.edges if edge.kind == "invocation"
        )
        self.assertEqual(len(behavioral.edges), expected)
        behavioral_pairs = [(e.source, e.target, e.kind, e.label) for e in behavioral.edges]
        for edge in state.edges + action.edges:
            self.assertIn((edge.source, edge.target, edge.kind, edge.label), behavioral_pairs)

    def test_every_positive_example_exports_png_and_svg(self):
        with tempfile.TemporaryDirectory() as temp:
            for filename in POSITIVE:
                source = (EXAMPLES / filename).read_text(encoding="utf-8")
                model = parse(source)
                for name, scene in (
                    ("class", build_scene("class", model)),
                    ("behavioral", build_behavioral_scene(model)),
                ):
                    with self.subTest(example=filename, diagram=name):
                        png = Path(temp) / f"{Path(filename).stem}_{name}.png"
                        svg = Path(temp) / f"{Path(filename).stem}_{name}.svg"
                        export_scene(scene, png, "png", scale=1)
                        export_scene(scene, svg, "svg")
                        self.assertGreater(png.stat().st_size, 100)
                        self.assertIn("<svg", svg.read_text(encoding="utf-8"))

    def test_qa_report_is_json_serializable(self):
        model = parse((EXAMPLES / "01_full_feature_model.xtuml").read_text(encoding="utf-8"))
        report = inspect_scene(build_behavioral_scene(model)).to_dict()
        self.assertGreater(report["edge_count"], 0)
        self.assertEqual(report["missing_endpoints"], 0)
        json.dumps(report)

if __name__ == "__main__":
    unittest.main()
