"""Run full fixture regression and diagram geometry QA.

Usage:
    python run_visual_qa.py
    python run_visual_qa.py --export-dir visual_qa_output
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from xtuml_go.compiler import compile_source, CompileError
from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene, build_behavioral_scene, export_scene
from xtuml_go.visual_qa import inspect_scene

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
POSITIVE = [
    "01_full_feature_model.xtuml", "02_class_relationships.xtuml",
    "03_state_machine.xtuml", "04_action_language.xtuml",
    "05_parser_smoke.xtuml", "action_language.xtuml",
    "state_machine_enhanced.xtuml", "student_order.xtuml",
]
NEGATIVE = [
    "negative_01_unknown_parent.xtuml", "negative_02_invalid_cardinality.xtuml",
    "negative_03_missing_state_action.xtuml",
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-dir", type=Path, default=None)
    args = parser.parse_args()
    if args.export_dir:
        args.export_dir.mkdir(parents=True, exist_ok=True)

    report = {"positive_examples": {}, "negative_examples": {}, "summary": {}}
    total_scenes = total_nodes = total_edges = 0
    for filename in POSITIVE:
        source = (EXAMPLES / filename).read_text(encoding="utf-8")
        compile_result = compile_source(source)
        model = parse(source)
        scenes = {
            "class": build_scene("class", model),
            "state": build_scene("state", model),
            "action": build_scene("action", model),
            "behavioral": build_behavioral_scene(model),
        }
        entry = {"classes": compile_result.class_count, "diagrams": {}}
        for kind, scene in scenes.items():
            metrics = inspect_scene(scene).to_dict()
            entry["diagrams"][kind] = metrics
            total_scenes += 1
            total_nodes += metrics["node_count"]
            total_edges += metrics["edge_count"]
            if args.export_dir and kind in ("class", "behavioral"):
                stem = Path(filename).stem
                for fmt in ("png", "svg"):
                    export_scene(scene, args.export_dir / f"{stem}_{kind}.{fmt}", fmt)
            if metrics["missing_endpoints"] or metrics["overlapping_node_pairs"]:
                raise AssertionError(f"{filename}/{kind}: invalid scene geometry {metrics}")
            if metrics["orthogonal_route_violations"] or metrics["obstacle_collisions"]:
                raise AssertionError(f"{filename}/{kind}: invalid edge routing {metrics}")
        # Behavioral view must include every state and action control-flow edge.
        expected = len(scenes["state"].edges) + len(scenes["action"].edges)
        actual = [(e.source, e.target, e.kind, e.label) for e in scenes["behavioral"].edges]
        for edge in scenes["state"].edges + scenes["action"].edges:
            if (edge.source, edge.target, edge.kind, edge.label) not in actual:
                raise AssertionError(f"{filename}: behavioral view lost edge {edge}")
        entry["behavioral_source_edges"] = expected
        report["positive_examples"][filename] = entry

    for filename in NEGATIVE:
        source = (EXAMPLES / filename).read_text(encoding="utf-8")
        try:
            compile_source(source)
        except CompileError as exc:
            report["negative_examples"][filename] = {"rejected": True, "reason": str(exc).splitlines()[0]}
        else:
            raise AssertionError(f"Negative fixture unexpectedly compiled: {filename}")

    report["summary"] = {
        "positive_examples": len(POSITIVE),
        "negative_examples": len(NEGATIVE),
        "scenes_inspected": total_scenes,
        "nodes_inspected": total_nodes,
        "edges_inspected": total_edges,
        "result": "PASS",
    }
    output = json.dumps(report, indent=2, ensure_ascii=False)
    (ROOT / "visual_qa_report.json").write_text(output, encoding="utf-8")
    print(output)
    if args.export_dir:
        print(f"\nPNG/SVG exports written to: {args.export_dir}")

if __name__ == "__main__":
    main()
