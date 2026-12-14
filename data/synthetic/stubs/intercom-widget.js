// Offline stand-in for widget.intercom.io/widget/<app id>, served by the
// capture harness. Mimics the observable behaviour only: sets the three
// first-party intercom-* cookies for the app and sends one request to
// api-iam.intercom.io. Shows no Messenger. No real traffic leaves.
(function () {
  var s = window.intercomSettings;
  if (!s || !s.app_id) return;
  var app = s.app_id;
  function id() {
    var v = '';
    for (var i = 0; i < 32; i++) v += '0123456789abcdef'[Math.floor(Math.random() * 16)];
    return v;
  }
  function set(name, days) {
    if (new RegExp('(?:^|; )' + name + '=').test(document.cookie)) return;
    document.cookie = name + '=' + id() + '; path=/; max-age=' + days * 86400 + '; SameSite=Lax';
  }
  set('intercom-id-' + app, 270);
  set('intercom-session-' + app, 7);
  set('intercom-device-id-' + app, 270);
  window.Intercom = function (command) {
    if (command === 'shutdown') {
      document.cookie = 'intercom-session-' + app + '=; path=/; max-age=0';
    }
  };
  var img = new Image();
  img.src = 'https://api-iam.intercom.io/messenger/web/ping?app_id=' + app;
})();
