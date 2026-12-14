// Offline stand-in for script.hotjar.com/modules.js, served by the capture
// harness. Mimics the observable behaviour only: sets the first-party
// _hjSessionUser_<site id> and _hjSession_<site id> cookies. No real traffic
// leaves.
(function () {
  var settings = window._hjSettings;
  if (!settings || !settings.hjid) return;
  var site = settings.hjid;
  var now = Date.now();
  var uid = Math.random().toString(36).slice(2, 18);
  if (!new RegExp('(?:^|; )_hjSessionUser_' + site + '=').test(document.cookie)) {
    document.cookie = '_hjSessionUser_' + site + '=' + uid + '.' + now +
                      '; path=/; max-age=31536000; SameSite=Lax';
  }
  document.cookie = '_hjSession_' + site + '=' + uid + '.' + now +
                    '; path=/; max-age=1800; SameSite=Lax';
})();
