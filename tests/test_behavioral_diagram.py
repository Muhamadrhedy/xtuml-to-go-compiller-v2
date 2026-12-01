import unittest
import tempfile
from pathlib import Path

from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene, export_scene


class BehavioralDiagramTests(unittest.TestCase):
    def setUp(self):
        self.model = parse("""
class Order {
  +status: Integer
}
action MarkPaid for Order {
  status = 1
}
action OnEntry for Order {
  status = 2
}
state_machine OrderFlow for Order {
  initial Pending
  state Pending exit action OnEntry
  state Paid entry action MarkPaid
  transition Pending on Pay -> Paid action MarkPaid
}
""")

    def test_behavioral_scene_contains_state_and_action_nodes(self):
        scene = build_scene("behavioral", self.model)
        kinds = {node.kind for node in scene.nodes}
        self.assertIn("state", kinds)
        self.assertIn("start", kinds)
        self.assertIn("end", kinds)
        self.assertTrue(any(node.label == "STATE MACHINES" for node in scene.nodes))
        self.assertTrue(any(node.label == "ACTION FLOWS" for node in scene.nodes))

    def test_transition_and_entry_exit_actions_are_linked(self):
        scene = build_scene("behavioral", self.model)
        links = [edge for edge in scene.edges if edge.kind == "action_invocation"]
        labels = {edge.label for edge in links}
        self.assertIn("Pay invokes MarkPaid", labels)
        self.assertIn("entry: MarkPaid", labels)
        self.assertIn("exit: OnEntry", labels)
        transition_link = next(edge for edge in links if edge.label == "Pay invokes MarkPaid")
        self.assertEqual(transition_link.source, "state:Order.OrderFlow.Paid")
        self.assertEqual(transition_link.target, "action:Order.MarkPaid:start")


    def test_behavioral_scene_exports_to_svg(self):
        scene = build_scene("behavioral", self.model)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "behavioral.svg"
            export_scene(scene, output, "svg")
            content = output.read_text(encoding="utf-8")
        self.assertIn("STATE MACHINES", content)
        self.assertIn("ACTION FLOWS", content)
        self.assertIn("Pay invokes MarkPaid", content)

    def test_manual_positions_are_applied_to_integrated_nodes(self):
        positions = {"state:Order.OrderFlow.Pending": (123, 234)}
        scene = build_scene("behavioral", self.model, positions)
        pending = next(node for node in scene.nodes if node.id == "state:Order.OrderFlow.Pending")
        self.assertEqual((pending.x, pending.y), (123, 234))
        initial = next(node for node in scene.nodes if node.kind == "initial")
        self.assertLess(initial.x, pending.x)


if __name__ == "__main__":
    unittest.main()
