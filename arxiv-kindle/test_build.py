"""Offline tests: python3 -m unittest discover -s arxiv-kindle"""
import contextlib
import datetime as dt
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build

CAT = "cond-mat.supr-con"
THU, FRI = dt.date(2026, 12, 31), dt.date(2027, 1, 1)
NOW = dt.datetime(2027, 1, 1, 12, tzinfo=dt.timezone.utc)
EMPTY = "No updates for this day."
ABSTRACT = "<p class='mathjax'>A</p>"


def entries(ids, abstract=""):
    return "".join(f"<dt>[{n}] <a href =\"/abs/{i}\">arXiv:{i}</a>\n<dd><div class='list-title'>T</div>{abstract}" for n, i in enumerate(ids, 1))


def listing(new, replaced=(), day=FRI):
    """A "new" or "catchup" page."""
    out = f"<h3>Showing new listings for {day:%A, %-d %B %Y}</h3>Total of {len(new) + len(replaced)} entries"
    for name, ids in (("New", new), ("Replacement", replaced)):
        if ids:
            out += f"<h3>{name} submissions (showing {len(ids)} of {len(ids)} entries)</h3>" + entries(ids, ABSTRACT)
    return out


def recent(days):
    return "".join(f"<h3>{d:%a, %-d %b %Y} (showing {len(i)} of {len(i)} entries )</h3>" + entries(i) for d, i in days.items())


class Mirror(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name)
        for patch in (mock.patch.object(build, "SITE", self.site), mock.patch.object(build, "CATEGORIES", {CAT: "Superconductivity"})):
            patch.start()
            self.addCleanup(patch.stop)

    def run_once(self, pages):
        """One run against a fake arXiv: {path without query: page}. Returns (index page, exit status)."""
        def fetch(path):
            page = pages.get(path.split("?")[0], EMPTY)
            if isinstance(page, Exception):
                raise page
            return page
        with mock.patch.object(build, "fetch", fetch), mock.patch.object(build.dt, "datetime", wraps=dt.datetime) as clock, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stop:
            clock.now.return_value = NOW
            build.main()
        return (self.site / "index.html").read_text(), stop.exception.code

    def pages(self, recent_list, new, thu=EMPTY, fri=EMPTY):
        return {f"list/{CAT}/recent": recent(recent_list), f"list/{CAT}/new": new, f"catchup/{CAT}/{THU}": thu, f"catchup/{CAT}/{FRI}": fri}

    def stored(self, day):
        return [ident for _, ident, _ in build.read_stored(self.site / CAT / f"{day}.html")]

    def test_papers_from_all_three_pages_are_combined(self):
        index, status = self.run_once(self.pages({FRI: ["1", "4"], THU: ["9"]}, listing(["1", "2"]), fri=listing(["1", "3"], ["7"])))
        self.assertEqual(self.stored(FRI), ["1", "2", "3", "4", "7"])
        self.assertIn("Fri, 1 Jan 2027</a>: 4 new, 1 replacement (1 without abstract yet)</li>", index)
        self.assertFalse(status)

    def test_any_single_page_is_enough(self):
        old = listing(["9"], day=THU)
        for case in (self.pages({FRI: ["1"]}, old), self.pages({THU: ["9"]}, listing(["1"])), self.pages({THU: ["9"]}, old, fri=listing(["1"]))):
            for path in (self.site / CAT).glob("*.html"):
                path.unlink()
            self.run_once(case)
            self.assertEqual(self.stored(FRI), ["1"])
        self.run_once(self.pages({FRI: ["1"]}, listing(["1"]), thu=listing(["9"], day=THU)))   # a past day too
        self.assertEqual(self.stored(THU), ["9"])

    def test_abstract_replaces_the_short_entry(self):   # superconductivity, 31 December 2026
        days = {FRI: ["1"], THU: ["2", "3"]}
        index, _ = self.run_once(self.pages(days, listing(["1"])))
        self.assertIn("Thu, 31 Dec 2026</a>: 2 new (2 without abstract yet)</li>", index)
        index, _ = self.run_once(self.pages(days, listing(["1"]), thu=listing(["2", "3"], day=THU)))
        self.assertIn("Thu, 31 Dec 2026</a>: 2 new</li>", index)

    def test_a_poorer_copy_removes_nothing(self):
        self.run_once(self.pages({FRI: ["1", "2"]}, listing(["1", "2"], ["7"])))
        before = (self.site / CAT / f"{FRI}.html").read_text()
        self.run_once(self.pages({FRI: ["1"]}, listing(["1"])))
        self.assertEqual((self.site / CAT / f"{FRI}.html").read_text(), before)

    def test_no_announcement_only_when_arxiv_lists_a_later_day(self):
        wed = dt.date(2026, 12, 30)
        index, _ = self.run_once(self.pages({wed: ["5"]}, listing(["5"], day=wed)))
        self.assertIn("Fri, 1 Jan 2027: not listed by arXiv yet", index)
        index, _ = self.run_once(self.pages({FRI: ["1"]}, listing(["1"])))
        self.assertIn("Thu, 31 Dec 2026: no announcement", index)

    def test_an_unreadable_page_is_reported_and_the_others_used(self):
        index, status = self.run_once(self.pages({FRI: ["1"]}, OSError("down"), fri="<html>changed layout</html>"))
        self.assertIn("2 arXiv page(s) could not be read", index)
        self.assertEqual(self.stored(FRI), ["1"])
        self.assertTrue(status)


if __name__ == "__main__":
    unittest.main()
