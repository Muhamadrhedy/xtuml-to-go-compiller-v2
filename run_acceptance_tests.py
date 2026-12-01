"""Acceptance test runner for the xtUML to Go Compiler Phase 3B.

Run from this folder:
    python run_acceptance_tests.py

Positive fixtures must compile. Negative fixtures must be rejected.
The script also checks semantic output and diagram scene coverage.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from xtuml_go.compiler import compile_source, CompileError
from xtuml_go.parser import parse
from xtuml_go.visualizer import build_scene

EXAMPLES = ROOT / "examples"
positive = [
    "01_full_feature_model.xtuml",
    "02_class_relationships.xtuml",
    "03_state_machine.xtuml",
    "04_action_language.xtuml",
    "05_parser_smoke.xtuml",
]
negative = [
    "negative_01_unknown_parent.xtuml",
    "negative_02_invalid_cardinality.xtuml",
    "negative_03_missing_state_action.xtuml",
]

def check(condition, message):
    if not condition:
        raise AssertionError(message)

def main():
    print("=== POSITIVE TESTS: PARSING + VALIDATION + TRANSLATION ===")
    models = {}
    outputs = {}
    for filename in positive:
        source = (EXAMPLES / filename).read_text(encoding="utf-8")
        result = compile_source(source)
        model = parse(source)
        models[filename] = model
        outputs[filename] = result.output
        print(f"[PASS] {filename}: {result.class_count} class(es), {len(result.warnings)} warning(s)")

    print("\\n=== NEGATIVE TESTS: INVALID MODELS MUST BE REJECTED ===")
    for filename in negative:
        source = (EXAMPLES / filename).read_text(encoding="utf-8")
        try:
            compile_source(source)
        except CompileError as exc:
            print(f"[PASS] {filename}: correctly rejected ({str(exc).splitlines()[0]})")
        else:
            raise AssertionError(f"{filename} seharusnya ditolak, tetapi berhasil dikompilasi.")

    print("\\n=== SEMANTIC ASSERTIONS ===")
    full = models["01_full_feature_model.xtuml"]
    generated = outputs["01_full_feature_model.xtuml"]

    # Inheritance / specialization
    check("type Person interface" in generated, "Abstract parent Person tidak menjadi Go interface.")
    check("type Student struct" in generated and "type Lecturer struct" in generated,
          "Concrete specializations tidak dibuat sebagai struct.")
    check("Person" in generated, "Relasi generalisasi tidak ditemukan.")

    # Multiplicity / cardinality mapping
    expected_fields = [
        "Items []OrderItem",       # 1..*
        "Product Product",         # exactly 1
        "Manager *Employee",       # 0..1
        "Subordinates []Employee", # 0..*
        "Members []Employee",      # bounded 2..5 (represented as slice)
    ]
    for snippet in expected_fields:
        check(snippet in generated, f"Mapping multiplicity/cardinality tidak ditemukan: {snippet}")

    # Self-association (Employee -> Employee)
    employee = next(c for c in full.classes if c.name == "Employee")
    self_links = [a for a in full.associations if a.source == a.target == "Employee"]
    check(len(self_links) == 2, "Self-association Employee tidak seluruhnya ter-parse.")
    check(any(a.field_name == "manager" for a in self_links), "Role manager tidak ditemukan.")
    check(any(a.field_name == "subordinates" for a in self_links), "Role subordinates tidak ditemukan.")

    print("[PASS] Generalization + specialization")
    print("[PASS] Multiplicity/cardinality: 1, 0..1, 1..*, 0..*, 2..5")
    print("[PASS] Self-association: Employee.manager dan Employee.subordinates")

    print("\\n=== DIAGRAM SCENE ASSERTIONS ===")
    class_scene = build_scene("class", full)
    state_scene = build_scene("state", full)
    action_scene = build_scene("action", full)
    behavioral_scene = build_scene("behavioral", full)
    check(len(class_scene.nodes) == len(full.classes), "Class diagram tidak menampilkan semua class.")
    check(any(e.kind == "inheritance" for e in class_scene.edges), "Generalization edge tidak muncul.")
    check(any("manager" in e.label for e in class_scene.edges), "Self-association edge tidak muncul.")
    check(len(state_scene.nodes) >= 4 and len(state_scene.edges) >= 3,
          "State diagram tidak menampilkan state/transition secara lengkap.")
    check(any("Price" in e.label for e in state_scene.edges), "Guard tidak muncul pada label transition.")
    check(len(action_scene.nodes) >= 10 and len(action_scene.edges) >= 5,
          "Action diagram tidak menampilkan blok/statement yang cukup.")
    check(any(n.kind == "decision" for n in action_scene.nodes), "Node IF/WHILE tidak divisualisasikan.")
    check(any(n.label == "STATE MACHINES" for n in behavioral_scene.nodes),
          "Integrated Behavioral Diagram tidak menampilkan area State Machine.")
    check(any(n.label == "ACTION FLOWS" for n in behavioral_scene.nodes),
          "Integrated Behavioral Diagram tidak menampilkan area Action Flow.")
    check(any(e.kind == "action_invocation" for e in behavioral_scene.edges),
          "Relasi pemanggilan action dari state machine tidak divisualisasikan.")
    print(f"[PASS] Class diagram: {len(class_scene.nodes)} node, {len(class_scene.edges)} edge")
    print(f"[PASS] State diagram: {len(state_scene.nodes)} node, {len(state_scene.edges)} edge")
    print(f"[PASS] Action diagram: {len(action_scene.nodes)} node, {len(action_scene.edges)} edge")
    print(f"[PASS] Integrated Behavioral Diagram: {len(behavioral_scene.nodes)} node, {len(behavioral_scene.edges)} edge")

    print("\\nALL ACCEPTANCE CHECKS PASSED.")
    print("Catatan: ini menguji subset xtUML yang memang didukung project, bukan seluruh spesifikasi UML.")

if __name__ == "__main__":
    main()
