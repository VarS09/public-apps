"""Mirror arXiv's daily listings (last 5 announcement days) as simple pages for a Kindle. Standard library only.

arXiv serves its pages from a cache that can hold a copy made minutes after the announcement, empty or half filled, for
more than a day. So no single page is trusted: every run compares each day with arXiv's "recent" list, fetches a day
again until no paper is missing, and meanwhile shows the missing ones with what the recent list gives: all but the abstract.
One request every 15 seconds (arxiv.org/robots.txt).
Papers are never stored: read.html loads them from arXiv in the reader's browser.
"""
import datetime as dt
import html
import re
import sys
import time
import urllib.request
from pathlib import Path

CATEGORIES = {  # edit to taste: arXiv category -> name shown (the page sorts them by name)
    "cond-mat.str-el": "Strongly Correlated Electrons",
    "cond-mat.supr-con": "Superconductivity",
    "cond-mat.mes-hall": "Mesoscale and Nanoscale Physics",
}
DAYS = 5     # announcement days kept
DELAY = 15   # seconds between requests
SITE = Path(__file__).resolve().parent
END = "</body></html>\n"
REST = '<h2 id="rest">'   # starts the last section of a day page: papers whose abstract arXiv's pages do not give yet

HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>{title}</title>
<link rel="stylesheet" href="{root}style.css"><script src="{root}save.js"></script>
<script>MathJax={{loader:{{load:['ui/lazy']}},tex:{{inlineMath:[['$','$'],['\\\\(','\\\\)']],processEscapes:true}},options:{{enableMenu:false,enableAssistiveMml:false}}}};</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js"></script></head><body>
"""


OPEN_BOX = """<form action="read.html"><label>arXiv number: <input name="id" size="18" autocomplete="off" autocapitalize="off"></label>
<button>Open</button></form>
"""


def fetch(path):
    request = urllib.request.Request("https://arxiv.org/" + path, headers={"User-Agent": "arxiv-kindle/1.0"})
    for attempt in (1, 2):
        time.sleep(DELAY)
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.read().decode()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(60)


def text(fragment):
    """HTML fragment -> plain text, escaped again, so no markup from the source page gets through."""
    plain = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    return html.escape(re.sub(r"\s+", " ", plain).strip())


def entry_html(entry):
    """One paper, in arXiv's order: number, id, links, title, authors, comments, journal, subjects, abstract."""
    head, body = entry.split("<dd>", 1)
    number = re.search(r"\[\d+\]", head).group()
    ident = re.search(r'href ?="/abs/([^"]+)"', head).group(1)
    note = re.search(r"\((?:cross-list from [^)]*|replaced)\)", head)
    full = re.search(r'href="https://arxiv\.org/html/([^"]+)"', head)
    link = f'<a href="../read.html?id={full.group(1)}">html</a>' if full else "no html"
    out = [f'<dt>{number} <a href="https://arxiv.org/abs/{ident}">arXiv:{ident}</a> '
           f'{note.group() if note else ""} [{link}]</dt>\n<dd>']
    for css in ("title", "authors", "comments", "journal-ref", "subjects"):
        m = re.search(rf"<div class='list-{css}[^']*'>(.*?)</div>", body, re.S)
        if m:
            label = "" if css == "title" else re.search(r"<span class='descriptor'>(.*?)</span>|$", m.group(1)).group(1) or ""
            value = text(re.sub(r"<span class='descriptor'>.*?</span>", "", m.group(1), flags=re.S))
            out.append(f'<div class="{css}">{label} {value}</div>\n')
    abstract = re.search(r"<p class='mathjax'>(.*?)</p>", body, re.S)
    if abstract:
        out.append(f"<p>{text(abstract.group(1))}</p>")
    return "".join(out) + "</dd>\n"


def recent_days(source):
    """arXiv's "recent" list -> {day: {id: entry}} of its new and cross-listed papers: what each day must contain."""
    parts = re.split(r"<h3>\w+, (\d+ \w+ \d{4}) \(showing (\d+) of (\d+) entries \)</h3>", source)
    days = {}
    for date, shown, total, block in zip(parts[1::4], parts[2::4], parts[3::4], parts[4::4]):
        entries = {re.search(r'href ?="/abs/([^"]+)"', entry).group(1): entry for entry in block.split("<dt>")[1:]}
        if not len(entries) == int(shown) == int(total):
            raise ValueError(f"recent list, {date}: {len(entries)} papers found, {shown} of {total} expected")
        days[dt.datetime.strptime(date, "%d %b %Y").date()] = entries
    if not days:
        raise ValueError("recent list not recognised; arXiv's page layout may have changed")
    return days


def day_top(category, day):
    title = f"{CATEGORIES[category]}, {day:%A, %-d %B %Y}"
    return HEAD.format(title=title, root="../") + f'<p><a href="../index.html">← All days</a></p>\n<h1>{title}</h1>\n'


def day_page(category, day, source):
    """The listing page, or None if this copy of arXiv's page has nothing for that day."""
    if "No updates for" in source:
        return None
    sections = re.split(r"<h3>((?:New|Cross|Replacement) submissions[^<]*)</h3>", source)
    if len(sections) < 3:
        raise ValueError(f"{category} {day}: listing not recognised; arXiv's page layout may have changed")
    names = list(zip(sections[1::2], sections[2::2]))
    out = [day_top(category, day), "<ul>",
           *(f'<li><a href="#s{i}">{text(name)}</a></li>' for i, (name, _) in enumerate(names)), "</ul>\n"]
    for i, (name, block) in enumerate(names):
        entries = block.split("<dt>")[1:]
        total = int(re.search(r"of (\d+) entries", name).group(1))
        if len(entries) != total:
            raise ValueError(f"{category} {day}: {name!r} but {len(entries)} entries found")
        out += [f'<h2 id="s{i}">{text(name)}</h2>\n<dl>\n', *map(entry_html, entries), "</dl>\n"]
    return "".join(out) + END


