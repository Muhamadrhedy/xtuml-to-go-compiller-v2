import unittest
from xtuml_go.parser import parse
from xtuml_go.visualizer import draw_class_diagram, draw_state_diagram, draw_action_diagram

class FakeCanvas:
    def __init__(self):
        self.calls = []
        self.options = {}
    def delete(self, *args): self.calls.append(("delete", args))
    def configure(self, **kwargs): self.options.update(kwargs)
    def create_text(self, *args, **kwargs): self.calls.append(("text", args, kwargs))
    def create_rectangle(self, *args, **kwargs): self.calls.append(("rectangle", args, kwargs))
    def create_line(self, *args, **kwargs): self.calls.append(("line", args, kwargs))
    def create_oval(self, *args, **kwargs): self.calls.append(("oval", args, kwargs))
    def create_polygon(self, *args, **kwargs): self.calls.append(("polygon", args, kwargs))
    def bbox(self, *args): return (0, 0, 1200, 900)

class VisualizerTests(unittest.TestCase):
    def setUp(self):
        self.model = parse("""class Person {\n +name: String\n}\nclass Student extends Person {\n +nim: String\n}\nassociation Person children Student 0..*\naction Enroll for Student {\n status = 1\n if status > 0 then\n  status = 2\n else\n  status = 0\n end\n return status\n}\nstate_machine StudentLifecycle for Student {\n initial New\n state New\n state Active\n transition New on Enroll guard status > 0 -> Active action Enroll\n}\n""")

    def test_class_renderer_draws_classes_and_relationships(self):
        canvas = FakeCanvas()
        draw_class_diagram(canvas, self.model)
        kinds = [call[0] for call in canvas.calls]
        self.assertIn("rectangle", kinds)
        self.assertIn("line", kinds)
        self.assertTrue(any("Student" in str(call) for call in canvas.calls))

    def test_state_renderer_draws_states_and_transitions(self):
        canvas = FakeCanvas()
        draw_state_diagram(canvas, self.model)
        self.assertTrue(any("New" in str(call) for call in canvas.calls))
        self.assertTrue(any("Enroll" in str(call) for call in canvas.calls))

    def test_action_renderer_draws_control_flow(self):
        canvas = FakeCanvas()
        draw_action_diagram(canvas, self.model)
        kinds = [call[0] for call in canvas.calls]
        self.assertIn("polygon", kinds)
        self.assertIn("rectangle", kinds)
        self.assertTrue(any("status" in str(call) for call in canvas.calls))

if __name__ == "__main__":
    unittest.main()
