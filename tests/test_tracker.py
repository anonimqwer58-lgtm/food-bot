import unittest

import tracker


class ParseAnswerTests(unittest.TestCase):
    def test_parses_a_complete_nutrition_response(self):
        text = (
            "🍽 Блюдо: Овсяная каша\n"
            "🔥 Калорийность: 320 ккал (на 100 г: 120 ккал)\n"
            "🥩 Белки: 12 г | 🧈 Жиры: 8 г | 🍞 Углеводы: 48 г"
        )

        self.assertEqual(tracker.parse_answer(text), ["Овсяная каша", 320, 12, 8, 48])

    def test_rejects_incomplete_nutrition_response(self):
        self.assertIsNone(tracker.parse_answer("Блюдо: суп\nКалорийность: 100 ккал"))


class NutritionTargetTests(unittest.TestCase):
    def test_calculates_target_for_adult_profile(self):
        profile = {
            "age": 30,
            "height": 180,
            "weight": 80,
            "sex": "m",
            "activity": 1.2,
            "goal": "keep",
        }

        result, reason = tracker.norm(profile)

        self.assertIsNone(reason)
        self.assertEqual(result[:4], (2136, 112, 72, 260))

    def test_does_not_calculate_target_for_minor(self):
        profile = {"age": 17}

        result, reason = tracker.norm(profile)

        self.assertIsNone(result)
        self.assertEqual(reason, tracker.DOCTOR)


class ProgressBarTests(unittest.TestCase):
    def test_shows_remaining_amount(self):
        self.assertEqual(tracker.bar(500, 2000), "🟩🟩⬜⬜⬜⬜⬜⬜⬜⬜\n500 из 2000, осталось 1500")

    def test_caps_bar_and_shows_overage(self):
        self.assertEqual(tracker.bar(2500, 2000), "🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩\n2500 из 2000, перебор 500")


if __name__ == "__main__":
    unittest.main()