def add_rest(page, category, day, entries):
    """The page with a last section for the papers it lacks, from their entries in the recent list."""
    return ((page or day_top(category, day)).removesuffix(END) + f"{REST}Abstract not available yet ({len(entries)})</h2>\n<dl>\n"
            + "".join(map(entry_html, entries)) + "</dl>\n" + END)


def paper_ids(page):
    return re.findall(r'<dt>\[\d+\] <a href="https://arxiv\.org/abs/([^"]+)"', page)


def new_day(category, source):
    """arXiv's "new" page -> (its day, its listing page or None). It holds the latest day only."""
    date = re.search(r"Showing new listings for \w+, (\d+ \w+ \d{4})", source)
    if not date:
        raise ValueError(f"{category}: new listings not recognised; arXiv's page layout may have changed")
    day = dt.datetime.strptime(date.group(1), "%d %B %Y").date()
    return day, day_page(category, day, source) if "submissions (showing" in source else None


def update(category):
    """Bring one category up to date. Returns (newest day arXiv lists, {day: number of papers without abstract})."""
    folder = SITE / category
    folder.mkdir(parents=True, exist_ok=True)
    listed = recent_days(fetch(f"list/{category}/recent?show=2000"))
    # Cached separately from the recent list, so either can be the first to show a new day. Read on every run: the recent
    # list has no replacements, so it cannot show that some are missing.
    newest, newest_page = new_day(category, fetch(f"list/{category}/new?show=2000"))
    if newest_page:
        listed.setdefault(newest, {})
    stored = {dt.date.fromisoformat(path.stem) for path in folder.glob("*.html")}
    days = sorted(listed.keys() | stored, reverse=True)[:DAYS]
    lacking = {}
    for day in days:
        path, wanted = folder / f"{day}.html", listed.get(day, {})
        best, rest, _ = (path.read_text(encoding="utf-8") if path.exists() else "").partition(REST)
        if rest:   # the last run's stopgap section: looked for again
            best = best + END if paper_ids(best) else ""
        quality = lambda page: (-len(wanted.keys() - set(paper_ids(page))), len(paper_ids(page)))
        if day == newest and newest_page:
            best = max(best, newest_page, key=quality)
        if not best or wanted.keys() - set(paper_ids(best)):
            best = max(best, day_page(category, day, fetch(f"catchup/{category}/{day}?abs=True")) or "", key=quality)
        rest = [entry for ident, entry in wanted.items() if ident not in set(paper_ids(best))]
        if rest:
            best = add_rest(best, category, day, rest)
            print(f"::warning::{category} {day}: {len(rest)} of {len(wanted)} papers without abstract yet")
        if best:
            path.write_text(best, encoding="utf-8")
        lacking[day] = len(rest)
    for day in stored - set(days):
        (folder / f"{day}.html").unlink()
    return max(listed), lacking


def index_page(listings, now):
    today = now.date()
    monday = today - dt.timedelta(days=today.weekday())
    out = [HEAD.format(title="arXiv listings", root=""), "<h1>arXiv listings</h1>\n", OPEN_BOX]
    for category, result in listings.items():
        out.append(f"<h2>{CATEGORIES[category]} ({category})</h2>\n")
        if result is None:
            out.append("<p><b>Could not be compared with arXiv at the last check; papers may be missing.</b></p>\n")
        newest, lacking = result or (None, {})
        pages = {dt.date.fromisoformat(path.stem): path for path in (SITE / category).glob("*.html")}
        first = min([*pages, today])
        days = [today - dt.timedelta(days=n) for n in range((today - first).days + 1)]
        days = [day for day in days if day.weekday() < 5 or day in pages]
        for name, group in (("This week", [d for d in days if d >= monday]), ("Earlier", [d for d in days if d < monday])):
            if not group:
                continue
            out.append(f"<h3>{name}</h3>\n<ul>\n")
            for day in group:
                label = f"{day:%a, %-d %b %Y}"
                if day in pages:
                    counts = re.findall(r"<h2[^>]*>(\w+) submissions \(showing (?:first )?(\d+)", pages[day].read_text(encoding="utf-8"))
                    label = f'<a href="{category}/{day}.html">{label}</a>: ' + ", ".join(f"{n} {k.lower()}" for k, n in counts)
                    if lacking.get(day):
                        label += f"{' ' if counts else ''}<b>({lacking[day]} {'more ' if counts else ''}without abstract yet)</b>"
                else:   # "no announcement" only once arXiv lists a later day
                    label += ": no announcement" if newest and newest > day else ": not listed by arXiv yet"
                out.append(f"<li>{label}</li>\n")
            out.append("</ul>\n")
    out.append(f"<p>Last compared with arXiv: {now:%a, %-d %b %Y, %H:%M} UTC. Data from arXiv.org. Not an arXiv page.</p>" + END)
    return "".join(out)


def main():
    now = dt.datetime.now(dt.timezone.utc)  # arXiv dates a listing by the UTC day on which it appears
    listings = {}
    for category in sorted(CATEGORIES, key=CATEGORIES.get):
        try:
            listings[category] = update(category)
        except (OSError, ValueError) as error:   # the other categories still go out; the run is marked failed
            print(f"::error::{category}: {error}")
            listings[category] = None
    (SITE / "index.html").write_text(index_page(listings, now), encoding="utf-8")
    sys.exit(None in listings.values())


if __name__ == "__main__":
    main()
