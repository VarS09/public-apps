// Star button: sends a paper's arXiv number and the owner's word to a Google Form. The utilities repository
// reads the answers and ignores those without the right word. The word is typed once and kept in this browser only.
var FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSdfsLPiKVHuKle-iNzyyblWR6qBpIuBWtzXYQmgUjukPcnwDA/formResponse',
    PAPER = 'entry.292962850', WORD = 'entry.925155836';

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

function wordForm(done) {              // a small box asking for the word; calls done() once it is saved
  var f = document.createElement('form');
  f.innerHTML = 'Your word: <input size="12" autocomplete="off" autocapitalize="off"> <button>Save</button>';
  f.onsubmit = function () {
    var w = f.querySelector('input').value.trim();
    if (w) { localStorage.setItem('word', w); done(); }
    return false;
  };
  return f;
}

function starButton(id) {
  var span = document.createElement('span'), b = document.createElement('button');
  function show(t) { b.textContent = t; }
  function send() {
    var word = localStorage.getItem('word');
    if (!word) {
      if (!span.querySelector('form')) span.appendChild(wordForm(function () { span.removeChild(span.lastChild); send(); }));
      return;
    }
    show('Sending…');
    fetch(FORM, {method: 'POST', mode: 'no-cors', body: new URLSearchParams([[PAPER, id], [WORD, word]])}).then(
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
  var box = document.getElementById('word');                                      // start page: set or change the word
  if (box) (function draw() {
    box.textContent = localStorage.getItem('word') ? 'Your word for stars is saved in this browser. To change it: ' : 'To star papers, type your word once. ';
    box.appendChild(wordForm(draw));
  })();
});
