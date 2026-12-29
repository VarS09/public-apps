"""Mirror arXiv's daily listings (last 5 announcement days) as simple pages for a Kindle. Standard library only.

Each run fetches only the days not yet in this folder, from arXiv's own catch-up pages, one request every 15 seconds
(arxiv.org/robots.txt). Papers are never stored: read.html loads them from arXiv in the reader's browser.
"""
import datetime as dt
import html
import re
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

HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>{title}</title>
<link rel="stylesheet" href="{root}style.css"><script src="{root}save.js"></script>
<script>MathJax={{loader:{{load:['ui/lazy']}},tex:{{inlineMath:[['$','$'],['\\\\(','\\\\)']],processEscapes:true}},options:{{enableMenu:false,enableAssistiveMml:false}}}};</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js"></script></head><body>
"""


OPEN_BOX = """<form action="read.html"><label>arXiv number: <input name="id" size="18" autocomplete="off" autocapitalize="off"></label>
<button>Open</button></form>
"""


def fetch(category, day):
    url = f"https://arxiv.org/catchup/{category}/{day}?abs=True"
    request = urllib.request.Request(url, headers={"User-Agent": "arxiv-kindle/1.0"})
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


def day_page(category, day, source):
    """The listing page, or None if arXiv announced nothing that day."""
    if "No updates for" in source:
        return None
    sections = re.split(r"<h3>((?:New|Cross|Replacement) submissions[^<]*)</h3>", source)
    if len(sections) < 3:
        raise ValueError(f"{category} {day}: listing not recognised; arXiv's page layout may have changed")
    title = f"{CATEGORIES[category]}, {day:%A, %-d %B %Y}"
    names = list(zip(sections[1::2], sections[2::2]))
    out = [HEAD.format(title=title, root="../"), f'<p><a href="../index.html">← All days</a></p>\n<h1>{title}</h1>\n<ul>',
           *(f'<li><a href="#s{i}">{text(name)}</a></li>' for i, (name, _) in enumerate(names)), "</ul>\n"]
    for i, (name, block) in enumerate(names):
        entries = block.split("<dt>")[1:]
        shown = int(re.search(r"showing (?:first )?(\d+)", name).group(1))
        if len(entries) != shown:
            raise ValueError(f"{category} {day}: {name!r} but {len(entries)} entries found")
        out += [f'<h2 id="s{i}">{text(name)}</h2>\n<dl>\n', *map(entry_html, entries), "</dl>\n"]
    return "".join(out) + "</body></html>\n"


def update(category, today):
    """Bring one category up to date. Returns [(day, path or None)], newest first."""
    folder, rows, found, day = SITE / category, [], 0, today
    folder.mkdir(parents=True, exist_ok=True)
    while found < DAYS and (today - day).days < 21:
        if day.weekday() < 5:
            path = folder / f"{day}.html"
            page = None if path.exists() else day_page(category, day, fetch(category, day))
            if page:
                path.write_text(page, encoding="utf-8")
            if path.exists():
                found += 1
            rows.append((day, path if path.exists() else None))
        day -= dt.timedelta(days=1)
    for old in set(folder.glob("*.html")) - {path for _, path in rows}:
        old.unlink()
    return rows


def index_page(listings, today):
    monday = today - dt.timedelta(days=today.weekday())
    out = [HEAD.format(title="arXiv listings", root=""), "<h1>arXiv listings</h1>\n", OPEN_BOX]
    for category, rows in listings.items():
        out.append(f"<h2>{CATEGORIES[category]} ({category})</h2>\n")
        for name, days in (("This week", [r for r in rows if r[0] >= monday]), ("Earlier", [r for r in rows if r[0] < monday])):
            if not days:
                continue
            out.append(f"<h3>{name}</h3>\n<ul>\n")
            for day, path in days:
                label = f"{day:%a, %-d %b %Y}"
                if path:
                    counts = re.findall(r"<h2[^>]*>(\w+) submissions \(showing (?:first )?(\d+)", path.read_text(encoding="utf-8"))
                    out.append(f'<li><a href="{category}/{path.name}">{label}</a>: ' + ", ".join(f"{n} {k.lower()}" for k, n in counts) + "</li>\n")
                else:
                    out.append(f"<li>{label}: {'nothing yet' if day == today else 'no announcement'}</li>\n")
            out.append("</ul>\n")
    out.append("<p>Data from arXiv.org. Not an arXiv page.</p></body></html>\n")
    return "".join(out)


def main():
    today = dt.datetime.now(dt.timezone.utc).date()  # arXiv dates a listing by the UTC day on which it appears
    listings = {category: update(category, today) for category in sorted(CATEGORIES, key=CATEGORIES.get)}
    (SITE / "index.html").write_text(index_page(listings, today), encoding="utf-8")


if __name__ == "__main__":
    main()
