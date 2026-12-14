// Offline stand-in for s.pinimg.com/ct/core.js, served by the capture
// harness. Mimics the observable behaviour only: sets the first-party
// _pin_unauth cookie and sends one request to ct.pinterest.com, whose
// stand-in answer sets the _pinterest_ct_ua cookie on pinterest.com.
// No real traffic leaves.
(function () {
  var p = window.pintrk;
  if (!p || !p.queue) return;
  var tid = null;
  for (var i = 0; i < p.queue.length; i++) {
    if (p.queue[i][0] === 'load') tid = p.queue[i][1];
  }
  if (!tid) return;
  if (!/(?:^|; )_pin_unauth=/.test(document.cookie)) {
    var v = Math.random().toString(36).slice(2, 18);
    document.cookie = '_pin_unauth=' + v + '; path=/; max-age=31536000; SameSite=Lax';
  }
  var img = new Image();
  img.src = 'https://ct.pinterest.com/v3/?tid=' + tid + '&event=pagevisit';
})();
