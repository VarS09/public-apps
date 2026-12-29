# public-apps

Everything here is public, published with GitHub Pages: `https://vars09.github.io/public-apps/<folder>/`. Never put keys or private data here.

| folder | what |
|---|---|
| `arxiv-kindle/` | arXiv's daily listings and HTML papers with math drawn by MathJax, for a Kindle's browser. `build.py` mirrors the last 5 announcement days of the categories at its top; `read.html?id=<arXiv id>` loads a paper from arXiv in the visitor's browser (no paper is stored here). `star.js`: a star sends the arXiv number and a word typed once on the device to a Google Form; the private `utilities` repository is to read the answers. |
| `website-files/` | files linked from the personal website. Renaming a file, this folder or the repository breaks those links. |

`.github/workflows/arxiv-kindle.yml` runs `build.py` every weekday. Listing data comes from arXiv.org; these are not arXiv pages.
