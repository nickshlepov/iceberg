// Security token for the site's forms.
(function () {
  if (!/(?:^|; )csrftoken=/.test(document.cookie)) {
    var t = '';
    for (var i = 0; i < 32; i++) t += '0123456789abcdef'[Math.floor(Math.random() * 16)];
    document.cookie = 'csrftoken=' + t + '; path=/; max-age=31449600; SameSite=Lax';
  }
})();
