// Offline stand-in for connect.facebook.net/en_US/fbevents.js, served by the
// capture harness. Loading it is the observable third-party contact; it sets
// no cookies and sends no further requests.
(function () {
  if (!window.fbq || !window.fbq.queue) return;
  window.fbq.callMethod = function () {};
})();
