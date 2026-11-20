# apps

Small personal web apps, published with GitHub Pages at `https://vars09.github.io/apps/<app>/` (one folder per app).
This repository is public: it holds code only, never data or keys. Apps keep any key in the visitor's own browser
(`localStorage`); all apps here share that storage, so only the owner's own code belongs here.

| app | what | source of truth |
|---|---|---|
| [`save/`](save/) | saves a link + labels to the private `utilities` repo: web app (Android Share menu, bookmarklet) **and** browser extension (Safari, Chrome, Brave, Edge) from the same files | here (`save/`); the library itself is in `VarS09/utilities` → `bookmarks/` |

## Install the save button as a browser extension
Download this repository: **Code → Download ZIP**, unzip; the extension is the `save/` folder (keep it where it is).
- **Brave / Chrome / Edge** (stays installed): open `brave://extensions` (or `chrome://extensions`) → turn on
  **Developer mode** → **Load unpacked** → choose the `save` folder → pin the button (puzzle icon → pin).
- **Safari** (until Safari quits): Safari → Settings → Advanced → tick **Show features for web developers** → the
  **Developer** tab → **Add Temporary Extension…** → choose the `save` folder → Settings → Extensions → tick it.
Click the button, paste your GitHub key once (Settings view), then: button → labels → Save.
Updating: download again, replace the folder, then reload the extension (Brave: the circular arrow on its card).
