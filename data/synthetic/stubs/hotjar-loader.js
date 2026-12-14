// Offline stand-in for static.hotjar.com/c/hotjar-<site id>.js, served by the
// capture harness. Loads the tracking code from script.hotjar.com, as the
// real loader does. No real traffic leaves.
(function () {
  if (!window._hjSettings) return;
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://script.hotjar.com/modules.js';
  document.head.appendChild(s);
})();
