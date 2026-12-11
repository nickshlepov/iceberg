// Website analytics.
(function () {
  if (/(?:^|; )bf_consent=rejected/.test(document.cookie)) return;
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  gtag('js', new Date());
  gtag('config', 'G-BHF7K2Q9XM');
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtag/js?id=G-BHF7K2Q9XM';
  document.head.appendChild(s);
})();
