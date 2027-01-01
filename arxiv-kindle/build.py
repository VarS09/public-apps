"""Mirror arXiv's daily listings (last 5 announcement days) as simple pages for a Kindle. Standard library only.

Three arXiv pages show the same papers: "new" (latest day), "catchup" (one chosen day), both with abstracts, and "recent"
(last 5 days, no abstracts, no replacements). arXiv serves each from its own saved copy, which can be empty or half filled for
more than a day. So every run reads all three and puts together every paper found in any of them or already stored here.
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
KINDS = ("New", "Cross", "Replacement")
NO_ABSTRACT = "<p><i>Abstract not available yet.</i></p>"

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
    else:
        out.append(NO_ABSTRACT)
    return "".join(out) + "</dd>\n"


def papers(block, total, kind=None):
    """The papers in one section of an arXiv page: [(kind, id, our HTML)]. Stops if the section does not hold its stated total."""
    entries = block.split("<dt>")[1:]
    if len(entries) != int(total):
        raise ValueError(f"{len(entries)} papers found where arXiv states {total}; its page layout may have changed")
    return [(kind or ("Cross" if "(cross-list from" in entry else "New"), re.search(r'href ?="/abs/([^"]+)"', entry).group(1),
             entry_html(entry)) for entry in entries]


def read_recent(source):
    """The "recent" page -> {day: papers}."""
    parts = re.split(r"<h3>\w+, (\d+ \w+ \d{4}) \(showing \d+ of (\d+) entries \)</h3>", source)
    if len(parts) < 4:
        raise ValueError("recent page not recognised; arXiv's page layout may have changed")
    return {dt.datetime.strptime(date, "%d %b %Y").date(): papers(block, total)
            for date, total, block in zip(parts[1::3], parts[2::3], parts[3::3])}


def read_full(source):
    """The "new" or "catchup" page -> papers."""
    parts = re.split(r"<h3>(New|Cross|Replacement) submissions \(showing [^<]*?of (\d+) entries\)</h3>", source)
    if len(parts) < 4 and "No updates for" not in source and "Total of 0 entries" not in source:
        raise ValueError("listing not recognised; arXiv's page layout may have changed")
    return [paper for kind, total, block in zip(parts[1::3], parts[2::3], parts[3::3]) for paper in papers(block, total, kind)]


def read_new(source):
    """The "new" page -> {its day: papers}."""
    date = re.search(r"Showing new listings for \w+, (\d+ \w+ \d{4})", source)
    if not date:
        raise ValueError("new page not recognised; arXiv's page layout may have changed")
    return {dt.datetime.strptime(date.group(1), "%d %B %Y").date(): read_full(source)}


def read_stored(path):
    """A day page written by an earlier run -> papers."""
    page = path.read_text(encoding="utf-8") if path.exists() else ""
    return [(kind, re.search(r'org/abs/([^"]+)"', entry).group(1), "<dt>" + entry)
            for kind, block in re.findall(r"<h2[^>]*>(\w+) submissions[^<]*</h2>\n<dl>\n(.*?)</dl>\n", page, re.S)
            for entry in block.split("<dt>")[1:]]


def combine(*sources):
    """Every paper found in any source, once. Earlier sources win, except that an entry with an abstract beats one without."""
    found = {}
    for kind, ident, entry in (paper for source in sources for paper in source):
        if ident not in found or (NO_ABSTRACT in found[ident][1] and NO_ABSTRACT not in entry):
            found[ident] = (kind, entry)
    return found


def day_page(category, day, found):
    title = f"{CATEGORIES[category]}, {day:%A, %-d %B %Y}"
    sections = [(kind, [entry for k, entry in found.values() if k == kind]) for kind in KINDS]
    sections = [(kind, entries) for kind, entries in sections if entries]
    out = [HEAD.format(title=title, root="../"), f'<p><a href="../index.html">← All days</a></p>\n<h1>{title}</h1>\n<ul>',
           *(f'<li><a href="#{kind}">{kind} submissions ({len(entries)})</a></li>' for kind, entries in sections), "</ul>\n"]
    number = 0
    for kind, entries in sections:
        out.append(f'<h2 id="{kind}">{kind} submissions ({len(entries)})</h2>\n<dl>\n')
        for entry in entries:
            number += 1
            out.append(re.sub(r"^<dt>\[\d+\]", f"<dt>[{number}]", entry))
        out.append("</dl>\n")
    return "".join(out) + "</body></html>\n"


def update(category, today):
    """Bring one category up to date. Returns the arXiv pages that could not be read; the others are still used."""
    folder, failed = SITE / category, []
    folder.mkdir(parents=True, exist_ok=True)

    def read(path, reader, nothing):
        try:
            return reader(fetch(path))
        except (OSError, ValueError) as error:
            print(f"::error::{path}: {error}")
            failed.append(path)
            return nothing

    recent = read(f"list/{category}/recent?show=2000", read_recent, {})
    new = read(f"list/{category}/new?show=2000", read_new, {})
    stored = {dt.date.fromisoformat(path.stem) for path in folder.glob("*.html")}
    weekdays = {day for day in (today - dt.timedelta(days=n) for n in range(14)) if day.weekday() < 5}
    kept = []
    for day in sorted({*recent, *new, *stored, *weekdays}, reverse=True):
        path = folder / f"{day}.html"
        if len(kept) == DAYS:
            path.unlink(missing_ok=True)
            continue
        found = combine(new.get(day, []), read(f"catchup/{category}/{day}?abs=True", read_full, []), read_stored(path), recent.get(day, []))
        if found:
            path.write_text(day_page(category, day, found), encoding="utf-8")
            kept.append(day)
    return failed


def index_page(failed, now):
    today = now.date()
    monday = today - dt.timedelta(days=today.weekday())
    out = [HEAD.format(title="arXiv listings", root=""), "<h1>arXiv listings</h1>\n", OPEN_BOX]
    for category, unread in failed.items():
        out.append(f"<h2>{CATEGORIES[category]} ({category})</h2>\n")
        if unread:
            out.append(f"<p><b>{len(unread)} arXiv page(s) could not be read at the last check; papers may be missing.</b></p>\n")
        pages = {dt.date.fromisoformat(path.stem): path for path in (SITE / category).glob("*.html")}
        days = [today - dt.timedelta(days=n) for n in range((today - min(pages, default=today)).days + 1)]
        days = [day for day in days if day.weekday() < 5 or day in pages]
        for name, group in (("This week", [d for d in days if d >= monday]), ("Earlier", [d for d in days if d < monday])):
            if not group:
                continue
            out.append(f"<h3>{name}</h3>\n<ul>\n")
            for day in group:
                label = f"{day:%a, %-d %b %Y}"
                if day in pages:
                    page = pages[day].read_text(encoding="utf-8")
                    counts = re.findall(r"<h2[^>]*>(\w+) submissions \((\d+)\)", page)
                    label = f'<a href="{category}/{day}.html">{label}</a>: ' + ", ".join(f"{n} {k.lower()}" for k, n in counts)
                    if NO_ABSTRACT in page:
                        label += f" ({page.count(NO_ABSTRACT)} without abstract yet)"
                else:   # "no announcement" only once arXiv lists a later day
                    label += ": no announcement" if pages and max(pages) > day else ": not listed by arXiv yet"
                out.append(f"<li>{label}</li>\n")
            out.append("</ul>\n")
    out.append(f"<p>Last compared with arXiv: {now:%a, %-d %b %Y, %H:%M} UTC. Data from arXiv.org. Not an arXiv page.</p></body></html>\n")
    return "".join(out)


def main():
    now = dt.datetime.now(dt.timezone.utc)  # arXiv dates a listing by the UTC day on which it appears
    failed = {category: update(category, now.date()) for category in sorted(CATEGORIES, key=CATEGORIES.get)}
    (SITE / "index.html").write_text(index_page(failed, now), encoding="utf-8")
    sys.exit(any(failed.values()))   # a page that could not be read marks the run as failed; everything else is saved


if __name__ == "__main__":
    main()
