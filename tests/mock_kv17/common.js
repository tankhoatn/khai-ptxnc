// Trang giả lập tối giản để kiểm thử robot; không phải giao diện thật của PTVTXNC.
function daDangNhap() { return localStorage.getItem('dn') === '1'; }
function veDangNhap() {
  document.body.innerHTML = '<h1>Đăng nhập</h1><form id="f"><input name="username" type="text">' +
    '<input type="password" name="password"><button type="submit">Đăng nhập</button><div class="text-danger" id="e"></div></form>';
  document.getElementById('f').onsubmit = (ev) => {
    ev.preventDefault();
    if (document.querySelector('[name=password]').value === 'dung') { localStorage.setItem('dn', '1'); location.href = '/tra-cuu-to-khai/'; }
    else document.getElementById('e').textContent = 'Sai mật khẩu';
  };
}
function dsToKhai() { return JSON.parse(localStorage.getItem('tk') || '[]'); }
