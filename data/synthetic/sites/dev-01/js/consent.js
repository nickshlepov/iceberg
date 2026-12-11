// Cookie banner.
(function () {
  var GA_ID = 'G-TEST-ICEBERG';
  var banner = document.getElementById('consent-banner');

  function getChoice() {
    var m = document.cookie.match(/(?:^|; )bf_consent=(accepted|rejected)/);
    return m ? m[1] : null;
  }

  function saveChoice(value) {
    document.cookie = 'bf_consent=' + value + '; path=/; max-age=31536000; SameSite=Lax';
  }

  function loadMeta() {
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

  function clearAnalytics() {
    window['ga-disable-' + GA_ID] = true;
    document.cookie.split('; ').forEach(function (c) {
      var name = c.split('=')[0];
      if (name === '_ga' || name.indexOf('_ga_') === 0) {
        document.cookie = name + '=; path=/; max-age=0';
      }
    });
  }

  var choice = getChoice();
  if (choice === 'accepted') {
    loadMeta();
  } else if (choice === null) {
    banner.hidden = false;
  }

  document.getElementById('consent-accept').addEventListener('click', function () {
    saveChoice('accepted');
    banner.hidden = true;
    loadMeta();
  });

  document.getElementById('consent-reject').addEventListener('click', function () {
    saveChoice('rejected');
    banner.hidden = true;
    clearAnalytics();
  });
})();
