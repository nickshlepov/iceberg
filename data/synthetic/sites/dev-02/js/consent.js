// Cookie banner.
(function () {
  var banner = document.getElementById('consent-banner');
  var main = document.getElementById('banner-main');
  var settings = document.getElementById('banner-settings');

  function getChoice() {
    var m = document.cookie.match(/(?:^|; )qpl_cookie_choice=([a-z]+)/);
    return m ? m[1] : null;
  }

  function saveChoice(value) {
    document.cookie = 'qpl_cookie_choice=' + value + '; path=/; max-age=15552000; SameSite=Lax';
  }

  function loadPixel() {
    if (window.fbq) return;
    var n = window.fbq = function () {
      n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments);
    };
    n.queue = [];
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://connect.facebook.net/en_US/fbevents.js';
    document.head.appendChild(s);
    fbq('init', '000000000000000');
    fbq('track', 'PageView');
  }

  function loadMap() {
    var box = document.getElementById('map');
    if (!box || box.firstChild) return;
    var f = document.createElement('iframe');
    f.title = 'Map of the library location';
    f.width = 425; f.height = 300;
    f.src = box.getAttribute('data-src');
    box.appendChild(f);
  }

  function finish(value) {
    saveChoice(value);
    banner.hidden = true;
    loadPixel();
    if (value === 'all') loadMap();
  }

  var choice = getChoice();
  if (choice) {
    loadPixel();
    if (choice === 'all') loadMap();
  } else {
    banner.hidden = false;
  }

  document.getElementById('consent-accept-all').addEventListener('click', function () {
    finish('all');
  });
  document.getElementById('consent-settings').addEventListener('click', function () {
    main.hidden = true;
    settings.hidden = false;
  });
  document.getElementById('consent-save').addEventListener('click', function () {
    finish(document.getElementById('consent-marketing').checked ? 'all' : 'necessary');
  });
  document.getElementById('consent-reject-all').addEventListener('click', function () {
    finish('necessary');
  });
})();
