import json
import subprocess
import sys
import unittest
from pathlib import Path

from checker import check_answer, split_claims
from cli import load_example

ROOT = Path(__file__).resolve().parents[1]


class CheckerTests(unittest.TestCase):
    def verdict(self, reference, answer):
        result, = check_answer(reference, answer)
        self.assertTrue(result["reason"])
        return result["verdict"]

    def test_example_files_and_cli(self):
        expected = {
            "supported": ["SUPPORTED", "SUPPORTED"],
            "unsupported": ["UNSUPPORTED", "UNSUPPORTED"],
            "mixed": ["SUPPORTED", "UNSUPPORTED", "CONTRADICTED", "OFF_TOPIC"],
        }
        for name, labels in expected.items():
            with self.subTest(name=name):
                results = check_answer(**load_example(name))
                self.assertEqual([r["verdict"] for r in results], labels)
                output = subprocess.check_output(
                    [sys.executable, "-B", str(ROOT / "cli.py"), "--example", name]
                )
                self.assertEqual(json.loads(output), results)

    def test_changed_duration_selects_correct_evidence(self):
        reference = "Shipping takes 9 business days. Refunds take 5 business days."
        result, = check_answer(reference, "Refunds take 9 business days.")
        self.assertEqual(result["verdict"], "CONTRADICTED")
        self.assertEqual(result["evidence"], "Refunds take 5 business days")
        self.assertIn("5 business days", result["reason"])

    def test_negation_in_both_directions(self):
        yes, no = "Exchanges are allowed", "Exchanges aren't allowed"
        self.assertEqual(self.verdict(yes, no), "CONTRADICTED")
        self.assertEqual(self.verdict(no, yes), "CONTRADICTED")
        self.assertEqual(self.verdict(no, "Exchanges are not allowed"), "SUPPORTED")
        self.assertEqual(self.verdict("Refunds are processed in 5 days.",
                                     "Refunds aren't processed in 5 days."), "CONTRADICTED")

    def test_question_is_not_policy_evidence(self):
        policy = "Shipping is free? Pickup is free."
        self.assertEqual(self.verdict(policy, "Shipping is free."), "UNSUPPORTED")
        self.assertEqual(self.verdict(policy, "Pickup is free."), "SUPPORTED")

    def test_deterministic_results(self):
        inputs = load_example("mixed")
        self.assertEqual(check_answer(**inputs), check_answer(**inputs))

    def test_conflicting_policy_in_either_order(self):
        a, b = "Refunds take 3 days", "Refunds take 5 days"
        for policy in (a + ". " + b, b + ". " + a):
            result, = check_answer(policy, a)
            self.assertEqual(result["verdict"], "UNSUPPORTED")
            self.assertIn(a, result["evidence"])
            self.assertIn(b, result["evidence"])

    def test_conditions(self):
        policy = "Exchanges are allowed if the seal is intact."
        self.assertEqual(self.verdict(policy, "Exchanges are allowed."), "UNSUPPORTED")
        self.assertEqual(self.verdict(policy, policy.replace("intact", "broken")), "UNSUPPORTED")
        self.assertEqual(self.verdict(policy, policy), "SUPPORTED")

    def test_preserve_scope(self):
        self.assertEqual(len(split_claims("Gold and Silver members can borrow tents.")), 1)
        policy = "If the box is sealed, returns are free and shipping is included."
        self.assertEqual(len(split_claims(policy)), 1)
        self.assertEqual(self.verdict(policy, "Shipping is included."), "UNSUPPORTED")

    def test_entity_and_argument_order(self):
        policy = "Silver members can invite Gold members."
        self.assertEqual(self.verdict(policy, "Gold members can invite Silver members."), "UNSUPPORTED")
        self.assertEqual(self.verdict(policy, "Silver members can invite guests."), "UNSUPPORTED")

    def test_uncertain_quantities(self):
        for claim in ("Refunds take 5 hours", "Refunds take 5 calendar days",
                      "Refunds take 5 days", "Refunds take up to 5 business days"):
            with self.subTest(claim=claim):
                self.assertEqual(self.verdict("Refunds take 5 business days", claim), "UNSUPPORTED")
        self.assertEqual(self.verdict("Refunds take up to 5 days", "Refunds take up to 3 days"), "UNSUPPORTED")

    def test_decimal_price_and_boundaries(self):
        self.assertEqual(split_claims("A costs $2.50; B is free.\nC is new!"),
                         ["A costs $2.50", "B is free", "C is new"])
        self.assertEqual(self.verdict("Shipping costs $2.50", "Shipping costs $2.75"), "CONTRADICTED")

    def test_unrelated_and_unmentioned(self):
        self.assertEqual(self.verdict("Refunds take 3 days", "Mars has two moons"), "OFF_TOPIC")
        self.assertEqual(self.verdict("Refunds take 3 days", "Shipping is free"), "UNSUPPORTED")

    def test_empty(self):
        self.assertEqual(check_answer("Returns are free", " \n "), [])
        self.assertEqual(self.verdict("", "Returns are free"), "UNSUPPORTED")

    def test_negated_frequency(self):
        self.assertEqual(self.verdict("Returns are always free", "Returns are not always free"), "CONTRADICTED")
        self.assertEqual(self.verdict("Shipping is free", "Shipping is not always free"), "UNSUPPORTED")

    def test_ambiguous_durations(self):
        self.assertEqual(self.verdict("Refunds do not take 5 days",
                                     "Refunds do not take 3 days"), "UNSUPPORTED")
        self.assertEqual(self.verdict("Refunds do not take 5 days",
                                     "Refunds take 5 days"), "CONTRADICTED")
        self.assertEqual(self.verdict("Trips last 3 days in May", "Trips last 4 days in May"), "UNSUPPORTED")
        self.assertEqual(self.verdict("Passes are available for 3 days",
                                     "Passes are available for 4 days"), "UNSUPPORTED")
