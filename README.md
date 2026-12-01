# xtUML to Go Compiler (Python GUI)

An educational compiler project that translates a documented subset of UML/xtUML class models and simple state machines into Go source code.

## Run
Requires Python 3.10+ with Tkinter.

```bash
python main.py
```

No third-party runtime packages are required.

## Run tests
From the project root:

```bash
python -m unittest discover -s tests -v
```

## Compiler pipeline
1. **Lexer** (`xtuml_go/lexer.py`) tokenizes identifiers, symbols, directives and line breaks.
2. **Parser** (`xtuml_go/parser.py`) performs recursive-descent parsing and creates an IR.
3. **IR** (`xtuml_go/model.py`) stores classes, attributes, operations, inheritance, states and transitions.
4. **Semantic analysis** (`xtuml_go/semantic.py`) checks duplicate classes/members, parent references, inheritance cycles, identifiers, and state machine consistency.
5. **Code generation** (`xtuml_go/codegen.py`) emits Go structs, constructors, method stubs, and state-machine transition scaffolding.
6. **GUI** (`xtuml_go/gui.py`) supports loading/editing source, compiling, viewing diagnostics, and saving `.go`.

## Supported class syntax

```plantuml
@startuml
class Student {
  +name: String
  -age: Integer
  +IsAdult(): Boolean
  +ChangeName(newName: String): String
}
@enduml
```

- `+` public -> exported Go identifier
- `-` private -> unexported Go identifier
- `#` and `~` are currently treated as non-public
- `class Child extends Parent { ... }` supports single-parent generalization using Go struct embedding when the parent is concrete
- `abstract class Parent { ... }` models an abstract classifier as a Go interface; abstract classifiers in this subset may declare operations but not attributes
- A concrete specialization of an abstract parent must provide matching operation signatures; Go interface implementation is implicit
- Types: `String`, `Integer`, `Boolean`, `Float`, `Double`, `Long`, `Date`, `List<Type>`, `Type[]`, `Optional<Type>`, and custom Go type names

## Supported generalization and specialization DSL

Concrete parent/child model:

```text
class Person {
  +name: String
}
class Student extends Person {
  +studentId: String
}
```

The generated `Student` struct embeds `Person`.

Abstract parent with a concrete specialization:

```text
abstract class Payment {
  +Pay(amount: Integer): Boolean
}
class CashPayment extends Payment {
  +Pay(amount: Integer): Boolean
}
```

The abstract classifier is generated as a Go interface. The concrete specialization must implement each declared operation with a matching parameter and return signature. This subset intentionally restricts abstract classes to operations only; attributes on an abstract class are rejected because Go interfaces do not contain data fields.

## Supported association DSL

Declare classes first, then use:

```text
association Student courses Course 0..*
association Student advisor Teacher 0..1
association Order invoice Invoice 1
association Team members Member 1..*
association Employee manager Employee 0..1
```

- `1` / `one` -> one target value (`Target`)
- `0..1` / `optional` -> pointer to target (`*Target`)
- `0..*` / `many` and `1..*` -> slice (`[]Target`)
- `2..5` -> slice representation with the declared cardinality retained in IR; runtime bounds enforcement is not yet implemented
- Self-association is supported through a relationship field targeting the same class

This explicit DSL is used instead of attempting to parse every possible PlantUML association notation.

## Supported state machine DSL

Declare the owner class before the state machine:

```text
class Order {
  +id: String
}
state_machine OrderLifecycle for Order {
  initial Pending
  state Pending
  state Paid
  transition Pending on Pay -> Paid action MarkPaid
}
```

Generated Go contains state constants and a transition handler scaffold. **Important:** the current version does not persist runtime state or execute action bodies. It generates scaffolding and TODO comments, not complete behavioral semantics.

## Example workflow
1. Launch the GUI.
2. Click **Load example** or **Open UML**.
3. Edit the source model.
4. Click **Compile**.
5. Read errors/warnings in the diagnostics panel.
6. Save generated code with **Save Go**.

## Current limitations
- This is a compiler for a documented subset, not a complete implementation of the xtUML standard.
- It does not read native xtUML project databases/models or every PlantUML construct.
- Generalization is single-parent only. Concrete parents use Go struct embedding; abstract parents use Go interfaces. Multiple inheritance, abstract attributes, and full UML substitutability rules are outside the current subset.
- Associations support the explicit `association Source field Target cardinality` DSL; full PlantUML association syntax, inverse navigation, and runtime cardinality enforcement are not implemented.
- State-machine transitions update stored runtime state; state-machine actions are still comments/TODOs and require user implementation.
- Constructors use all declared attributes as arguments; defaults are not yet applied.
- Generated code can require user-written action logic, custom type declarations, or further project-level integration.

## Recommended future extensions
- Generate persistent state fields and executable transition logic.
- Add full association inverse navigation and runtime multiplicity enforcement.
- Improve Go identifier collision checks and use `gofmt`.
- Add source mapping / line diagnostics and compilation report export.
- Add model-based tests for state transition coverage.

