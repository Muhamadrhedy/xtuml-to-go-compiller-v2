import unittest
from xtuml_go.parser import parse
from xtuml_go.visualizer import draw_class_diagram, draw_state_diagram, draw_action_diagram, build_scene, build_behavioral_scene, _scene_routes
from xtuml_go.routing import edge_label_positions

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

    def test_behavioral_scene_integrates_state_action_and_invocation(self):
        scene = build_behavioral_scene(self.model)
        node_ids = {node.id for node in scene.nodes}
        self.assertIn("lane:state", node_ids)
        self.assertIn("lane:action", node_ids)
        self.assertIn("state:Student.StudentLifecycle.New", node_ids)
        self.assertIn("action:Student.Enroll:start", node_ids)
        self.assertTrue(any(edge.kind == "invocation" for edge in scene.edges))
        invocation_edges = [edge for edge in scene.edges if edge.kind == "invocation"]
        self.assertTrue(any(edge.target == "action:Student.Enroll:start" for edge in invocation_edges))

    def test_scene_edges_use_orthogonal_routes(self):
        for scene in (build_scene("class", self.model), build_behavioral_scene(self.model)):
            routes = _scene_routes(scene)
            self.assertEqual(len(routes), sum(edge.source != edge.target for edge in scene.edges))
            for points in routes.values():
                for start, end in zip(points, points[1:]):
                    self.assertTrue(
                        abs(start[0] - end[0]) < 1e-6 or abs(start[1] - end[1]) < 1e-6,
                        "Every routed connector segment must be horizontal or vertical",
                    )

    def test_edge_labels_have_deterministic_clear_positions(self):
        scene = build_scene("class", self.model)
        routes = _scene_routes(scene)
        first = edge_label_positions(scene, routes)
        second = edge_label_positions(scene, routes)
        self.assertEqual(first, second)
        self.assertTrue(first)
        for edge_index, (x, y, width) in first.items():
            self.assertGreater(width, 0)
            edge = scene.edges[edge_index]
            for node in scene.nodes:
                if node.id in (edge.source, edge.target):
                    continue
                self.assertFalse(
                    x-width/2 < node.x+node.w and x+width/2 > node.x and
                    y-9 < node.y+node.h and y+9 > node.y,
                    f"Label for edge {edge_index} overlaps {node.id}",
                )

    def test_behavioral_invocation_cards_include_source_context(self):
        scene = build_behavioral_scene(self.model)
        cards = [node for node in scene.nodes if node.kind == "invoke"]
        self.assertTrue(cards)
        self.assertTrue(all(node.details for node in cards))
        self.assertTrue(all(node.h >= 48 for node in cards))

    def test_behavioral_scene_exports_png_and_svg(self):
        import tempfile
        from pathlib import Path
        from xtuml_go.visualizer import export_scene
        scene = build_behavioral_scene(self.model)
        with tempfile.TemporaryDirectory() as folder:
            png = Path(folder) / "behavioral.png"
            svg = Path(folder) / "behavioral.svg"
            export_scene(scene, png, "png", scale=1)
            export_scene(scene, svg, "svg")
            self.assertTrue(png.exists() and png.stat().st_size > 0)
            self.assertIn("<svg", svg.read_text(encoding="utf-8"))
            self.assertIn("CALL Enroll", svg.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
