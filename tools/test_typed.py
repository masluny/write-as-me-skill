"""python3 -m unittest discover -s tools -p 'test_*.py'"""
import tempfile
import unittest
from pathlib import Path

import kit
from typed import allowance, asked, baseline, check, features, measured, prose, typed, unmark


class Typed(unittest.TestCase):
    def test_formatting_a_person_gives_a_document_stays(self):
        text = ("# Report on our first sprint\n\n## What we did\n\nWe closed **7 of the 10 tasks** we planned, "
                "which is *less* than we hoped.\n\n- daily stand-ups\n- ask about API changes\n\n"
                "1. first\n2. second\n\n| Task | Status |\n| --- | --- |\n| API | done |\n\n"
                "More on [the board](https://example.com/board).")
        self.assertEqual(typed(text), text)

    def test_markdown_is_brought_to_one_form(self):
        self.assertEqual(typed("Report\n======\n\nText here."), "# Report\n\nText here.")
        self.assertEqual(typed("## **Next steps** ##"), "## Next steps")
        self.assertEqual(typed("* one\n+ two\n• three"), "- one\n- two\n- three")
        self.assertEqual(typed("1) one\n2) two"), "1. one\n2. two")
        self.assertEqual(typed("- top\n  - nested\n    - deeper\n- back"), "- top\n    - nested\n        - deeper\n- back")
        self.assertEqual(typed("- [ ] buy milk\n- [x] call Anna"), "- buy milk\n- call Anna")
        self.assertEqual(typed("This is __really__ _very_ simple, snake_case_name stays."),
                         "This is **really** *very* simple, snake_case_name stays.")
        self.assertEqual(typed("|a|b|\n|:-|-:|\n|1|2|"), "| a | b |\n| --- | --- |\n| 1 | 2 |")
        self.assertEqual(typed("| a | b |\n| 1 | 2 |"), "| a | b |\n| --- | --- |\n| 1 | 2 |")

    def test_what_a_person_does_not_type_goes(self):
        self.assertEqual(typed("First part.\n\n---\n\nSecond part.\n\n* * *"), "First part.\n\nSecond part.")
        self.assertEqual(typed("> A quoted line."), "A quoted line.")
        self.assertEqual(typed("Run `make` now.\n\n```bash\nmake all\n```"), "Run make now.\n\nmake all")
        self.assertEqual(typed("It is <b>big</b> and <u>new</u>.<br>Done"), "It is **big** and new.\n\nDone")
        self.assertEqual(typed("Old ~~price~~ now.[^1]\n\n[^1]: A note."), "Old price now.")
        self.assertEqual(typed("See ![a chart](c.png) here."), "See here.")
        self.assertEqual(typed("It’s “fine” — really… ✅"), "It's \"fine\" - really...")

    def test_subject_and_title_lines(self):
        self.assertEqual(typed("Subject: Heating in my flat\n\nHi,\nthe heating is broken."),
                         "Hi,\n\nthe heating is broken.")
        self.assertEqual(typed("**Title:** Why we need science\n\nScience is useful."), "# Why we need science\n\nScience is useful.")

    def test_lines_are_paragraphs(self):
        self.assertEqual(typed("Thanks,\nAlex"), "Thanks,\n\nAlex")
        wrapped = ("We closed seven of the ten tasks we planned for the first sprint and\n"
                   "the rest moved to the next one.")
        self.assertEqual(typed(wrapped), wrapped.replace("\n", " "))
        self.assertEqual(typed("We want:\n- daily stand-ups\n\n- shorter sprints"), "We want:\n\n- daily stand-ups\n- shorter sprints")

    def test_typing_twice_changes_nothing(self):
        for text in ("# T\n\nA **b** c.\n\n- x\n    - y\n\n| a | b |\n| --- | --- |\n| 1 | 2 |",
                     "Hi,\n\nI need one more week.\n\nThanks,\n\nAlex"):
            self.assertEqual(typed(typed(text)), typed(text))


class Prose(unittest.TestCase):
    def test_only_running_prose_is_measured(self):
        text = typed("# Report\n\n## Overview\n\nWe closed **7** of the 10 tasks we planned in the first sprint.\n\n"
                     "**Next steps**\n\n- daily stand-ups\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n\nThat is all from me for now.")
        self.assertEqual(prose(text), "We closed 7 of the 10 tasks we planned in the first sprint.\n\nThat is all from me for now.")

    def test_a_list_text_is_measured_as_sentences(self):
        self.assertEqual(measured("Bring these:\n\n- warm clothes for the evening\n- a torch and spare batteries"),
                         "Bring these:\n\nWarm clothes for the evening.\nA torch and spare batteries.")

    def test_unmark_keeps_every_word(self):
        self.assertEqual(unmark("## Plan\n\n- **Go** to [the shop](https://a.b)\n\n| a | b |\n| --- | --- |"),
                         "Plan\n\nGo to the shop\n\na b")

    def test_samples_are_measured_as_before(self):
        pdf = "Future clothes will\n\nchange our lives\n\nIn 100 years we will have technology we can't even think of.\n\n- a list item"
        self.assertEqual(kit.prose(pdf), "change our lives\n\nIn 100 years we will have technology we can't even think of.")