## UI Theme

The desktop interface uses the Color Hunt-inspired palette:
- Deep Navy `#0C2C55` for the header and identity
- Teal `#296374` for primary actions
- Soft Cyan `#629FAF` for accents and status indicators
- Warm Ivory `#EDEEDC` for the application background

Compiler success, error, and save notifications use custom themed dialogs. The source editor remains dark and the generated Go panel remains light for contrast.


## Phase 2 — Action Language subset

The compiler now supports a deliberately limited textual Action Language syntax:

```text
class Order {
    Price: Integer
}
action Calculate for Order returns Integer {
    total = 10 * 2
    if total > 100 then
        result = total
    else
        result = 0
    end
    return result
}
```

Supported statements: assignment, `if/then/else/end`, `while/do/end`, and `return`.
Expressions are emitted as Go expressions with `and`/`or` mapped to `&&`/`||`.
This is an educational subset, not full xtUML Action Language conformance. The current subset treats assigned names as local variables; it does not yet resolve model attributes, object references, events, or operation calls.

## Phase 2B — State machine enhancement

The supported subset now includes:

- Transition guards using `guard <expression>` before `->`.
- State entry and exit actions using `entry action Name` and `exit action Name` on a state declaration.
- Resolution of entry/exit action blocks against the owning class. These actions must be defined as zero-argument, void Action Language blocks.
- Invocation of a declared transition action, source-state exit action, and target-state entry action during event handling.
- Class attributes referenced by guards and assigned by actions are emitted as `self.Field` references.

Example:

```text
class Order {\n    +Price: Integer\n}\naction MarkPaid for Order {\n    Price = 0\n}\nstate_machine OrderLifecycle for Order {\n    initial Pending\n    state Pending exit action MarkPaid\n    state Paid entry action MarkPaid\n    transition Pending on Pay guard Price > 0 -> Paid action MarkPaid\n}
```

An unresolved transition action is retained as a TODO with a compiler warning for backward compatibility. An unresolved entry/exit action is an error. This remains a documented subset, not full xtUML Action Language conformance.


## Diagram visualization (Phase 3B)

The diagram preview is generated from the parsed model (IR), not from generated Go text.

- **Class Diagram** renders every class, its attributes and operations, generalization, associations, and multiplicity labels.
- **Behavioral Diagram** combines every state machine and every Action Language block in one shared canvas. State machines are shown on the left and action control-flow graphs on the right.
- Transition actions and state entry/exit actions are connected to their corresponding Action Flow start nodes with labeled orange dashed connectors.
- The action-flow visual subset displays start/end, assignment, decision, else/merge, loop, and return nodes. Nested statements are included in the scene.
- **Hybrid layout** starts with automatic positions and permits manual drag-and-drop. The current node positions can be saved to and loaded from JSON. Auto Layout resets the active diagram to generated positions.
- **Export Active** exports the selected diagram to PNG or SVG. **Export All** exports all three diagram types in both formats to a selected folder.
- PNG export uses Pillow. Install it with `python -m pip install Pillow`. SVG export uses the Python standard library.

The visualizer is an editable diagram preview, not a full UML authoring environment. The Behavioral Diagram integrates the state and action views and links declared transition/entry/exit actions to their action-flow nodes. Connectors use simplified routing; advanced orthogonal routing, full xtUML Action Language semantics, and graphical editing of model source are not implemented. Position layouts are stored separately from source models.

## Phase 3B verification

Run the test suite from the project root:

```bash
python -m unittest discover -s tests -v
```

The Phase 3B test suite covers multi-state-machine rendering, multi-action rendering, manual-position restoration, and PNG/SVG export.


## Phase 3C — Visualization Refinement

Phase 3C refines only `xtuml_go/visualizer.py` and visualization tests/documentation.
The parser, semantic validator, compiler orchestration, and Go code generator are not
changed in this phase.

### Visualization improvements
- Class self-associations are drawn as distinct self-loop connectors with role and multiplicity labels.
- State transitions use clipped edge endpoints and visible arrowheads; transition labels are placed above state boxes.
- Action diagrams are rendered as control-flow graphs:
  - IF has explicit TRUE/FALSE paths and a MERGE node.
  - WHILE has a TRUE path into the body, a BACK edge to the condition, and a FALSE path to LOOP EXIT.
  - Sequential statements continue after MERGE/LOOP EXIT.
- PNG and SVG export use the same scene geometry and include arrowheads, self-loops, and class headers.
- Existing manual node positions remain keyed by stable node IDs where possible.

### Phase 3C tests
Run:

```powershell
python -m unittest discover -s tests -v
python run_acceptance_tests.py
```

The Phase 3C suite adds assertions for self-association loops, IF/ELSE branches,
WHILE back-edges, and state transition source/target direction.
