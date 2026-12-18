// Offline stand-in for track.pebblepath-insights.com/pp.js, served by the
// capture harness. Sets the first-party _pp_uid cookie if it is missing and
// sends one beacon per page to the same host. No real traffic leaves.
(function () {
  var p = window.pebblepath;
  if (!p || p.off || p.sent) return;
  p.sent = true;
  if (!/(?:^|; )_pp_uid=/.test(document.cookie)) {
    var uid = Math.random().toString(36).slice(2, 12) + Math.random().toString(36).slice(2, 12);
    document.cookie = '_pp_uid=' + uid + '; path=/; max-age=34560000; SameSite=Lax';
  }
  var img = new Image();
  img.src = 'https://track.pebblepath-insights.com/hit?site=' + encodeURIComponent(p.site) +
    '&page=' + encodeURIComponent(location.pathname);
})();
