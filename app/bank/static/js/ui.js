// 가짜 은행 화면에서 쓰는 화면 도구. 모임장부 화면의 app.js에서 필요한 것만 가져왔다.

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));

export const won = (n) => Number(n).toLocaleString('ko-KR') + '원';

// 화면 위쪽 알림. kind가 'error'면 오류 모양으로 보인다.
export function flash(text, kind = '') {
  const el = document.getElementById('msg');
  if (!el) return;
  el.className = 'msg' + (kind ? ' ' + kind : '');
  el.textContent = text;
  if (text) el.scrollIntoView({ block: 'nearest' });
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
    flash(err.message || '처리하지 못했습니다', 'error');
  } finally {
    if (button && button.isConnected) button.disabled = false;
  }
}
