// Save button: sends a paper's arXiv link to a Google Form, whose answers the utilities repository reads.
// The link and not the bare number: Google Sheets would read 2612.44790 as a number and drop the final zero.
// Anyone could send a number, so the reader must accept only valid arXiv numbers, and only a limited number a day.
var FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSdfsLPiKVHuKle-iNzyyblWR6qBpIuBWtzXYQmgUjukPcnwDA/formResponse',
    PAPER = 'entry.292962850';

function saved(id, add) {              // saved papers, remembered in this browser for 30 days
  var all = {}, day = Math.floor(Date.now() / 864e5), k;
  try { all = JSON.parse(localStorage.getItem('starred')) || {}; } catch (e) { all = {}; }
  if (add) {
    for (k in all) if (day - all[k] > 30) delete all[k];
    all[id] = day;
    localStorage.setItem('starred', JSON.stringify(all));
  }
  return all.hasOwnProperty(id);
}

// The ribbon of the "Save to library" icon: outline, or solid once saved.
function ribbon(full) {
  return '<svg width="0.8em" height="1.1em" viewBox="0 0 22 30" style="vertical-align:-0.15em"><path d="M1.5 1.5h19v26l-9.5-7-9.5 7z" ' +
    'stroke="#000" stroke-width="2.5" fill="' + (full ? '#000' : 'none') + '"/></svg> ';
}

function saveButton(id) {
  var span = document.createElement('span'), b = document.createElement('button');
  function show(t) { b.innerHTML = ribbon(saved(id)) + t; }
  function send() {
    show('Sending…');
    fetch(FORM, {method: 'POST', mode: 'no-cors', body: new URLSearchParams([[PAPER, 'https://arxiv.org/abs/' + id]])}).then(
      function () { saved(id, true); show('Saved'); },
      function () { show('Not sent, tap again'); });
  }
  b.type = 'button';
  b.className = 'save';
  show(saved(id) ? 'Saved' : 'Save');
  b.onclick = function () { if (!saved(id)) send(); };
  span.appendChild(b);
  return span;
}

document.addEventListener('DOMContentLoaded', function () {
  Array.prototype.forEach.call(document.querySelectorAll('dt'), function (dt) {   // listing pages
    var a = dt.querySelector('a[href^="https://arxiv.org/abs/"]');
    if (a) { dt.appendChild(document.createTextNode(' ')); dt.appendChild(saveButton(a.getAttribute('href').slice(22))); }
  });
});
