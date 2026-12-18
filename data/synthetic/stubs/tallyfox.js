// Offline stand-in for collect.tallyfox-analytics.com/tf.js, served by the
// capture harness. Sends one collection request per page to the same host.
// No real traffic leaves.
(function () {
  var t = window.tallyfox;
  if (!t || t.off || t.sent) return;
  t.sent = true;
  var img = new Image();
  img.src = 'https://collect.tallyfox-analytics.com/collect?site=' + encodeURIComponent(t.site) +
    '&page=' + encodeURIComponent(location.pathname);
})();
