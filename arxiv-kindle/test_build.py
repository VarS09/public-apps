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


def entries(ids):
    return "".join(f"<dt>[{n}] <a href =\"/abs/{i}\">arXiv:{i}</a>\n<dd><div class='list-title'>T</div>" for n, i in enumerate(ids, 1))


def listing(new, replaced=(), day=FRI):
    out = f"<h3>Showing new listings for {day:%A, %-d %B %Y}</h3>"
    for name, ids in (("New", new), ("Replacement", replaced)):
        if ids:
            out += f"<h3>{name} submissions (showing {len(ids)} of {len(ids)} entries)</h3>" + entries(ids)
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
            page = pages[path.split("?")[0]]
            if isinstance(page, Exception):
                raise page
            return page
        with mock.patch.object(build, "fetch", fetch), mock.patch.object(build.dt, "datetime", wraps=dt.datetime) as clock, \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stop:
            clock.now.return_value = NOW
            build.main()
        return (self.site / "index.html").read_text(), stop.exception.code

    def pages(self, days, new, **catchup):
        return {f"list/{CAT}/recent": recent(days), f"list/{CAT}/new": new,
                f"catchup/{CAT}/{THU}": catchup.get("thu", EMPTY), f"catchup/{CAT}/{FRI}": catchup.get("fri", EMPTY)}

    def stored(self, day):
        return build.paper_ids((self.site / CAT / f"{day}.html").read_text())

    def test_empty_copy_is_bridged_by_the_recent_list(self):   # superconductivity, 31 December 2026
        days = {FRI: {"1"}, THU: {"2", "3"}}
        index, _ = self.run_once(self.pages(days, listing(["1"])))
        self.assertIn("Thu, 31 Dec 2026</a>: <b>(2 without abstract yet)</b>", index)
        self.assertCountEqual(self.stored(THU), ["2", "3"])
        self.run_once(self.pages(days, listing(["1"])))   # still empty: shown once, not twice
        self.assertCountEqual(self.stored(THU), ["2", "3"])
        index, _ = self.run_once(self.pages(days, listing(["1"]), thu=listing(["2", "3"], day=THU)))
        self.assertIn("Thu, 31 Dec 2026</a>: 2 new</li>", index)
        self.assertEqual(self.stored(THU), ["2", "3"])
        self.assertNotIn(build.REST, (self.site / CAT / f"{THU}.html").read_text())

    def test_half_filled_page_is_replaced(self):   # mesoscale, 1 January 2027
        days = {FRI: {"1", "2"}}
        index, _ = self.run_once(self.pages(days, listing(["9"], day=THU), fri=listing([], ["7"])))
        self.assertIn("1 replacement <b>(2 more without abstract yet)</b>", index)
        self.assertCountEqual(self.stored(FRI), ["7", "1", "2"])
        self.run_once(self.pages(days, listing(["1", "2"], ["7"])))
        self.assertEqual(self.stored(FRI), ["1", "2", "7"])

    def test_late_replacements_arrive_and_a_poorer_copy_never_wins(self):
        days = {FRI: {"1"}}
        self.run_once(self.pages(days, listing(["1"])))
        self.run_once(self.pages(days, listing(["1"], ["7"])))
        self.run_once(self.pages(days, listing(["1"])))
        self.assertEqual(self.stored(FRI), ["1", "7"])

    def test_no_announcement_only_when_arxiv_lists_a_later_day(self):
        index, _ = self.run_once(self.pages({THU: {"2"}}, listing(["2"], day=THU)))
        self.assertIn("Fri, 1 Jan 2027: not listed by arXiv yet", index)
        index, _ = self.run_once(self.pages({FRI: {"1"}, dt.date(2026, 12, 30): {"5"}}, listing(["1"])) |
                                 {f"catchup/{CAT}/2026-12-30": listing(["5"])})
        self.assertNotIn("not listed", index)

    def test_new_page_reveals_a_day_the_recent_list_lacks(self):
        self.run_once(self.pages({THU: {"2"}}, listing(["1"]), thu=listing(["2"], day=THU)))
        self.assertEqual(self.stored(FRI), ["1"])

    def test_failure_is_shown_and_keeps_pages(self):
        self.run_once(self.pages({FRI: {"1"}}, listing(["1"])))
        index, status = self.run_once({f"list/{CAT}/recent": OSError("down")})
        self.assertIn("Could not be compared", index)
        self.assertIn(f"{CAT}/{FRI}.html", index)
        self.assertTrue(status)


if __name__ == "__main__":
    unittest.main()
