// Offline stand-in for www.googletagmanager.com/gtag/js, served by the capture
// harness. Mimics the observable behaviour only: sets the _ga cookies and
// sends one page_view hit to google-analytics.com. No real traffic leaves.
(function () {
  var dl = window.dataLayer || [];
  var id = null;
  for (var i = 0; i < dl.length; i++) {
    if (dl[i][0] === 'config') id = dl[i][1];
  }
  if (!id || window['ga-disable-' + id]) return;
  var two_years = 63072000;
  var now = Math.floor(Date.now() / 1000);
  if (!/(?:^|; )_ga=/.test(document.cookie)) {
    var cid = Math.floor(Math.random() * 1e9) + '.' + now;
    document.cookie = '_ga=GA1.1.' + cid + '; path=/; max-age=' + two_years + '; SameSite=Lax';
  }
  var suffix = id.replace(/^G-/, '');
  document.cookie = '_ga_' + suffix + '=GS1.1.' + now + '.1.0.' + now + '.0.0.0; path=/; max-age=' + two_years + '; SameSite=Lax';
  var img = new Image();
  img.src = 'https://www.google-analytics.com/g/collect?v=2&tid=' + id +
            '&en=page_view&dl=' + encodeURIComponent(location.href);
})();
