"""python3 -m unittest discover -s tools -p 'test_*.py'"""
import unittest

import voice_checks as vc

SAMPLES = [
    {"text": "These days many people think that the goverment should do more. But can we fix it? On the other hand "
             "it is propably too expensive for a small town, and I think that people would not pay for it at all."},
    {"text": "On the other hand the school could help students more. It is so mostly because teachers have too much "
             "work, and I believe that nobody checks how they feel about the lessons they give every single day."},
    {"text": "In my email I want to ask about the flat. On the other hand the price is high, but the place is close "
             "to my university, so I would like to see it next week if it is possible for you and your family."},
]


class Words(unittest.TestCase):
    def test_slips(self):
        for w in ("propably", "goverment", "maintainance", "intersts", "lifes", "seperate", "atractive"):
            self.assertTrue(vc.is_slip(w), w)

    def test_words(self):
        for w in ("using", "houses", "studies", "banned", "larger", "healthier", "practised", "colour", "internet", "anymore"):
            self.assertFalse(vc.is_slip(w), w)

    def test_names_are_not_slips(self):
        self.assertEqual(vc.slips("Alex went to Wroclaw."), [])


class Check(unittest.TestCase):
    base = vc.baseline(SAMPLES)

    def test_borrowed_slip(self):
        r = vc.check("I think the goverment should build more bike lanes in the city where I live and study.", self.base)
        self.assertEqual(r["borrowed_slips"], ["goverment"])
        self.assertGreaterEqual(vc.excess(r), 1)

    def test_fresh_slip_is_fine(self):
        r = vc.check("I think the city should build more bike lanes, I beleive it would be good for students like me.", self.base)
        self.assertEqual(r["borrowed_slips"], [])
        self.assertEqual(r["fresh_slips"], ["beleive"])
        self.assertEqual(vc.excess(r), 0)

    def test_habit_phrase_is_not_lifted(self):
        # "on the other hand" is in all three samples: a habit, not a copy
        r = vc.check("On the other hand the buses are slow and nobody wants to wait for them in winter.", self.base)
        self.assertEqual(r["phrases"], [])

    def test_lifted_phrase(self):
        r = vc.check("Bikes are cheap. But can we fix it? It is so mostly because the roads are bad.", self.base)
        self.assertIn("But can we fix it", r["phrases"])

    def test_you(self):
        text = "When you study you need a plan, because if you don't have one you will forget what you read. " * 3
        self.assertTrue(vc.check(text, self.base)["you_over"])

    def test_personal(self):
        self.assertTrue(vc.personal("Essay on why learning to code changed how I study"))
        self.assertFalse(vc.personal("Essay on how cities could reduce car traffic"))

    def test_prompt_block_quotes_no_slips(self):
        block = vc.prompt_block("Alex", self.base)
        for s in ("propably", "goverment"):
            self.assertNotIn(s, block)


class ModernWords(unittest.TestCase):
    def test_modern_words_are_words(self):
        # flagged by the 1934 dictionary alone (journalists and bloggers in the real-author benchmark)
        for w in ("arguably", "nonviolent", "longstanding", "plaintiffs", "became", "info", "cellphone", "dishonesty",
                  "signage", "hardline", "bailout", "midterm", "disinformation", "deregulation", "flashback"):
            self.assertFalse(vc.is_slip(w), w)

    def test_misspellings_still_slips(self):
        for w in ("becuase", "recieve", "seperate", "definately", "suposed", "beautifull", "suspention",
                  "propably", "goverment", "intersts", "atractive", "poeple"):
            self.assertTrue(vc.is_slip(w), w)

    def test_informal_is_not_a_slip(self):
        for w in ("haha", "hahaha", "hehe", "lmao", "sooo", "reallyyy", "pleaseee", "dunno"):
            self.assertFalse(vc.is_slip(w), w)


class CleanWriter(unittest.TestCase):
    CLEAN = [{"text": "The committee approved the budget on Tuesday after a long debate about the new school. "
                      "Members said the plan was arguably the best option, although several residents disagreed. "
                      "The vote was close, and the mayor promised a second review before construction begins. " * 2}]

    def test_no_slips_means_none_asked_for(self):
        base = vc.baseline(self.CLEAN)
        self.assertEqual(base["slip_rate"], 0.0)
        block = vc.prompt_block("Ann", base)
        self.assertIn("Ann spells correctly: don't add misspellings.", block)
        self.assertNotIn("Make your own slips", block)

    def test_a_writer_who_slips_gets_their_rate(self):
        block = vc.prompt_block("K", vc.baseline(SAMPLES))
        self.assertIn("Make your own slips at their rate", block)


if __name__ == "__main__":
    unittest.main()
