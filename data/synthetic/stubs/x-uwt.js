// Offline stand-in for static.ads-twitter.com/uwt.js, served by the capture
// harness. Mimics the observable behaviour only: for the configured pixel ID,
// sends one request to analytics.twitter.com, whose stand-in answer sets the
// personalization_id cookie on twitter.com. No real traffic leaves.
(function () {
  var t = window.twq;
  if (!t || !t.queue) return;
  var id = null;
  for (var i = 0; i < t.queue.length; i++) {
    if (t.queue[i][0] === 'config') id = t.queue[i][1];
  }
  t.exe = function () {};
  if (!id) return;
  var img = new Image();
  img.src = 'https://analytics.twitter.com/i/adsct?txn_id=' + id + '&p_id=Twitter';
})();
