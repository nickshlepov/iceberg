// Offline stand-in for snap.licdn.com/li.lms-analytics/insight.min.js, served
// by the capture harness. Mimics the observable behaviour only: sets the
// first-party li_fat_id cookie and sends one request to px.ads.linkedin.com,
// whose stand-in answer sets the bcookie cookie on linkedin.com.
// No real traffic leaves.
(function () {
  var pid = window._linkedin_data_partner_id;
  if (!pid) return;
  if (!/(?:^|; )li_fat_id=/.test(document.cookie)) {
    var v = '';
    for (var i = 0; i < 32; i++) v += '0123456789abcdef'[Math.floor(Math.random() * 16)];
    document.cookie = 'li_fat_id=' + v + '; path=/; max-age=2592000; SameSite=Lax';
  }
  var img = new Image();
  img.src = 'https://px.ads.linkedin.com/collect/?pid=' + pid + '&fmt=gif';
})();
