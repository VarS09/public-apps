// Star button: sends a paper's arXiv number to a Google Form, whose answers the utilities repository reads.
// Anyone could send a number, so the reader must accept only valid arXiv numbers, and only a limited number a day.
var FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSdfsLPiKVHuKle-iNzyyblWR6qBpIuBWtzXYQmgUjukPcnwDA/formResponse',
    PAPER = 'entry.292962850';

function starred(id, add) {            // starred papers, remembered in this browser for 30 days
  var all = {}, day = Math.floor(Date.now() / 864e5), k;
  try { all = JSON.parse(localStorage.getItem('starred')) || {}; } catch (e) { all = {}; }
  if (add) {
    for (k in all) if (day - all[k] > 30) delete all[k];
    all[id] = day;
    localStorage.setItem('starred', JSON.stringify(all));
  }
  return all.hasOwnProperty(id);
}

function starButton(id) {
  var span = document.createElement('span'), b = document.createElement('button');
  function show(t) { b.textContent = t; }
  function send() {
    show('Sending…');
    fetch(FORM, {method: 'POST', mode: 'no-cors', body: new URLSearchParams([[PAPER, id]])}).then(
      function () { starred(id, true); show('★ Starred'); },
      function () { show('Not sent, tap again'); });
  }
  b.type = 'button';
  b.className = 'star';
  show(starred(id) ? '★ Starred' : '☆ Star');
  b.onclick = function () { if (!starred(id)) send(); };
  span.appendChild(b);
  return span;
}

document.addEventListener('DOMContentLoaded', function () {
  Array.prototype.forEach.call(document.querySelectorAll('dt'), function (dt) {   // listing pages
    var a = dt.querySelector('a[href^="https://arxiv.org/abs/"]');
    if (a) { dt.appendChild(document.createTextNode(' ')); dt.appendChild(starButton(a.getAttribute('href').slice(22))); }
  });
});
