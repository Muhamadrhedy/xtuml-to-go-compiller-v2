"""Semantic validation and type normalization."""
import re
from .model import Model

TYPE_MAP = {
    "String": "string", "string": "string",
    "Integer": "int", "Int": "int", "int": "int",
    "Boolean": "bool", "bool": "bool",
    "Float": "float64", "Double": "float64", "float64": "float64",
    "Float32": "float32", "float32": "float32",
    "Long": "int64", "int64": "int64",
    "ID": "string", "Date": "time.Time", "Time": "time.Time",
    "Void": "", "void": "",
}

GO_RESERVED = {
    "break", "default", "func", "interface", "select", "case", "defer",
    "go", "map", "struct", "chan", "else", "goto", "package", "switch",
    "const", "fallthrough", "if", "range", "type", "continue", "for",
    "import", "return", "var",
}
GO_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
GO_TYPE_RE = re.compile(r"^(?:\[\]|\*)?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
BUILTIN_GO_TYPES = {"string", "int", "int64", "bool", "float64", "float32", "time.Time"}


class SemanticError(Exception):
    pass


def go_type(type_name: str) -> str:
    """Normalize supported xtUML types to Go type syntax."""
    if type_name.endswith("[]"):
        return "[]" + go_type(type_name[:-2])
    if type_name.startswith("List<") and type_name.endswith(">"):
        return "[]" + go_type(type_name[5:-1])
    if type_name.startswith("Optional<") and type_name.endswith(">"):
        return "*" + go_type(type_name[9:-1])
    return TYPE_MAP.get(type_name, type_name)


def exported(name: str) -> str:
    parts = re.split(r"[_\-\s]+", name)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def private(name: str) -> str:
    parts = re.split(r"[_\-\s]+", name)
    if len(parts) <= 1:
        return name[:1].lower() + name[1:]
    return parts[0][:1].lower() + parts[0][1:] + "".join(
        p[:1].upper() + p[1:] for p in parts[1:] if p
    )


def _operation_signature(operation):
    """Go method compatibility ignores parameter names, but not types/count/return."""
    return (
        operation.name,
        tuple(go_type(param.type_name) for param in operation.params),
        go_type(operation.return_type) if operation.return_type else "",
    )


def _validate_type(type_name: str, context: str, known_classes: set[str], errors: list[str], warnings: list[str]):
    """Validate a type recursively; unresolved custom types remain warnings for compatibility."""
    if not type_name:
        errors.append(f"Tipe pada {context} tidak boleh kosong.")
        return

    # Peel supported collection/optional wrappers so their inner type is checked too.
    if type_name.endswith("[]"):
        _validate_type(type_name[:-2], context, known_classes, errors, warnings)
        return
    if type_name.startswith("List<") and type_name.endswith(">"):
        _validate_type(type_name[5:-1], context, known_classes, errors, warnings)
        return
    if type_name.startswith("Optional<") and type_name.endswith(">"):
        _validate_type(type_name[9:-1], context, known_classes, errors, warnings)
        return

    go_name = go_type(type_name)
    if not go_name:
        errors.append(f"Tipe '{type_name}' pada {context} tidak valid; Void hanya boleh digunakan sebagai ketiadaan return type.")
        return
    if not GO_TYPE_RE.match(go_name):
        errors.append(f"Tipe '{type_name}' pada {context} tidak valid untuk Go.")
        return
    if go_name in BUILTIN_GO_TYPES or type_name in known_classes:
        return
    warnings.append(f"Tipe '{type_name}' pada {context} dianggap tipe Go kustom; pastikan tipe itu didefinisikan.")


def _valid_identifier(name: str) -> bool:
    return bool(GO_IDENTIFIER_RE.match(name)) and name not in GO_RESERVED


def validate(model: Model) -> list[str]:
    errors, warnings = [], list(model.warnings)
    names = [c.name for c in model.classes]
    if len(names) != len(set(names)):
        errors.append("Nama class duplikat ditemukan.")
    class_map = {c.name: c for c in model.classes}
    known_classes = set(class_map)

    for cls in model.classes:
        if not _valid_identifier(cls.name):
            errors.append(f"Nama class '{cls.name}' bukan identifier Go yang valid.")
        if cls.parent:
            if cls.parent not in class_map:
                errors.append(f"Class '{cls.name}' mewarisi class yang tidak ada: '{cls.parent}'.")
            if cls.parent == cls.name:
                errors.append(f"Class '{cls.name}' tidak boleh mewarisi dirinya sendiri.")
        if cls.is_abstract and cls.attributes:
            errors.append(f"Abstract class '{cls.name}' pada subset ini hanya boleh mendefinisikan operasi, bukan atribut. Letakkan atribut pada class konkret atau gunakan association.")

        member_names = [a.name for a in cls.attributes]
        if len(member_names) != len(set(member_names)):
            errors.append(f"Class '{cls.name}' memiliki atribut duplikat.")
        op_signatures = [(o.name, tuple((p.name, p.type_name) for p in o.params)) for o in cls.operations]
        if len(op_signatures) != len(set(op_signatures)):
            errors.append(f"Class '{cls.name}' memiliki operasi duplikat dengan signature sama.")

        for attr in cls.attributes:
            if not _valid_identifier(attr.name):
                errors.append(f"Nama atribut '{attr.name}' di class '{cls.name}' tidak valid sebagai identifier Go.")
            _validate_type(attr.type_name, f"atribut {cls.name}.{attr.name}", known_classes, errors, warnings)

        for op in cls.operations:
            if not _valid_identifier(op.name):
                errors.append(f"Nama operasi '{op.name}' pada class '{cls.name}' tidak valid sebagai identifier Go.")
            for param in op.params:
                if not _valid_identifier(param.name):
                    errors.append(f"Nama parameter '{param.name}' pada operasi '{op.name}' tidak valid sebagai identifier Go.")
                _validate_type(param.type_name, f"parameter {param.name} pada operasi {cls.name}.{op.name}", known_classes, errors, warnings)
            if op.return_type:
                _validate_type(op.return_type, f"return operasi {cls.name}.{op.name}", known_classes, errors, warnings)

        sm = cls.state_machine
        if sm:
            state_names = [state.name for state in sm.states]
            if not state_names:
                errors.append(f"State machine '{sm.name}' harus mendeklarasikan minimal satu state.")
            if len(state_names) != len(set(state_names)):
                errors.append(f"State machine '{sm.name}' memiliki state duplikat.")
            if sm.initial not in state_names:
                errors.append(f"Initial state '{sm.initial}' tidak ditemukan pada state machine '{sm.name}'.")
            for transition in sm.transitions:
                if transition.source not in state_names:
                    errors.append(f"State asal '{transition.source}' pada transition '{transition.event}' tidak ditemukan.")
                if transition.target not in state_names:
                    errors.append(f"State tujuan '{transition.target}' pada transition '{transition.event}' tidak ditemukan.")

    action_keys = set()
    for action in model.actions:
        if action.owner not in class_map:
            errors.append(f"Action '{action.name}' merujuk class yang tidak ada: '{action.owner}'.")
        if not _valid_identifier(action.name):
            errors.append(f"Nama action '{action.name}' pada '{action.owner}' tidak valid sebagai identifier Go.")
        key = (action.owner, action.name)
        if key in action_keys:
            errors.append(f"Action '{action.name}' pada '{action.owner}' didefinisikan lebih dari sekali.")
        action_keys.add(key)
        if action.return_type:
            _validate_type(action.return_type, f"return action {action.name}", known_classes, errors, warnings)

        def check_statements(items):
            for statement in items:
                if statement.kind in ("if", "while") and not statement.expression:
                    errors.append(f"Statement {statement.kind} pada action '{action.name}' membutuhkan kondisi.")
                check_statements(statement.body)
                check_statements(statement.else_body)

        check_statements(action.statements)

    # State-machine actions must resolve to zero-argument, void actions on the same owner.
    actions_by_owner_name = {(action.owner, action.name): action for action in model.actions}
    for cls in model.classes:
        sm = cls.state_machine
        if not sm:
            continue
        for state in sm.states:
            for role, action_name in (("entry", state.entry_action), ("exit", state.exit_action)):
                if action_name:
                    action = actions_by_owner_name.get((cls.name, action_name))
                    if action is None:
                        errors.append(f"State {role} action '{action_name}' pada '{cls.name}' tidak ditemukan.")
                    elif action.return_type:
                        errors.append(f"State {role} action '{action_name}' harus tidak memiliki return type.")
        for transition in sm.transitions:
            if transition.action:
                action = actions_by_owner_name.get((cls.name, transition.action))
                if action is None:
                    warnings.append(f"Transition action '{transition.action}' pada '{cls.name}' belum memiliki Action Language block; pemanggilan akan tetap menjadi TODO.")
                elif action.return_type:
                    errors.append(f"Transition action '{transition.action}' harus tidak memiliki return type.")
            if transition.guard and not transition.guard.strip():
                errors.append(f"Guard pada event '{transition.event}' tidak boleh kosong.")

    association_keys = set()
    for assoc in model.associations:
        if assoc.source not in class_map:
            errors.append(f"Association source class '{assoc.source}' tidak ditemukan.")
            continue
        if assoc.target not in class_map:
            errors.append(f"Association target class '{assoc.target}' tidak ditemukan.")
            continue
        if not _valid_identifier(assoc.field_name):
            errors.append(f"Nama field association '{assoc.field_name}' tidak valid sebagai identifier Go.")
        key = (assoc.source, assoc.field_name)
        if key in association_keys:
            errors.append(f"Association field '{assoc.field_name}' pada '{assoc.source}' didefinisikan lebih dari sekali.")
        association_keys.add(key)
        source_cls = class_map[assoc.source]
        if any(attr.name == assoc.field_name for attr in source_cls.attributes):
            errors.append(f"Association field '{assoc.field_name}' bertabrakan dengan atribut class '{assoc.source}'.")
        if assoc.minimum < 0 or (assoc.maximum is not None and assoc.maximum < assoc.minimum):
            errors.append(f"Cardinality '{assoc.multiplicity}' pada association {assoc.source}.{assoc.field_name} tidak valid.")
        if assoc.source == assoc.target:
            warnings.append(f"Association {assoc.source}.{assoc.field_name} adalah self-association; pastikan field merepresentasikan peran relasi dengan jelas.")

    # Detect inheritance cycles and remember every class participating in one.
    visiting, visited, stack, cyclic_nodes = set(), set(), [], set()

    def visit(name):
        if name in visiting:
            cycle_start = stack.index(name)
            cyclic_nodes.update(stack[cycle_start:])
            errors.append("Siklus inheritance terdeteksi: " + " -> ".join(stack[cycle_start:] + [name]))
            return
        if name in visited:
            return
        visiting.add(name)
        stack.append(name)
        parent_name = class_map[name].parent
        if parent_name in class_map:
            visit(parent_name)
        stack.pop()
        visiting.remove(name)
        visited.add(name)

    for class_name in class_map:
        visit(class_name)

    # Mark descendants of cyclic nodes so inheritance-dependent checks are skipped there too.
    unsafe_inheritance = set(cyclic_nodes)
    changed = True
    while changed:
        changed = False
        for class_name, cls in class_map.items():
            if cls.parent in unsafe_inheritance and class_name not in unsafe_inheritance:
                unsafe_inheritance.add(class_name)
                changed = True

    # A concrete specialization of an abstract parent must implement its operations.
    for cls in model.classes:
        parent = class_map.get(cls.parent) if cls.parent else None
        if parent and cls.name not in unsafe_inheritance and parent.name not in unsafe_inheritance and parent.is_abstract and not cls.is_abstract:
            child_signatures = {_operation_signature(operation) for operation in cls.operations}
            for required in parent.operations:
                if _operation_signature(required) not in child_signatures:
                    errors.append(f"Class '{cls.name}' belum mengimplementasikan operasi '{required.name}' dari abstract class '{parent.name}'.")

    # A child cannot redeclare inherited fields. Same-name methods are valid only with compatible signatures.
    for cls in model.classes:
        parent = class_map.get(cls.parent) if cls.parent else None
        if not parent or cls.name in unsafe_inheritance or parent.name in unsafe_inheritance:
            continue
        inherited_fields = {attr.name for attr in parent.attributes}
        inherited_operations = {operation.name: operation for operation in parent.operations}
        for attr in cls.attributes:
            if attr.name in inherited_fields:
                errors.append(f"Atribut '{attr.name}' pada '{cls.name}' menduplikasi atribut parent '{parent.name}'.")
        for operation in cls.operations:
            inherited = inherited_operations.get(operation.name)
            if inherited:
                if _operation_signature(operation) != _operation_signature(inherited):
                    errors.append(f"Signature operasi '{operation.name}' pada '{cls.name}' tidak kompatibel dengan operasi parent '{parent.name}'.")
                else:
                    warnings.append(f"Operasi '{operation.name}' pada '{cls.name}' melakukan override kompatibel dari '{parent.name}'.")

    if errors:
        raise SemanticError("\n".join(dict.fromkeys(errors)))
    return list(dict.fromkeys(warnings))
