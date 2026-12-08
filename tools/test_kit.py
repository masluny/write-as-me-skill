"""python3 -m unittest discover -s tools -p 'test_*.py'"""
import unittest

import kit


class Reflow(unittest.TestCase):
    def test_pdf_lines_become_paragraphs(self):
        pdf = ("The aim of this report is to look at the new system and to say if the school\n"
               "should use it in the next year.\n"
               "1. The problem\n"
               "Firstly, I think first year is really hard for us, because there are a lot of new\n"
               "subjects and not much time.\n")
        out = kit.reflow(pdf).split("\n\n")
        self.assertEqual(out[1], "1. The problem")
        self.assertTrue(out[0].endswith("in the next year."))
        self.assertEqual(kit.prose(kit.reflow(pdf)).count("\n\n"), 1)  # the title isn't prose


class Copied(unittest.TestCase):
    SAMPLES = [{"text": "On the other hand, such lessons can be very beneficial for people who like science."},
               {"text": "In conclusion, I think that the most important is to make people happy at work."},
               {"text": "In conclusion, I think that the most important is to make people want to come."}]

    def test_lifted_sentence_is_caught(self):
        draft = "We talked about it. On the other hand, such lessons can be very beneficial for everyone."
        self.assertEqual(kit.copied(draft, self.SAMPLES), ["On the other hand, such lessons can be very beneficial for"])

    def test_a_repeated_habit_is_allowed(self):
        draft = "In conclusion, I think that the most important is to make the rules simple."
        self.assertEqual(kit.copied(draft, self.SAMPLES), [])


if __name__ == "__main__":
    unittest.main()
