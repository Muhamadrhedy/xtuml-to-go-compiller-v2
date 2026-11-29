"""Recursive-descent parser for a documented, intentionally limited UML/xtUML syntax."""
from .lexer import tokenize, Token
from .model import Model, UMLClass, Attribute, Operation, Parameter, StateMachine, State, Transition, Association, ActionBlock, ActionStatement

class ParseError(Exception):
    pass

class Parser:
    def __init__(self, source: str):
        self.tokens = tokenize(source)
        self.i = 0
        self.model = Model()

    @property
    def current(self) -> Token:
        return self.tokens[self.i]

    def advance(self) -> Token:
        t = self.current
        if t.kind != "EOF": self.i += 1
        return t

    def accept(self, kind: str):
        if self.current.kind == kind:
            return self.advance()
        return None

    def expect(self, kind: str, message: str = "") -> Token:
        token = self.accept(kind)
        if token is None:
            t = self.current
            raise ParseError(f"Baris {t.line}, kolom {t.column}: {message or ('diharapkan ' + kind + ', ditemukan ' + repr(t.value))}")
        return token

    def skip_newlines(self):
        while self.accept("NEWLINE"): pass

    def read_name(self) -> str:
        return self.expect("IDENT", "diharapkan nama identifier").value

    def read_type(self) -> str:
        name = self.read_name()
        if self.accept("["):
            self.expect("]", "diharapkan ']' setelah '['")
            name += "[]"
        elif name in ("List", "Optional") and self.accept("<"):
            inner = self.read_type()
            self.expect(">", "diharapkan '>' pada tipe generik")
            name += f"<{inner}>"
        return name

    def parse(self) -> Model:
        self.skip_newlines()
        while self.current.kind != "EOF":
            if self.current.kind == "DIRECTIVE":
                self.advance(); self.skip_newlines(); continue
            if self.current.kind in ("PACKAGE", "TITLE"):
                self.advance()
                if self.current.kind not in ("NEWLINE", "EOF"): self.advance()
                self.skip_newlines(); continue
            if self.current.kind == "ABSTRACT":
                self.advance()
                self.expect("CLASS", "abstract harus diikuti class")
                self.parse_class(is_abstract=True)
            elif self.current.kind == "CLASS":
                self.advance(); self.parse_class()
            elif self.current.kind == "STATE_MACHINE":
                self.advance(); self.parse_state_machine()
            elif self.current.kind == "ASSOCIATION":
                self.advance(); self.parse_association()
            elif self.current.kind == "ACTION":
                self.advance(); self.parse_action_block()
            elif self.current.kind == "NEWLINE":
                self.skip_newlines()
            else:
                t = self.current
                # Relationship lines are retained as warnings, not silently treated as compiled behavior.
                if t.kind == "IDENT" and t.value in ("association", "relationship"):
                    while self.current.kind not in ("NEWLINE", "EOF"): self.advance()
                    self.model.warnings.append(f"Baris {t.line}: deklarasi relasi eksplisit diabaikan pada versi ini.")
                    self.skip_newlines()
                else:
                    raise ParseError(f"Baris {t.line}, kolom {t.column}: deklarasi tidak dikenal {t.value!r}.")
        if not self.model.classes:
            raise ParseError("Model tidak berisi class. Tambahkan minimal 'class Nama { ... }'.")
        return self.model

    def parse_class(self, is_abstract: bool = False):
        name = self.read_name()
        parent = None
        if self.accept("EXTENDS"):
            parent = self.read_name()
        self.expect("{", "diharapkan '{' setelah deklarasi class")
        cls = UMLClass(name=name, parent=parent, is_abstract=is_abstract)
        self.model.classes.append(cls)
        self.skip_newlines()
        while self.current.kind not in ("}", "EOF"):
            visibility = "+"
            if self.current.kind in ("+", "-", "#", "~"):
                visibility = self.advance().value
            member_name = self.read_name()
            if self.accept(":"):
                type_name = self.read_type()
                default = None
                if self.accept("="):
                    pieces = []
                    while self.current.kind not in ("NEWLINE", "}", "EOF"):
                        pieces.append(self.advance().value)
                    default = "".join(pieces).strip()
                cls.attributes.append(Attribute(member_name, type_name, visibility, default))
            elif self.accept("("):
                params = []
                if self.current.kind != ")":
                    while True:
                        pname = self.read_name()
                        self.expect(":", "parameter harus memakai format nama: Tipe")
                        ptype = self.read_type()
                        params.append(Parameter(pname, ptype))
                        if not self.accept(","): break
                self.expect(")", "diharapkan ')' setelah parameter")
                return_type = None
                if self.accept(":"): return_type = self.read_type()
                cls.operations.append(Operation(member_name, params, return_type, visibility))
            else:
                t = self.current
                raise ParseError(f"Baris {t.line}, kolom {t.column}: member '{member_name}' harus berupa atribut ': Tipe' atau operasi '(...)'.")
            if self.current.kind not in ("NEWLINE", "}", "EOF"):
                t = self.current
                raise ParseError(f"Baris {t.line}, kolom {t.column}: token tambahan {t.value!r} pada member.")
            self.skip_newlines()
        self.expect("}", "class belum ditutup dengan '}'")
        self.skip_newlines()

    def parse_association(self):
        # DSL: association Student courses Course 1..*
        # Backward-compatible aliases: one | optional | many.
        line_token = self.tokens[self.i - 1]
        source = self.read_name()
        field_name = self.read_name()
        target = self.read_name()
        token = self.current
        first = self.advance().value
        aliases = {"one": ("1", 1, 1), "optional": ("0..1", 0, 1), "many": ("0..*", 0, None)}
        if first in aliases:
            multiplicity, minimum, maximum = aliases[first]
        elif first == "*":
            multiplicity, minimum, maximum = "0..*", 0, None
        elif token.kind == "NUMBER":
            minimum = int(first)
            if self.accept("REL"):
                upper = self.advance().value if self.current.kind in ("NUMBER", "*") else None
                if upper is None:
                    raise ParseError(f"Baris {token.line}: batas maksimum multiplicity tidak ditemukan.")
                if upper == "*":
                    maximum = None
                    multiplicity = f"{minimum}..*"
                elif upper.isdigit():
                    maximum = int(upper)
                    multiplicity = f"{minimum}..{maximum}"
                else:
                    raise ParseError(f"Baris {token.line}: batas maksimum multiplicity tidak valid: {upper!r}.")
            else:
                maximum = minimum
                multiplicity = str(minimum)
        else:
            raise ParseError(f"Baris {token.line}: multiplicity harus one, optional, many, *, atau rentang seperti 0..1 / 1..*.")
        if maximum is not None and maximum < minimum:
            raise ParseError(f"Baris {token.line}: batas maksimum multiplicity tidak boleh lebih kecil dari minimum.")
        self.model.associations.append(Association(source, field_name, target, multiplicity, minimum, maximum))
        if self.current.kind not in ("NEWLINE", "EOF"):
            t = self.current
            raise ParseError(f"Baris {t.line}, kolom {t.column}: token tambahan {t.value!r} pada association.")
        self.skip_newlines()

    def parse_state_machine(self):
        # DSL:
        # state_machine OrderLifecycle for Order {
        #   initial Pending
        #   state Pending
        #   transition Pending on Pay -> Paid action MarkPaid
        # }
        name = self.read_name()
        owner = None
        if self.current.kind in ("IDENT", "FOR") and self.current.value.lower() == "for":
            self.advance(); owner = self.read_name()
        self.expect("{", "diharapkan '{' setelah state_machine")
        self.skip_newlines()
        initial = None
        states, transitions = [], []
        while self.current.kind not in ("}", "EOF"):
            if self.accept("INITIAL"):
                initial = self.read_name()
            elif self.accept("STATE"):
                state_name = self.read_name()
                entry_action = exit_action = None
                while self.current.kind in ("ENTRY", "EXIT"):
                    clause = self.advance().kind
                    self.expect("ACTION", "entry/exit harus diikuti kata 'action'")
                    action_name = self.read_name()
                    if clause == "ENTRY": entry_action = action_name
                    else: exit_action = action_name
                states.append(State(state_name, entry_action, exit_action))
            elif self.accept("TRANSITION"):
                source = self.read_name()
                on_token = self.advance()
                if on_token.kind != "IDENT" or on_token.value.lower() != "on":
                    raise ParseError(f"Baris {on_token.line}, kolom {on_token.column}: diharapkan kata 'on' setelah state asal.")
                event = self.read_name()
                guard = None
                if self.accept("GUARD"):
                    guard = self.collect_expression(("REL", "NEWLINE", "EOF"))
                self.expect("REL", "diharapkan '->' pada transition")
                target = self.read_name()
                action = None
                if self.accept("ACTION"): action = self.read_name()
                transitions.append(Transition(source, event, target, action, guard))
            else:
                t = self.current
                raise ParseError(f"Baris {t.line}, kolom {t.column}: isi state machine tidak dikenal {t.value!r}.")
            if self.current.kind not in ("NEWLINE", "}", "EOF"):
                t = self.current
                raise ParseError(f"Baris {t.line}, kolom {t.column}: token tambahan {t.value!r} pada state machine.")
            self.skip_newlines()
        self.expect("}", "state machine belum ditutup")
        self.skip_newlines()
        if not owner:
            raise ParseError(f"State machine '{name}' harus menyebut pemilik: state_machine {name} for NamaClass {{")
        cls = next((c for c in self.model.classes if c.name == owner), None)
        if cls is None:
            raise ParseError(f"State machine '{name}' merujuk class '{owner}' yang belum dideklarasikan. Deklarasikan class lebih dulu.")
        if cls.state_machine:
            raise ParseError(f"Class '{owner}' sudah memiliki state machine.")
        cls.state_machine = StateMachine(name, initial or "", states, transitions)

    def collect_expression(self, stop_kinds=("NEWLINE", "EOF", "}")) -> str:
        parts = []
        while self.current.kind not in stop_kinds:
            parts.append(self.advance().value)
        if not parts:
            t = self.current
            raise ParseError(f"Baris {t.line}, kolom {t.column}: ekspresi tidak boleh kosong.")
        return " ".join(parts)

    def parse_action_block(self):
        # Supported subset:
        # action CalculateTotal for Order returns Integer { ... }
        name = self.read_name()
        self.expect("FOR", "action harus menyebut pemilik dengan 'for NamaClass'")
        owner = self.read_name()
        return_type = None
        if self.accept("RETURNS"):
            return_type = self.read_type()
        self.expect("{", "diharapkan '{' setelah deklarasi action")
        self.skip_newlines()
        statements = self.parse_action_statements({"}"})
        self.expect("}", "action belum ditutup dengan '}'")
        self.skip_newlines()
        if not any(c.name == owner for c in self.model.classes):
            raise ParseError(f"Action '{name}' merujuk class '{owner}' yang belum dideklarasikan.")
        self.model.actions.append(ActionBlock(name, owner, return_type, statements))

    def parse_action_statements(self, stop_kinds):
        statements = []
        while self.current.kind not in stop_kinds and self.current.kind != "EOF":
            if self.current.kind == "NEWLINE":
                self.skip_newlines(); continue
            if self.accept("IF"):
                condition = self.collect_expression(("THEN", "NEWLINE", "EOF"))
                self.expect("THEN", "kondisi if harus diakhiri 'then'")
                self.skip_newlines()
                body = self.parse_action_statements({"ELSE", "END"})
                else_body = []
                if self.accept("ELSE"):
                    self.skip_newlines()
                    else_body = self.parse_action_statements({"END"})
                self.expect("END", "blok if harus diakhiri 'end'")
                statements.append(ActionStatement("if", expression=condition, body=body, else_body=else_body))
                self.skip_newlines(); continue
            if self.accept("WHILE"):
                condition = self.collect_expression(("DO", "NEWLINE", "EOF"))
                self.expect("DO", "kondisi while harus diakhiri 'do'")
                self.skip_newlines()
                body = self.parse_action_statements({"END"})
                self.expect("END", "blok while harus diakhiri 'end'")
                statements.append(ActionStatement("while", expression=condition, body=body))
                self.skip_newlines(); continue
            if self.accept("RETURN"):
                expr = self.collect_expression()
                statements.append(ActionStatement("return", expression=expr))
                self.skip_newlines(); continue
            # Assignment: identifier = expression
            if self.current.kind == "IDENT" and self.tokens[self.i + 1].kind == "=":
                target = self.advance().value
                self.advance()
                expr = self.collect_expression()
                statements.append(ActionStatement("assign", target=target, expression=expr))
                self.skip_newlines(); continue
            t = self.current
            raise ParseError(f"Baris {t.line}, kolom {t.column}: statement Action Language tidak dikenal {t.value!r}.")
        return statements

def parse(source: str) -> Model:
    return Parser(source).parse()
