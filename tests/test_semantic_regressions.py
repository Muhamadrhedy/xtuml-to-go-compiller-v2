import unittest

from xtuml_go.parser import parse
from xtuml_go.semantic import SemanticError, validate


class SemanticRegressionTests(unittest.TestCase):
    def assert_semantic_error(self, source, fragment=None):
        with self.assertRaises(SemanticError) as caught:
            validate(parse(source))
        if fragment:
            self.assertIn(fragment, str(caught.exception))

    def test_unknown_parameter_type_warns(self):
        warnings = validate(parse("class Product { update(value: UnknownType): Boolean }"))
        self.assertTrue(any("UnknownType" in warning and "parameter" in warning for warning in warnings))

    def test_declared_custom_parameter_type_has_no_warning(self):
        source = "class Category {}\nclass Product { setCategory(value: Category): Boolean }"
        warnings = validate(parse(source))
        self.assertFalse(any("Category" in warning for warning in warnings))

    def test_void_parameter_is_rejected(self):
        self.assert_semantic_error("class Product { update(value: Void): Boolean }", "Void")

    def test_unknown_nested_generic_parameter_warns(self):
        warnings = validate(parse("class Product { update(items: List<UnknownType>): Boolean }"))
        self.assertTrue(any("UnknownType" in warning for warning in warnings))

    def test_unknown_action_return_type_warns(self):
        source = "class Order {}\naction Calculate for Order returns UnknownType { return 1 }"
        warnings = validate(parse(source))
        self.assertTrue(any("UnknownType" in warning and "return action" in warning for warning in warnings))

    def test_go_keyword_operation_name_rejected(self):
        self.assert_semantic_error("class Product { func(): Integer }", "Nama operasi 'func'")

    def test_go_keyword_parameter_name_rejected(self):
        self.assert_semantic_error("class Product { calculate(type: String): Integer }", "Nama parameter 'type'")

    def test_override_with_same_signature_is_accepted_with_warning(self):
        source = "class Animal { makeSound(volume: Integer): String }\nclass Dog extends Animal { makeSound(level: Integer): String }"
        warnings = validate(parse(source))
        self.assertTrue(any("override kompatibel" in warning for warning in warnings))

    def test_override_parameter_type_mismatch_is_rejected(self):
        source = "class Animal { makeSound(volume: Integer): String }\nclass Dog extends Animal { makeSound(volume: String): String }"
        self.assert_semantic_error(source, "tidak kompatibel")

    def test_override_parameter_count_mismatch_is_rejected(self):
        source = "class Animal { makeSound(volume: Integer): String }\nclass Dog extends Animal { makeSound(volume: Integer, speed: Float): String }"
        self.assert_semantic_error(source, "tidak kompatibel")

    def test_override_return_type_mismatch_is_rejected(self):
        source = "class Animal { makeSound(volume: Integer): String }\nclass Dog extends Animal { makeSound(volume: Integer): Boolean }"
        self.assert_semantic_error(source, "tidak kompatibel")

    def test_abstract_implementation_ignores_parameter_names(self):
        source = "abstract class Animal { makeSound(volume: Integer): String }\nclass Dog extends Animal { makeSound(level: Integer): String }"
        validate(parse(source))

    def test_inheritance_cycle_does_not_emit_redundant_member_errors(self):
        source = "class A extends B { value: String }\nclass B extends A { value: String }"
        with self.assertRaises(SemanticError) as caught:
            validate(parse(source))
        message = str(caught.exception)
        self.assertIn("Siklus inheritance terdeteksi", message)
        self.assertNotIn("menduplikasi atribut parent", message)

    def test_existing_transition_action_warning_is_preserved(self):
        source = "class Order {}\nstate_machine Flow for Order { initial Pending\n state Pending\n state Paid\n transition Pending on Pay -> Paid action Missing }"
        warnings = validate(parse(source))
        self.assertTrue(any("akan tetap menjadi TODO" in warning for warning in warnings))


if __name__ == "__main__":
    unittest.main()
