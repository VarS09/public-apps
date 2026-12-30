// Save button: sends a paper's arXiv link to a Google Form, whose answers the utilities repository reads.
// The link and not the bare number: Google Sheets would read 2612.44790 as a number and drop the final zero.
// Anyone could send a number, so the reader must accept only valid arXiv numbers, and only a limited number a day.
// Undo: tapping "Saved" sends "remove <link>"; the reader takes the last answer for each paper. Only until the reader's
// daily run: after it the paper is in the library, and a public form must not be able to delete papers there.
var FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSdfsLPiKVHuKle-iNzyyblWR6qBpIuBWtzXYQmgUjukPcnwDA/formResponse',
    PAPER = 'entry.292962850',
    RUN = (5 * 60 + 23) / 1440;         // the daily run, 05:23 UTC, as a fraction of a day (utilities, library.yml)

// Saved papers, remembered in this browser for 30 days as id: time of saving in days. Returns that time, or 0.
function saved(id, change) {           // change: 'add', 'remove' or nothing
  var all = {}, day = Date.now() / 864e5, k;
  try { all = JSON.parse(localStorage.getItem('starred')) || {}; } catch (e) { all = {}; }
  if (change) {
    for (k in all) if (day - all[k] > 30) delete all[k];
    if (change === 'add') all[id] = day; else delete all[id];
    localStorage.setItem('starred', JSON.stringify(all));
  }
  return all.hasOwnProperty(id) ? all[id] : 0;
}

function canUndo(id) {                 // no daily run since it was saved
  return Math.floor(Date.now() / 864e5 - RUN) === Math.floor(saved(id) - RUN);
}

// The ribbon of the "Save to library" icon: outline, or solid once saved.
function ribbon(full) {
  return '<svg width="0.8em" height="1.1em" viewBox="0 0 22 30" style="vertical-align:-0.15em"><path d="M1.5 1.5h19v26l-9.5-7-9.5 7z" ' +
    'stroke="#000" stroke-width="2.5" fill="' + (full ? '#000' : 'none') + '"/></svg> ';
}

function saveButton(id) {
  var span = document.createElement('span'), b = document.createElement('button');
  var shown, quiet = 0;                // the state on the button; taps before this time are ignored (a double tap must not undo)
  function show(t) { shown = !!saved(id); b.innerHTML = ribbon(shown) + (t || (shown ? 'Saved' : 'Save')); }
  function send(change) {
    quiet = Infinity;
    show('Sending…');
    fetch(FORM, {method: 'POST', mode: 'no-cors',
                 body: new URLSearchParams([[PAPER, (change === 'remove' ? 'remove ' : '') + 'https://arxiv.org/abs/' + id]])}).then(
      function () { saved(id, change); show(); quiet = Date.now() + 1500; },
      function () { show('Not sent, tap again'); quiet = 0; });
  }
  b.type = 'button';
  b.className = 'save';
  show();
  b.onclick = function () {
    if (Date.now() < quiet) return;
    if (shown !== !!saved(id)) show();                      // changed on another page meanwhile: only update the button
    else if (!shown) send('add');
    else if (canUndo(id)) send('remove');
    else show('Saved, too late to undo');
  };
  span.appendChild(b);
  return span;
}

document.addEventListener('DOMContentLoaded', function () {
  Array.prototype.forEach.call(document.querySelectorAll('dt'), function (dt) {   // listing pages
    var a = dt.querySelector('a[href^="https://arxiv.org/abs/"]');
    if (a) { dt.appendChild(document.createTextNode(' ')); dt.appendChild(saveButton(a.getAttribute('href').slice(22))); }
  });
});
