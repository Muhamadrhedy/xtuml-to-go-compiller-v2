import os, tempfile, unittest
from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene, export_scene

class Phase3BTests(unittest.TestCase):
    def setUp(self):
        self.model = parse("""
class Person {
  +name: String
}
class Student extends Person {
  +nim: String
}
class Order {
  +total: Integer
}
association Person children Student 0..*
action Enroll for Student {
  status = 1
  if status > 0 then
    status = 2
  else
    status = 0
  end
  return status
}
action Calculate for Order {
  total = 10
  return total
}
state_machine StudentLifecycle for Student {
  initial New
  state New
  state Active
  transition New on Enroll -> Active
}
state_machine OrderLifecycle for Order {
  initial Created
  state Created
  state Paid
  transition Created on Pay -> Paid
}
""")

    def test_state_scene_contains_all_machines(self):
        scene=build_scene("state",self.model)
        labels=[n.label for n in scene.nodes]
        self.assertIn("New",labels); self.assertIn("Created",labels)
        self.assertEqual(sum(n.kind=="state" for n in scene.nodes),4)

    def test_action_scene_contains_all_actions(self):
        scene=build_scene("action",self.model)
        labels=[n.label for n in scene.nodes]
        self.assertIn("START",labels); self.assertIn("END",labels)
        self.assertTrue(any("IF status" in x for x in labels))
        self.assertGreaterEqual(sum(n.kind=="start" for n in scene.nodes),2)

    def test_manual_positions_are_used(self):
        positions={"class:Person":(500,400)}
        scene=build_scene("class",self.model,positions)
        person=next(n for n in scene.nodes if n.id=="class:Person")
        self.assertEqual((person.x,person.y),(500,400))

    def test_svg_and_png_exports(self):
        scene=build_scene("class",self.model)
        with tempfile.TemporaryDirectory() as d:
            svg=os.path.join(d,"diagram.svg"); png=os.path.join(d,"diagram.png")
            export_scene(scene,svg,"svg"); export_scene(scene,png,"png")
            with open(svg, encoding="utf-8") as f:
                self.assertTrue(f.read().startswith("<svg"))
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

if __name__=="__main__": unittest.main()
