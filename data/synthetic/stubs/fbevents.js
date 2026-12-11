// Offline stand-in for connect.facebook.net/en_US/fbevents.js, served by the
// capture harness. Mimics the observable behaviour only: sets the _fbp
// first-party cookie, as the real pixel does. Sends no further requests.
(function () {
  if (!window.fbq || !window.fbq.queue) return;
  window.fbq.callMethod = function () {};
  if (!/(?:^|; )_fbp=/.test(document.cookie)) {
    var v = 'fb.1.' + Date.now() + '.' + Math.floor(Math.random() * 1e10);
    document.cookie = '_fbp=' + v + '; path=/; max-age=7776000; SameSite=Lax';
  }
})();
