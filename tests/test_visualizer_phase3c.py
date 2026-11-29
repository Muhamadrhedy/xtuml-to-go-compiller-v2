import unittest
from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene

class Phase3CVisualizationTests(unittest.TestCase):
    def setUp(self):
        self.model = parse("""
class Employee {
  +name: String
}
association Employee manager Employee 0..1
association Employee subordinates Employee 0..*
action Process for Employee returns Integer {
  total = 0
  if total > 10 then
    total = total - 1
  else
    total = total + 1
  end
  counter = 0
  while counter < 3 do
    counter = counter + 1
  end
  return total
}
state_machine EmployeeLifecycle for Employee {
  initial Active
  state Active
  state Closed
  transition Active on Close guard total > 0 -> Closed
}
""")

    def test_self_associations_have_two_distinct_self_loop_edges(self):
        scene = build_scene("class", self.model)
        loops = [e for e in scene.edges if e.source == e.target == "class:Employee"]
        self.assertEqual(len(loops), 2)
        self.assertTrue(any("manager" in e.label for e in loops))
        self.assertTrue(any("subordinates" in e.label for e in loops))
        self.assertTrue(all(e.kind == "self_association" for e in loops))

    def test_if_else_has_true_false_and_merge_paths(self):
        scene = build_scene("action", self.model)
        kinds = [e.kind for e in scene.edges]
        labels = [e.label for e in scene.edges]
        self.assertIn("branch_true", kinds)
        self.assertIn("branch_false", kinds)
        self.assertIn("TRUE", labels)
        self.assertIn("FALSE", labels)
        self.assertIn("merge", kinds)
        self.assertTrue(any(n.label == "MERGE" for n in scene.nodes))

    def test_while_has_back_edge_and_exit_path(self):
        scene = build_scene("action", self.model)
        self.assertTrue(any(e.kind == "loop_back" and e.label == "BACK" for e in scene.edges))
        self.assertTrue(any(e.kind == "branch_false" and e.label == "FALSE" for e in scene.edges))
        self.assertTrue(any(n.label == "LOOP EXIT" for n in scene.nodes))

    def test_state_transitions_keep_source_and_target_direction(self):
        scene = build_scene("state", self.model)
        transition = next(e for e in scene.edges if e.kind == "transition")
        self.assertEqual(transition.source, "state:Employee.EmployeeLifecycle.Active")
        self.assertEqual(transition.target, "state:Employee.EmployeeLifecycle.Closed")
        self.assertIn("total > 0", transition.label)

if __name__ == "__main__":
    unittest.main()
