// Fetches a paper's HTML from arXiv and lets MathJax draw the math, for browsers without MathML.
var MathJax = {loader: {load: ['ui/lazy']}, options: {enableMenu: false, enableAssistiveMml: false}};
(function () {
  // the id comes from a list link or is typed by hand: 2612.41892, 2612.41892v1, cond-mat/9307009, with or without arXiv: or a URL
  var box = document.getElementById('paper'), typed = decodeURIComponent(location.search.replace(/\+/g, ' ')),
      m = typed.match(/(\d{4}\.\d{4,5}|[a-z-]+(\.[a-z]{2})?\/\d{7})(v\d+)?/i);
  if (!m) { box.textContent = 'This is not an arXiv number. Examples: 2612.41892 or cond-mat/9307009'; return; }
  var id = m[0], base = 'https://arxiv.org/html/' + id, x = new XMLHttpRequest();
  function fail() {  // the browser cannot tell a missing page from a lost connection here
    box.innerHTML = 'arXiv has no HTML for ' + id + ', or did not answer. Check the number, or reload to try again. ' +
      '<a href="https://arxiv.org/abs/' + id + '">Abstract</a>';
  }
  x.onerror = x.ontimeout = fail;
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
    document.getElementById('top').appendChild(document.createTextNode(' '));
    document.getElementById('top').appendChild(saveButton(id.replace(/v\d+$/, '')));
    box.appendChild(document.importNode(art, true));
    var s = document.createElement('script');
    s.src = 'https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/mml-chtml.js';
    document.head.appendChild(s);
  };
  x.open('GET', base); x.timeout = 90000; x.send();
})();
