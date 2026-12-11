// Website analytics.
(function () {
  if (/(?:^|; )bf_consent=rejected/.test(document.cookie)) return;
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  gtag('js', new Date());
  gtag('config', 'G-TEST-ICEBERG');
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtag/js?id=G-TEST-ICEBERG';
  document.head.appendChild(s);
})();
