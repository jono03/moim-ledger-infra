import { api } from '../api.js';
import { flash, run } from '../app.js';

const home = (role) => (role === 'treasurer' ? 'index.html' : 'member.html');

// 이미 로그인돼 있으면 바로 자기 화면으로 보낸다.
api.me().then((me) => location.replace(home(me.role))).catch(() => {});

const form = document.getElementById('login-form');
form.addEventListener('submit', (e) => {
  e.preventDefault();
  run(form.querySelector('button'), async () => {
    const me = await api.login(form.loginId.value, form.password.value);
    location.href = home(me.role);
  });
});

if (new URLSearchParams(location.search).has('expired')) flash('다시 로그인해 주세요', 'error');

document.getElementById('bank-link').href = (window.MOIM_CONFIG || {}).bankUrl || '#';
