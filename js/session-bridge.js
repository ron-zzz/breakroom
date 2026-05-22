(function () {
  function getCookie(n) {
    var m = document.cookie.match(new RegExp('(^| )' + n + '=([^;]+)'));
    return m ? m[2] : null;
  }
  if (localStorage.getItem('no_remember') === '1' && !getCookie('br_session')) {
    ['user_id', 'user_name', 'user_email', 'user_role', 'user_picture', 'user_billiard_class']
      .forEach(function (k) { localStorage.removeItem(k); });
    localStorage.removeItem('no_remember');
  }
})();
