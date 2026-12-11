"""Course selection contracts, using plausible learner test names, not answers."""

import unittest

import guide


class LessonSelectionTest(unittest.TestCase):
    def test_earlier_enclosure_completion_with_three_green_tests_is_not_failing(self):
        exercise = next(e for e in guide.load_exercises(guide.ROOT) if e.key == "02.2")
        results = [guide.TestResult(f"test_enclosure_case_{i}", True) for i in range(3)]
        evaluation = guide.evaluate(exercise, results)
        run = guide.Run(False, "", "", evaluation, True)
        key = guide.step_key(exercise, "python")
        progress = guide.Progress(languages=["python"], done={key}, seen_red={key})
        state = guide.panel_state(exercise, "python", progress, [exercise], run, False)
        self.assertTrue(state["step"]["done"])
        self.assertEqual("needs-tests", state["step"]["check_status"])
        self.assertEqual(3, state["results"]["passing"])
        self.assertFalse(state["results"]["failing"])
        self.assertIn("earlier completion is kept", state["results"]["notice"])
        self.assertNotIn("aren't passing", state["results"]["notice"])
        self.assertIn(key, progress.done)

    def test_revisited_reading_step_with_green_tests_reports_passing(self):
        exercise = guide.load_exercises(guide.ROOT)[0]
        evaluation = guide.evaluate(exercise, [guide.TestResult("example", True)])
        run = guide.Run(False, "", "", evaluation, False)
        self.assertEqual("passing", guide.check_status(exercise, run))

    def test_empty_learner_group_requests_tests_without_recording_red(self):
        exercise = next(e for e in guide.load_exercises(guide.ROOT) if e.key == "03.5")
        evaluation = guide.evaluate(exercise, [])
        run = guide.Run(False, "", "", evaluation, False)
        self.assertEqual("needs-tests", guide.check_status(exercise, run))
        self.assertFalse(guide.counts_as_red(evaluation))
        self.assertFalse(guide.is_complete(exercise, evaluation, False))

    def test_boundary_verdict_names_do_not_disappear_or_leak_into_range_checks(self):
        exercises = guide.load_exercises(guide.ROOT)
        ranges, enclosure, verdict = [e for e in exercises if e.lesson == "04-material"][1:4]
        results = [
            guide.TestResult("test_pla_in_the_middle_of_its_range_is_ok", True),
            guide.TestResult("test_pla_nozzle_range_minimum_verdict_is_ok", True),
            guide.TestResult("test_pla_nozzle_range_below_minimum_verdict_is_too_cold", False),
            guide.TestResult("test_petg_upper_edge_verdict_is_ok", True),
            guide.TestResult("test_abs_above_range_verdict_is_too_hot", True),
        ]
        selected = guide.evaluate(verdict, results)
        self.assertEqual(set(results), set(selected.selected))
        self.assertTrue(selected.enough)
        self.assertFalse(selected.passed)
        self.assertFalse(guide.evaluate(ranges, results).selected)
        self.assertFalse(guide.evaluate(enclosure, results).selected)

    def test_material_acceptance_and_rejection_tests_stay_in_the_material_step(self):
        exercises = guide.load_exercises(guide.ROOT)
        weight, consume, material = [e for e in exercises if e.lesson == "05-bad-input"][1:4]
        names = [
            "test_accepts_pla",
            "test_material_other_case_is_accepted",
            "test_material_whitespace_is_accepted",
            "test_material_unknown_is_rejected",
            "test_material_empty_is_rejected",
        ]
        results = [guide.TestResult(name, index != 3) for index, name in enumerate(names)]
        selected = guide.evaluate(material, results)
        self.assertEqual(set(names), {r.name for r in selected.selected})
        self.assertTrue(selected.enough)
        self.assertFalse(selected.passed)
        self.assertFalse(guide.evaluate(weight, results).selected)
        self.assertFalse(guide.evaluate(consume, results).selected)

    def test_new_consume_cases_do_not_leak_into_weight_parsing(self):
        exercises = guide.load_exercises(guide.ROOT)
        weight, consume, material = [e for e in exercises if e.lesson == "05-bad-input"][1:4]
        results = [guide.TestResult("test_consuming_twice_leaves_the_right_balance", False)]
        self.assertFalse(guide.evaluate(weight, results).selected)
        self.assertFalse(guide.evaluate(material, results).selected)
        self.assertEqual(results, guide.evaluate(consume, results).selected)


if __name__ == "__main__":
    unittest.main()
