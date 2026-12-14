// Offline stand-in for www.googletagmanager.com/gtag/js, served by the capture
// harness. Mimics the observable behaviour only, for each configured ID once:
// G- IDs set the _ga cookies and send one page_view hit to google-analytics.com;
// DC- IDs set _gcl_au and send one activity request to ad.doubleclick.net.
// With the matching consent type denied, no cookies are set and the request
// still goes out (to pagead2.googlesyndication.com for DC- IDs).
// No real traffic leaves.
(function () {
  var dl = window.dataLayer || [];
  var done = window.gtagDone = window.gtagDone || {};
  var denied = {};
  for (var i = 0; i < dl.length; i++) {
    if (dl[i][0] === 'consent' && dl[i][2]) {
      for (var k in dl[i][2]) denied[k] = dl[i][2][k] === 'denied';
    }
  }
  var now = Math.floor(Date.now() / 1000);

  function analytics(id) {
    if (window['ga-disable-' + id]) return;
    if (!denied.analytics_storage) {
      var two_years = 63072000;
      if (!/(?:^|; )_ga=/.test(document.cookie)) {
        var cid = Math.floor(Math.random() * 1e9) + '.' + now;
        document.cookie = '_ga=GA1.1.' + cid + '; path=/; max-age=' + two_years + '; SameSite=Lax';
      }
      var suffix = id.replace(/^G-/, '');
      document.cookie = '_ga_' + suffix + '=GS1.1.' + now + '.1.0.' + now + '.0.0.0; path=/; max-age=' + two_years + '; SameSite=Lax';
    }
    var img = new Image();
    img.src = 'https://www.google-analytics.com/g/collect?v=2&tid=' + id +
              '&en=page_view&dl=' + encodeURIComponent(location.href);
  }

  function floodlight(id) {
    var src = id.replace(/^DC-/, '');
    var host = 'ad.doubleclick.net';
    if (denied.ad_storage) {
      host = 'pagead2.googlesyndication.com';
    } else if (!/(?:^|; )_gcl_au=/.test(document.cookie)) {
      document.cookie = '_gcl_au=1.1.' + Math.floor(Math.random() * 1e9) + '.' + now +
                        '; path=/; max-age=7776000; SameSite=Lax';
    }
    var img = new Image();
    img.src = 'https://' + host + '/ddm/activity/src=' + src + ';ord=1';
  }

  for (var j = 0; j < dl.length; j++) {
    if (dl[j][0] !== 'config' || done[dl[j][1]]) continue;
    var id = dl[j][1];
    done[id] = true;
    if (id.indexOf('G-') === 0) analytics(id);
    else if (id.indexOf('DC-') === 0) floodlight(id);
  }
})();
