# Performance Fix — V11

## Root cause
The compiler pipeline itself was not the source of the reported ~3 second delay. Profiling the supplied `01_full_feature_model.xtuml` showed:
- `compile_source()` (parse + semantic validation + Go generation): approximately 0.003 s in this environment.
- The old orthogonal Behavioral Diagram routing pass: approximately 3.3 s for 39 edges.
- GUI zoom handlers called `_refresh_diagrams()`, which rebuilt both scenes and reran layout/routing on every zoom step.
- Drag motion also called `_refresh_diagrams()` for every mouse-move event.

## Changes
1. Router candidate generation now limits detour channels to the eight nearest obstacle boundaries per axis while retaining all endpoint ports and the full obstacle set.
2. Candidate routes that collide with obstacles skip crossing/overlap scoring because their collision penalty already dominates any collision-free candidate.
3. GUI zoom/scroll-wheel zoom scales existing Canvas items and fonts incrementally; it does not rebuild scenes or rerun routing.
4. Zoom font sizes are calculated from stored base fonts to avoid rounding drift after repeated zoom in/out.
5. Dragging moves only the selected node's Canvas items during pointer motion. Connected edges are rerouted once on mouse release.
6. `compile_source()` now returns the parsed model in `CompileResult`; GUI reuses it instead of parsing the editor contents a second time.

## Validation
Using the supplied `01_full_feature_model.xtuml`:
- Orthogonal routing average: approximately 0.47 s (Python benchmark, repeated runs).
- GUI compile + render: approximately 0.49 s (Tkinter under Xvfb).
- Five zoom steps: approximately 0.046 s.
- Reset zoom: approximately 0.004 s.
- Fit: approximately 0.033 s.
- Behavioral scene: 40 nodes, 39 edges.

Test suites:
- `python -m compileall -q xtuml_go tests`: PASS
- `python -m unittest discover -s tests -v`: 58/58 PASS
- `python run_acceptance_tests.py`: PASS
- Tkinter smoke test under Xvfb: PASS

## Limitations
The timings above are measured in the provided Linux/Xvfb environment, not on the user's Windows machine. They are useful for confirming that zoom no longer triggers layout/routing and that the router is substantially cheaper, but actual Windows performance still needs confirmation.
