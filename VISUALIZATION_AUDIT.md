# V11 Visualization Audit

## Source map

| Concern | Module | Main API / responsibilities |
|---|---|---|
| Scene data | `xtuml_go/scene.py` | `Node`, `Edge`, `Scene` shared data structures |
| Class layout | `xtuml_go/class_layout.py` | `ClassLayoutEngine`, connected components, layered placement, component packing |
| Behavioral layout | `xtuml_go/behavioral_layout.py` | `BehavioralLayoutEngine`, state/action composition, action-group placement, invocation cards |
| Shared routing | `xtuml_go/routing.py` | `OrthogonalRoutingEngine`, `_route_orthogonal`, `_scene_routes`, obstacle avoidance, crossing/overlap scoring, label placement |
| Visual QA | `xtuml_go/visual_qa.py` | node overlap, missing endpoints, orthogonal segments, obstacle collisions, edge crossings, spacing, occupancy, bounds |
| Scene/render/export facade | `xtuml_go/visualizer.py` | compatibility `build_scene`, `build_behavioral_scene`, Tk drawing, PNG/SVG export |
| GUI | `xtuml_go/gui.py` | compile/refresh, diagram tabs, drag, auto-layout, zoom, Fit, Center, save/load positions, export |

## Important correction

The previous behavioral composer copied action nodes but did not append all action control-flow edges to the integrated scene. The V11 audit refactor now copies every action edge after preserving the original node IDs and transforms. The regression test compares every state/action edge against the integrated behavioral scene.

## GUI audit map

- `_refresh_diagrams`: builds class and behavioral scenes and renders them.
- `_apply_canvas_zoom`, `zoom_diagram`, `reset_zoom`, `_wheel_zoom`: zoom.
- `fit_diagram`, `_center_canvas_content`, `center_diagram`: fit and center viewport.
- `_drag_start`, `_drag_move`, `_drag_end`: manual node positioning.
- `auto_layout`, `save_layout`, `load_layout`: layout lifecycle.
- `export_active`, `export_all`: PNG/SVG export.

## Regression and visual QA

Run:

```bash
python -m compileall -q xtuml_go tests
python -m unittest discover -s tests -v
python run_acceptance_tests.py
python run_visual_qa.py --export-dir visual_qa_output
```

The visual QA runner inspects 8 positive fixtures and rejects 3 negative fixtures. For every positive fixture it builds Class, State, Action, and Behavioral scenes and exports Class/Behavioral PNG and SVG previews when an export directory is supplied.

Latest automated report:
- 8 positive examples
- 3 negative examples correctly rejected
- 32 scenes inspected
- 221 nodes and 190 edges inspected
- no missing endpoints
- no overlapping nodes
- no non-orthogonal or missing routes
- no route-obstacle collisions
- one edge crossing remains in `03_state_machine.xtuml`; see `visual_qa_report.json`

## GUI validation boundary

The GUI smoke test was run under Xvfb and covered application startup, compilation of the full-feature fixture, rendering of the integrated 39-edge behavioral scene, diagram-tab switching, Fit, and Center. This verifies Tkinter startup/render flow in a virtual display, but it is not a native Windows GUI test. Native Windows font metrics, mouse-wheel behavior, drag feel, and display scaling still need confirmation on the user's machine.
