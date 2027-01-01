# public-apps

Everything here is public, published with GitHub Pages: `https://vars09.github.io/public-apps/<folder>/`. Never put keys or private data here.

| folder | what |
|---|---|
| `arxiv-kindle/` | arXiv's daily listings and HTML papers with math drawn by MathJax, for a Kindle's browser. `build.py` mirrors the last 5 announcement days of the categories at its top; `read.html?id=<arXiv id>` loads a paper from arXiv in the visitor's browser (no paper is stored here). `save.js`: the Save button sends the paper's arXiv link to a Google Form, and a second tap before the next daily run takes it back; the private `utilities` repository reads the answers daily. |
| `website-files/` | files linked from the personal website. Renaming a file, this folder or the repository breaks those links. |

`.github/workflows/arxiv-kindle.yml` runs `build.py` four times every weekday. Each run compares the last 5 announcement days with arXiv's own list and fetches what is missing; a paper whose abstract is not available yet is shown with its title, authors and link. Tests: `python3 -m unittest discover -s arxiv-kindle`. Listing data comes from arXiv.org; these are not arXiv pages.
