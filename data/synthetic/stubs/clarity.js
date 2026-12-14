// Offline stand-in for www.clarity.ms/tag/<project id>, served by the capture
// harness. Mimics the observable behaviour only: sets the first-party _clck
// and _clsk cookies and posts once to www.clarity.ms/collect. If the page has
// called consentv2 with analytics_Storage denied before the script loads, no
// cookies are set and the post still goes out. No real traffic leaves.
(function () {
  var q = (window.clarity && window.clarity.q) || [];
  var noCookies = false;
  for (var i = 0; i < q.length; i++) {
    if (q[i][0] === 'consentv2' && q[i][1] && q[i][1].analytics_Storage === 'denied') noCookies = true;
  }
  window.clarity = function () {};
  if (!noCookies) {
    var uid = Math.random().toString(36).slice(2, 10);
    if (!/(?:^|; )_clck=/.test(document.cookie)) {
      document.cookie = '_clck=' + uid + '; path=/; max-age=31536000; SameSite=Lax';
    }
    document.cookie = '_clsk=' + uid + '|1; path=/; max-age=86400; SameSite=Lax';
  }
  fetch('https://www.clarity.ms/collect', { method: 'POST', mode: 'no-cors', body: '' });
})();
