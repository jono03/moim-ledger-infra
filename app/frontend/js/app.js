// 모든 화면이 같이 쓰는 것: 로그인 확인, 상단 메뉴, 표시 형식, 알림 메시지.
import { api } from './api.js';

const FLASH = 'moim-flash';

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));
export const won = (n) => Number(n).toLocaleString('ko-KR') + '원';

// '2026-11-08' → '11월 8일'
export function fmtDay(day) {
  const [, m, d] = day.split('-').map(Number);
  return `${m}월 ${d}일`;
}
// ISO 시각 → '11월 17일 09:15'
export function fmtTime(iso) {
  const t = new Date(iso);
  const p = (n) => String(n).padStart(2, '0');
  return `${t.getMonth() + 1}월 ${t.getDate()}일 ${p(t.getHours())}:${p(t.getMinutes())}`;
}
export function ago(iso) {
  const min = Math.floor((Date.now() - new Date(iso).getTime()) / 60_000);
  if (min < 1) return '방금';
  if (min < 60) return `${min}분 전`;
  if (min < 60 * 24) return `${Math.floor(min / 60)}시간 전`;
  return `${Math.floor(min / (60 * 24))}일 전`;
}
export function daysLeft(day) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const [y, m, d] = day.split('-').map(Number);
  const diff = Math.round((new Date(y, m - 1, d) - today) / 86_400_000);
  if (diff > 0) return `${diff}일 남음`;
  if (diff === 0) return '오늘 마감';
  return `${-diff}일 지남`;
}
export function today() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

// 화면 위쪽 알림. kind가 'error'면 오류 모양으로 보인다.
export function flash(text, kind = '') {
  const el = document.getElementById('msg');
  if (!el) return;
  el.className = 'msg' + (kind ? ' ' + kind : '');
  el.textContent = text;
  if (text) el.scrollIntoView({ block: 'nearest' });
}
// 다른 화면으로 넘어간 뒤에 보여 줄 알림을 남긴다.
export function go(url, text) {
  if (text) sessionStorage.setItem(FLASH, text);
  location.href = url;
}

const BRAND = `<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M9 9h6"/><path d="M9 13h6"/></svg>`;

function renderTopbar(me, page) {
  const links = me.role === 'treasurer'
    ? [['index', '회비 현황'], ['reconcile', '입금 대조'], ['ledger', '지출 장부'], ['member', '내 회비']]
    : [['member', '내 회비'], ['ledger', '장부']];
  const role = me.role === 'treasurer' ? '총무' : '회원';
  document.getElementById('topbar').innerHTML = `
    <div class="brand">${BRAND}<strong>모임장부</strong>
      <span class="muted small">${esc(me.club)} · ${esc(me.name)} (${role})</span></div>
    <nav class="nav" aria-label="주 메뉴">
      ${links.map(([p, label]) => `<a href="${p}.html"${p === page ? ' class="active" aria-current="page"' : ''}>${label}</a>`).join('')}
      <button type="button" id="logout">로그아웃</button>
    </nav>`;
  document.getElementById('logout').addEventListener('click', async () => {
    await api.logout();
    location.href = 'login.html';
  });
}

// 화면을 열 때 가장 먼저 부른다. 로그인이 안 됐거나 권한이 없으면 다른 화면으로 보낸다.
export async function boot(page, roles) {
  let me;
  try {
    me = await api.me();
  } catch {
    location.replace('login.html');
    return null;
  }
  if (roles && !roles.includes(me.role)) {
    location.replace(me.role === 'treasurer' ? 'index.html' : 'member.html');
    return null;
  }
  renderTopbar(me, page);
  const pending = sessionStorage.getItem(FLASH);
  if (pending) {
    sessionStorage.removeItem(FLASH);
    flash(pending);
  }
  return me;
}

// 되돌리기 어려운 동작 전에 묻는 확인 창. 브라우저 기본 confirm()은 환경에 따라 표시되지 않아 직접 그린다.
// 확인을 누르면 true, 취소·Esc·바깥 닫기는 false.
export function ask(message, okLabel = '확인') {
  return new Promise((resolve) => {
    let d = document.getElementById('ask-dialog');
    if (!d) {
      d = document.createElement('dialog');
      d.id = 'ask-dialog';
      d.className = 'ask';
      document.body.append(d);
    }
    d.innerHTML = `<p>${esc(message)}</p>
      <div class="actions">
        <button class="btn" type="button" value="cancel">취소</button>
        <button class="btn primary" type="button" value="ok">${esc(okLabel)}</button>
      </div>`;
    d.returnValue = '';
    d.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => d.close(b.value)));
    d.addEventListener('close', () => resolve(d.returnValue === 'ok'), { once: true });
    d.showModal();
    d.querySelector('[value="cancel"]').focus();
  });
}

// 버튼 동작을 감싼다: 누르는 동안 비활성화하고, 실패하면 오류를 보여 준다.
export async function run(button, fn) {
  if (button) button.disabled = true;
  try {
    // 버튼을 눌렀을 때만 이전 알림을 지운다. 화면을 처음 그릴 때는 넘어온 알림을 남겨 둔다.
    if (button) flash('');
    await fn();
  } catch (err) {
    if (err.status === 401) { location.replace('login.html'); return; }
    flash(err.message || '처리하지 못했습니다', 'error');
  } finally {
    if (button && button.isConnected) button.disabled = false;
  }
}
