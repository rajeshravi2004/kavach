"""Offline tests for the input template and output contract.

Run: python -m unittest discover tests
"""
import unittest

from kavach.dataset import load_examples
from kavach.schema import (
    PROMPT_HEADER, Prediction, build_prompt, contract_problems, extract_message, parse_prediction,
)

VALID = '{"verdict":"scam","scam_type":"otp_fraud","red_flags":["asks to share otp"],"advice":"Do not share."}'


class PromptTemplate(unittest.TestCase):
    def test_round_trip(self):
        prompt = build_prompt("  Pay now  ", channel="WhatsApp", sender="+91 9000000000")
        self.assertTrue(prompt.startswith(PROMPT_HEADER))
        self.assertIn("Channel: WhatsApp", prompt)
        self.assertEqual(extract_message(prompt), "Pay now")


class ParsePrediction(unittest.TestCase):
    def test_plain_json(self):
        pred = parse_prediction(VALID)
        self.assertEqual(pred.verdict, "scam")
        self.assertTrue(pred.flagged)

    def test_json_inside_code_fence_and_chatter(self):
        self.assertIsNotNone(parse_prediction(f"Sure! Here it is:\n```json\n{VALID}\n```"))

    def test_rejects_broken_output(self):
        self.assertIsNone(parse_prediction("I think this is a scam."))
        self.assertIsNone(parse_prediction('{"verdict": "maybe"}'))
        self.assertIsNone(parse_prediction('{"verdict": "scam",'))

    def test_repair_adds_only_a_missing_final_brace(self):
        cut = VALID.rstrip()[:-1] + "\n"
        self.assertIsNone(parse_prediction(cut))
        self.assertEqual(parse_prediction(cut, repair=True), parse_prediction(VALID))
        self.assertIsNone(parse_prediction('{"verdict":"scam","red_flags":["a",', repair=True))

    def test_non_list_red_flags_become_empty(self):
        pred = parse_prediction('{"verdict":"safe","scam_type":"none","red_flags":"none","advice":"ok"}')
        self.assertEqual(pred.red_flags, [])


class ContractRules(unittest.TestCase):
    def test_clean_label(self):
        self.assertEqual(contract_problems(parse_prediction(VALID)), [])

    def test_safe_with_flags_is_a_problem(self):
        pred = Prediction("safe", "otp_fraud", ["x"], "ok")
        self.assertIn("safe message with scam_type or red_flags", contract_problems(pred))

    def test_spam_is_not_flagged_and_needs_no_type(self):
        pred = Prediction("spam", "none", [], "It is a promotion.")
        self.assertFalse(pred.flagged)
        self.assertEqual(contract_problems(pred), [])
        self.assertTrue(contract_problems(Prediction("spam", "lottery_prize", [], "x")))

    def test_verdict_only_gold_label_parses(self):
        pred = parse_prediction(Prediction("scam").to_json())
        self.assertEqual((pred.verdict, pred.scam_type), ("scam", ""))

    def test_unknown_type_is_a_problem(self):
        pred = Prediction("scam", "alien_invasion", [], "ok")
        self.assertTrue(any("unknown scam_type" in p for p in contract_problems(pred)))


class SampleData(unittest.TestCase):
    def test_every_sample_row_meets_the_contract(self):
        for ex in load_examples("sample"):
            pred = parse_prediction(ex.completion)
            self.assertIsNotNone(pred, ex.completion)
            self.assertEqual(contract_problems(pred), [], ex.completion)


if __name__ == "__main__":
    unittest.main()