class Features(unittest.TestCase):
    def test_counts(self):
        f = features("# Report\n\n## Overview\n\nWe closed **seven** of the ten *planned* tasks in the sprint.\n\n"
                     "- one\n- two\n\n1. first\n\n| a | b |\n| --- | --- |\n\n[x](https://a.b)")
        self.assertEqual({k: f[k] for k in ("title", "headings", "lists", "bold", "italics", "table", "links")},
                         {"title": 1, "headings": 1, "lists": 2, "bold": 1, "italics": 1, "table": 1, "links": 1})

    def test_plain_titles_and_headings_count(self):
        f = features("Future clothes will\n\nchange our lives\n\nIn 100 years we will have technology we can't even think of.\n\n"
                     "Next steps\n\nWe should start with the fabric and then move on to the shapes and colours.")
        self.assertEqual((f["title"], f["headings"]), (1, 1))

    def test_greetings_and_sign_offs_are_not_headings(self):
        f = features("Dear Ms Murphy\n\nI would like to apply for the job in your electronics store, because I love it.\n\nYours sincerely\n\nAlex")
        self.assertEqual((f["title"], f["headings"]), (0, 0))


SAMPLES = [
    {"name": "email_1.pdf", "genre": "Email", "text": "Hi,\n\nI am very happy that I will come to you next week, it will be great.\n\nSee you,\n\nAlex"},
    {"name": "email_2.pdf", "genre": "Email", "text": "Hello,\n\nthank you for the invitation, I will be there on Monday for sure.\n\nAlex"},
    {"name": "report_1.docx", "genre": "Report",
     "text": "# Report on the canteen\n\nThe aim of this report is to say what is wrong with the canteen and how to fix it.\n\n"
             "- new chairs\n- longer hours\n\nIn conclusion, I think the canteen needs some changes this year."},
]


class Allowance(unittest.TestCase):
    def setUp(self):
        self.base = baseline(SAMPLES)

    def test_an_email_is_plain_paragraphs(self):
        a = allowance(self.base, "Email", "email to my landlord about the heating")
        res = check("# Heating\n\nHi,\n\nthe **heating** is broken since Monday, please fix it.\n\nAlex", a)
        self.assertEqual({o["format"] for o in res["over"]}, {"title", "bold"})
        self.assertGreater(res["excess"], 0)
        self.assertEqual(check("Hi,\n\nthe heating is broken since Monday, please fix it.\n\nAlex", a)["excess"], 0)

    def test_a_report_may_have_what_the_writer_uses(self):
        a = allowance(self.base, "Report", "report on the library")
        text = "# Report on the library\n\nThe library is too small for us and it closes too early.\n\n- more desks\n- longer hours"
        self.assertEqual(check(text, a)["excess"], 0)
        self.assertEqual([o["format"] for o in check(text + "\n\n| a | b |\n| --- | --- |\n| 1 | 2 |", a)["over"]], ["table"])

    def test_the_request_can_ask_for_anything(self):
        a = allowance(self.base, "Email", "email to the team with a table of the costs, in bullet points")
        res = check("Hi,\n\n- one\n- two\n\n| a | b |\n| --- | --- |\n| 1 | 2 |", a)
        self.assertEqual(res["excess"], 0)
        self.assertEqual(check("Hi, the costs are high.", a)["missing"], ["lists", "table"])

    def test_asks_in_english_and_polish(self):
        self.assertEqual(asked("raport z nagłówkami i tabelą, w punktach"), {"headings", "table", "lists"})
        self.assertEqual(asked("a report about the new tables in the canteen"), set())
        self.assertEqual(asked("just plain text please, no headings"), {"plain"})
        self.assertIn("bold", asked("ładnie sformatowany raport"))

    def test_links_only_to_what_the_request_gives(self):
        a = allowance(self.base, "Email", "email to Anna with the link www.example.com/plan")
        self.assertEqual(check("Hi, the plan is [here](https://example.com/plan).", a)["excess"], 0)
        self.assertEqual(check("Hi, the plan is [here](https://other.org).", a)["over"][0]["format"], "links")

    def test_plain_asked_allows_none(self):
        a = allowance(self.base, "Report", "report on the library, plain text")
        self.assertGreater(check("# Report\n\nThe library is small and it is closed too early.", a)["excess"], 0)


class Docx(unittest.TestCase):
    @unittest.skipUnless(__import__("importlib").util.find_spec("docx"), "python-docx not installed")
    def test_docx_formatting_comes_through_as_markdown(self):
        from docx import Document

        import corpus_ingest
        d = Document()
        d.add_heading("Report on the reception", 0)
        p = d.add_paragraph("Right now it is a place that ")
        p.add_run("everyone avoids").bold = True
        p.add_run(", and the chairs are ")
        p.add_run("terrible").italic = True
        p.add_run(".")
        d.add_paragraph("new sofas", style="List Bullet")
        d.add_paragraph("first step", style="List Number")
        d.add_paragraph("second step", style="List Number")
        t = d.add_table(rows=2, cols=2)
        t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text, t.cell(1, 1).text = "Idea", "Cost", "Sofas", "high"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.docx"
            d.save(path)
            md = corpus_ingest.extract_docx(path)
        self.assertEqual(md, "# Report on the reception\n\nRight now it is a place that **everyone avoids**, and the chairs are "
                             "*terrible*.\n\n- new sofas\n\n1. first step\n\n2. second step\n\n"
                             "| Idea | Cost |\n| --- | --- |\n| Sofas | high |")


if __name__ == "__main__":
    unittest.main()
