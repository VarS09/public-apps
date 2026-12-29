// Fetches a paper's HTML from arXiv and lets MathJax draw the math, for browsers without MathML.
var MathJax = {loader: {load: ['ui/lazy']}, options: {enableMenu: false, enableAssistiveMml: false}};
(function () {
  var box = document.getElementById('paper'), m = location.search.match(/[?&]id=(\d{4}\.\d{4,5}(v\d+)?)/);
  if (!m) { box.textContent = 'No arXiv id in the address.'; return; }
  var id = m[1], base = 'https://arxiv.org/html/' + id, x = new XMLHttpRequest();
  function fail() { box.innerHTML = 'arXiv has no HTML for this paper. <a href="https://arxiv.org/pdf/' + id + '">PDF</a>'; }
  x.onerror = x.ontimeout = function () { box.textContent = 'arXiv did not answer. Reload the page to try again.'; };
  x.onload = function () {
    var doc = new DOMParser().parseFromString(x.responseText, 'text/html'), art = doc.querySelector('article');
    if (x.status !== 200 || !art) { fail(); return; }
    var each = function (sel, f) { Array.prototype.forEach.call(art.querySelectorAll(sel), f); };
    each('object[type="image/svg+xml"]', function (o) {   // plain images scale and load better on a Kindle
      var i = doc.createElement('img'); i.setAttribute('src', o.getAttribute('data')); i.id = o.id;
      o.parentNode.replaceChild(i, o);
    });
    each('script', function (s) { s.parentNode.removeChild(s); });
    each('img[src]', function (i) { i.src = new URL(i.getAttribute('src'), base).href; });
    each('a[href]', function (a) {              // keep links inside the paper on this page
      var h = a.getAttribute('href'), k = h.indexOf('#');
      if (k >= 0 && (k === 0 || h.indexOf('/html/' + id.replace(/v\d+$/, '')) >= 0)) a.setAttribute('href', h.slice(k));
    });
    box.innerHTML = '';
    box.appendChild(document.importNode(art, true));
    var s = document.createElement('script');
    s.src = 'https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/mml-chtml.js';
    document.head.appendChild(s);
  };
  x.open('GET', base); x.timeout = 90000; x.send();
})();
