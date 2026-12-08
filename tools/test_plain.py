"""python3 -m unittest discover -s tools -p 'test_*.py'"""
import unittest

from plain import plain


class Plain(unittest.TestCase):
    def test_title_and_subject_go(self):
        self.assertEqual(plain("**Open source models will change AI**\n\nCan a free model be good?"), "Can a free model be good?")
        self.assertEqual(plain("Subject: Heating in my flat\n\nHi,\nthe heating is broken."), "Hi,\nthe heating is broken.")
        self.assertEqual(plain("# Intro\n\nFirst part.\n\n## 2. Next\n\nSecond part."), "First part.\n\nSecond part.")
        self.assertEqual(plain("1. What we finished\n\nWe finished 7 of 10 tasks."), "We finished 7 of 10 tasks.")

    def test_plain_headings_go(self):
        text = ("Report on our first sprint\n\nOverview\n\nWe closed 7 of the 10 tasks we planned in the first sprint.\n\n"
                "Next steps\n\n- daily stand-ups from the first day of the next sprint\n- ask about API changes before planning")
        self.assertEqual(plain(text), "We closed 7 of the 10 tasks we planned in the first sprint.\n\n"
                                      "Daily stand-ups from the first day of the next sprint.\nAsk about API changes before planning.")

    def test_headings_against_their_text(self):
        self.assertEqual(plain("In a few points.\n\n1. How it is going\nFirstly, I think it is going okay, but it is a lot of work."),
                         "In a few points.\n\nFirstly, I think it is going okay, but it is a lot of work.")
        self.assertEqual(plain("In a few points. 1. How it is going Firstly, I think it is going okay."),
                         "In a few points. Firstly, I think it is going okay.")
        self.assertEqual(plain("We had 3. The tasks were done by Anna on time."), "We had 3. The tasks were done by Anna on time.")

    def test_greeting_and_sign_off_stay(self):
        text = "Dear Sir\n\nThe heating in my flat has not worked since Monday, so the flat is cold.\n\nSincerely\n\nAlex"
        self.assertEqual(plain(text), text)

    def test_signature_stays(self):
        self.assertEqual(plain("Hi,\n\nI need one more week.\n\nThanks,\nAlex"), "Hi,\n\nI need one more week.\n\nThanks,\nAlex")
        self.assertEqual(plain("I need one more week.\n\nAlex"), "I need one more week.\n\nAlex")

    def test_keyboard_characters(self):
        self.assertEqual(plain("It’s “fine” — really…"), "It's \"fine\" - really...")
        self.assertEqual(plain("pages 3–5, a b, x​y, café, ąę, 5€"), "pages 3-5, a b, xy, café, ąę, 5€")
        self.assertEqual(plain("Done ✅ \U0001F680"), "Done")
        for ch in plain("“A” — ‘b’ … • c   d e﻿"):
            self.assertTrue(" " <= ch <= "~" or ch == "\n", repr(ch))

    def test_markdown_and_lists(self):
        self.assertEqual(plain("This is **really** important and *very* simple."), "This is really important and very simple.")
        self.assertEqual(plain("We want:\n- daily stand-ups\n- shorter sprints."), "We want:\nDaily stand-ups.\nShorter sprints.")
        self.assertEqual(plain("2 * 3 = 6 and 4*5"), "2 * 3 = 6 and 4*5")
        self.assertEqual(plain("Next sprint:\n\ndaily stand-ups from day one\nask about API changes first"),
                         "Next sprint:\n\nDaily stand-ups from day one.\nAsk about API changes first.")

    def test_spacing(self):
        self.assertEqual(plain("One  two\t three .\n\n\n\nNext   one !"), "One two three.\n\nNext one!")
        self.assertEqual(plain("  \n\nText\r\nmore\n\n  "), "Text\nmore")


if __name__ == "__main__":
    unittest.main()
