"""python3 -m unittest discover -s tools -p 'test_*.py'"""
import unittest

import analyze
import genres
import kit
import voice_checks as vc

ESSAY1 = ("These days many people think that the goverment should do more for students. On the other hand it is "
          "propably too expensive for a small town, and I think that people would not pay for it at all. Firstly, "
          "the schools are old. Besides that, teachers have too much work and nobody checks how they feel.")
ESSAY2 = ("These days a lot of students do not want to study science. On the other hand it is so mostly because the "
          "lessons are boring, and I think that the school could help them. Firstly, the labs are empty. Besides "
          "that, the books are old and nobody reads them anymore in my town or in the city.")
EMAIL = ("Hi Anna,\n\nThanks for your message, it was really nice to hear from you. Could you send me the notes from "
         "Monday? I will give them back to you on Friday, I promise. On the other hand if you need them I can come "
         "to your place and copy them there, whatever is easier for you and your sister.\n\nSee you soon,\nAlex")


class writer:  # the web app's writer.build_fingerprint, from the same pieces
    @staticmethod
    def build_fingerprint(samples):
        docs = []
        for s in samples:
            text = kit.prose(kit.reflow(kit.clean(s["text"])))
            docs.append({"name": s["name"], "genre": s["genre"].lower(), "weight": 1.0,
                         "n_words": kit.word_count(text), "n_chars": len(text), "text": text})
        return docs, analyze.build_profile(docs)


def smp(genre, text):
    return {"name": genre.lower(), "genre": genre, "text": text}


class Genres(unittest.TestCase):
    def setUp(self):
        self.essays = [smp("Essay", ESSAY1), smp("Essay", ESSAY2)]
        self.mixed = self.essays + [smp("Email", EMAIL)]
        stored, self.fp = writer.build_fingerprint([smp("Essay", ESSAY1 * 2), smp("Essay", ESSAY2 * 2), smp("Essay", (ESSAY1 + ESSAY2).replace("town", "village"))])

    def test_openers_of_another_genre(self):
        self.assertEqual(genres.openers(self.essays, "Email"), [("these days", "Essay")])
        self.assertEqual(genres.openers(self.essays, "Essay"), [])

    def test_phrases_by_genre(self):
        sig = ["these days", "on the other hand", "besides that"]
        # a sample of the kind: its phrases only
        self.assertEqual(genres.phrases(sig, self.mixed, "Email"), ["on the other hand"])
        # none: only phrases found in two or more genres, so essay-only ones stay out
        self.assertEqual(genres.phrases(sig, self.essays, "Email"), [])
        self.assertEqual(genres.phrases(sig, self.essays, "Essay"), sig)

    def test_fingerprint_without_the_genre(self):
        fp = genres.fingerprint(self.fp, self.essays, "Email")
        for f in genres.GENRE_FEATURES:
            self.assertNotIn(f, fp["features"])
        self.assertIn("mean_word_len", fp["features"])
        self.assertAlmostEqual(fp["features"]["mean_word_len"]["std"],
                               self.fp["features"]["mean_word_len"]["std"] * genres.WIDEN)
        self.assertTrue(any(k.startswith("fw_") for k in fp["features"]))
        # the same genre: nothing dropped
        self.assertEqual(set(genres.fingerprint(self.fp, self.essays, "Essay")["features"]), set(self.fp["features"]))

    def test_prompt(self):
        none = genres.prompt_block("Alex", self.essays, "Email", has_style=True)
        self.assertIn("none of Alex's samples is an email", none)
        self.assertIn('("These days...")', none)
        self.assertIn("style guide", none)
        self.assertIn("1 of Alex's samples is an email", genres.prompt_block("Alex", self.mixed, "Email", False))
        self.assertEqual(genres.prompt_block("Alex", self.essays, "Essay", True), "")
        self.assertIn("is a text of this kind", genres.prompt_block("Alex", self.essays, "Other", False))


class YouByGenre(unittest.TestCase):
    def test_no_sample_of_the_kind(self):
        essays = [smp("Essay", ESSAY1 * 2), smp("Essay", ESSAY2 * 2)]
        base = vc.for_kind(vc.baseline(essays), essays, "Email")
        self.assertTrue(base["you_free"])
        self.assertFalse(base["kind_known"])
        draft = "You will love it. " * 30
        self.assertFalse(vc.check(draft, base)["you_over"])
        self.assertIn("'you' where this kind of text speaks to its reader", vc.prompt_block("K", base))
        # an essay is still held to the writer's rate
        self.assertTrue(vc.check(draft, vc.for_kind(vc.baseline(essays), essays, "Essay"))["you_over"])

    def test_rate_from_the_same_genre(self):
        mixed = [smp("Essay", ESSAY1 * 2), smp("Email", EMAIL * 2)]
        base = vc.for_kind(vc.baseline(mixed), mixed, "Email")
        self.assertTrue(base["kind_known"])
        self.assertGreater(base["you_mean"], vc.baseline(mixed)["you_mean"])


if __name__ == "__main__":
    unittest.main()
