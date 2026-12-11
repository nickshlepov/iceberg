// Session cookie used by the site's forms.
(function () {
  if (!/(?:^|; )PHPSESSID=/.test(document.cookie)) {
    var id = '';
    for (var i = 0; i < 26; i++) id += 'abcdefghijklmnopqrstuvwxyz0123456789'[Math.floor(Math.random() * 36)];
    document.cookie = 'PHPSESSID=' + id + '; path=/; SameSite=Lax';
  }
})();
