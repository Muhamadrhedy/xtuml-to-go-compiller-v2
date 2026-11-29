import unittest
from xtuml_go.compiler import compile_source, CompileError

SAMPLE = """@startuml
class Student {
  +name: String
  -age: Integer
  +IsAdult(): Boolean
}
@enduml
"""

STATE_SAMPLE = """class Order {
  +id: String
}
state_machine OrderLifecycle for Order {
  initial Pending
  state Pending
  state Paid
  transition Pending on Pay -> Paid action MarkPaid
}
"""

class CompilerTests(unittest.TestCase):
    def test_class_generates_struct_and_constructor(self):
        result = compile_source(SAMPLE)
        self.assertIn("type Student struct", result.output)
        self.assertIn("func NewStudent", result.output)
        self.assertIn("Name string", result.output)
        self.assertIn("age int", result.output)

    def test_method_stub(self):
        result = compile_source(SAMPLE)
        self.assertIn("func (self *Student) IsAdult() bool", result.output)

    def test_state_machine_generates_handler(self):
        result = compile_source(STATE_SAMPLE)
        self.assertIn("HandleOrderLifecycleEvent", result.output)
        self.assertIn('"Pay"', result.output)

    def test_association_generates_collection_field(self):
        result = compile_source("""class Student {\n +name: String\n}\nclass Course {\n +title: String\n}\nassociation Student courses Course many\n""")
        self.assertIn("Courses []Course", result.output)
        self.assertIn("Courses: make([]Course, 0)", result.output)

    def test_state_machine_initial_state_is_initialized(self):
        result = compile_source(STATE_SAMPLE)
        self.assertIn("orderLifecycleState: OrderLifecyclePending", result.output)
        self.assertIn("self.orderLifecycleState = OrderLifecyclePaid", result.output)

    def test_unknown_parent_fails(self):
        with self.assertRaises(CompileError):
            compile_source("class Child extends Missing {\\n +name: String\\n}")

    def test_invalid_package_fails(self):
        with self.assertRaises(CompileError):
            compile_source(SAMPLE, "Main")

    def test_cardinality_range_generates_slice(self):
        result = compile_source("""class Team {\n +name: String\n}\nclass Member {\n +name: String\n}\nassociation Team members Member 1..*\n""")
        self.assertIn("Members []Member", result.output)

    def test_optional_cardinality_generates_pointer(self):
        result = compile_source("""class Person {\n +name: String\n}\nclass Passport {\n +number: String\n}\nassociation Person passport Passport 0..1\n""")
        self.assertIn("Passport *Passport", result.output)

    def test_self_association_is_supported(self):
        result = compile_source("""class Employee {\n +name: String\n}\nassociation Employee manager Employee 0..1\nassociation Employee subordinates Employee 0..*\n""")
        self.assertIn("Manager *Employee", result.output)
        self.assertIn("Subordinates []Employee", result.output)


    def test_concrete_generalization_uses_struct_embedding(self):
        result = compile_source("""class Person {
 +name: String
}
class Student extends Person {
 +studentId: String
}
""")
        self.assertIn("type Student struct {\n\tPerson", result.output)

    def test_abstract_generalization_generates_interface(self):
        result = compile_source("""abstract class Payment {
 +Pay(amount: Integer): Boolean
}
class CashPayment extends Payment {
 +Pay(amount: Integer): Boolean
}
""")
        self.assertIn("type Payment interface", result.output)
        self.assertIn("Pay(amount int) bool", result.output)
        self.assertIn("func (self *CashPayment) Pay(amount int) bool", result.output)

    def test_abstract_specialization_must_implement_operations(self):
        with self.assertRaises(CompileError):
            compile_source("""abstract class Payment {
 +Pay(amount: Integer): Boolean
}
class CashPayment extends Payment {
 +Cashier: String
}
""")

    def test_inheritance_cycle_is_rejected(self):
        with self.assertRaises(CompileError):
            compile_source("""class A extends B {
 +a: String
}
class B extends A {
 +b: String
}
""")

    def test_abstract_class_cannot_have_attributes_in_subset(self):
        with self.assertRaises(CompileError):
            compile_source("""abstract class Entity {
 +id: String
 +Save()
}
""")

    def test_invalid_cardinality_fails(self):
        with self.assertRaises(CompileError):
            compile_source("""class A {\n +name: String\n}\nclass B {\n +name: String\n}\nassociation A bs B 3..1\n""")

if __name__ == "__main__":
    unittest.main()


class ActionLanguageTests(unittest.TestCase):
    def test_action_assignment_and_return_translation(self):
        source = """class Order {
    Price: Integer
}
action Calculate for Order returns Integer {
    total = 10 * 2
    return total
}
"""
        result = compile_source(source)
        self.assertIn("func (self *Order) Calculate() int", result.output)
        self.assertIn("total = 10 * 2", result.output)
        self.assertIn("return total", result.output)

    def test_action_if_else_translation(self):
        source = """class Order {}
action Decide for Order returns Integer {
    amount = 120
    if amount > 100 then
        result = 1
    else
        result = 0
    end
    return result
}
"""
        result = compile_source(source)
        self.assertIn("if amount > 100 {", result.output)
        self.assertIn("} else {", result.output)

    def test_action_while_translation(self):
        source = """class Counter {}
action Count for Counter returns Integer {
    i = 0
    while i < 3 do
        i = i + 1
    end
    return i
}
"""
        result = compile_source(source)
        self.assertIn("for i < 3 {", result.output)

    def test_unknown_action_statement_rejected(self):
        source = """class Order {}
action Broken for Order {
    nonsense
}
"""
        with self.assertRaises(Exception):
            compile_source(source)

class StateMachineEnhancementTests(unittest.TestCase):
    def test_transition_guard_and_action_integration(self):
        source = """class Order {\n Price: Integer\n}\naction MarkPaid for Order {\n Price = 0\n}\nstate_machine Lifecycle for Order {\n initial Pending\n state Pending exit action MarkPaid\n state Paid entry action MarkPaid\n transition Pending on Pay guard Price > 0 -> Paid action MarkPaid\n}\n"""
        result = compile_source(source)
        self.assertIn("if !(self.Price > 0) { return false }", result.output)
        self.assertIn("self.MarkPaid()", result.output)
        self.assertIn("exitLifecyclePending", result.output)
        self.assertIn("enterLifecyclePaid", result.output)

    def test_unresolved_entry_action_is_rejected(self):
        source = """class Order {}\nstate_machine Lifecycle for Order {\n initial Pending\n state Pending entry action Missing\n}\n"""
        with self.assertRaises(CompileError):
            compile_source(source)

    def test_unresolved_transition_action_is_warning_and_safe_todo(self):
        result = compile_source(STATE_SAMPLE)
        self.assertTrue(any("MarkPaid" in warning for warning in result.warnings))
        self.assertIn("TODO: define Action Language block MarkPaid", result.output)
