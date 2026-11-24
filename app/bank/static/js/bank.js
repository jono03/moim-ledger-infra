// 가짜 은행 시연 화면: 입금을 만들고, 은행 쪽 장애를 흉내 낸다.
import { esc, won, flash, run } from './ui.js';

const app = document.getElementById('app');
const STATE = { ok: '정상', slow: '응답 느림 (3초 지연)', down: '응답 중단' };

document.getElementById('app-link').href = (window.BANK_CONFIG || {}).appUrl || '#';

async function call(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || '처리하지 못했습니다');
    err.status = res.status;
    throw err;
  }
  return data;
}

// 오늘 입금은 시각만, 그 전은 날짜만 보여 줘서 한 줄에 들어가게 한다.
function shortTime(iso) {
  const t = new Date(iso);
  const p = (n) => String(n).padStart(2, '0');
  if (t.toDateString() === new Date().toDateString()) return `${p(t.getHours())}:${p(t.getMinutes())}`;
  return `${t.getMonth() + 1}/${t.getDate()}`;
}

async function render() {
  const d = await call('GET', 'sim/status');
  app.innerHTML = `
    <section class="split">
      <div class="main" style="display: flex; flex-direction: column; gap: 24px">
        <form class="card form" id="sim-form" novalidate>
          <div class="field">
            <label for="sim-account">받는 계좌</label>
            <select id="sim-account">${d.accounts.map((a) => `<option>${esc(a.account)} (${esc(a.holder)})</option>`).join('')}</select>
          </div>
          <div class="field">
            <label for="sim-name">입금자명</label>
            <input id="sim-name" name="name" type="text" placeholder="이서준" autocomplete="off">
            <span class="hint">회원 이름과 다르게 적으면 모임장부에서 "확인 필요"로 잡힙니다</span>
          </div>
          <div class="field">
            <label for="sim-amount">금액 (원)</label>
            <input id="sim-amount" name="amount" type="number" min="1" step="1000" placeholder="30000">
            <span class="hint">회비 금액과 다르면 "회비 아님"으로 제외됩니다</span>
          </div>
          <div class="actions">
            <button class="btn primary" type="submit">입금 발생</button>
          </div>
        </form>

        <form class="card form" id="batch-form" novalidate>
          <div class="field">
            <label for="batch-names">여러 명 한 번에 입금</label>
            <textarea id="batch-names" name="names" rows="3" placeholder="이서준&#10;최유나"></textarea>
            <span class="hint">한 줄에 한 명. 금액은 위 칸의 값을 씁니다</span>
          </div>
          <div class="actions"><button class="btn" type="submit">여러 명 입금</button></div>
        </form>

        <div class="card">
          <h2>서버 상태</h2>
          <p style="margin-bottom: 12px">지금: <strong id="state-now">${STATE[d.state]}</strong></p>
          <div class="actions">
            <button class="btn small" type="button" data-act="state" data-state="ok">정상</button>
            <button class="btn small" type="button" data-act="state" data-state="slow">응답 느리게</button>
            <button class="btn small" type="button" data-act="state" data-state="down">응답 중단</button>
          </div>
        </div>
      </div>

      <div class="side">
        <div class="card">
          <h2>최근 입금</h2>
          ${d.tx.length ? d.tx.map((t) => `<div class="row"><span>${esc(t.name)} <span class="muted small">${shortTime(t.at)}</span></span><strong>${won(t.amount)}</strong></div>`).join('') : '<p class="muted">입금이 없습니다</p>'}
        </div>
      </div>
    </section>`;
}

app.addEventListener('submit', (e) => {
  e.preventDefault();
  const amount = document.getElementById('sim-amount').value;
  if (e.target.id === 'sim-form') {
    const name = document.getElementById('sim-name').value;
    run(e.target.querySelector('button'), async () => {
      await call('POST', 'sim/deposit', { name, amount });
      await render();
      flash(`${name.trim()} ${won(amount)} 입금을 만들었습니다`);
    });
  } else if (e.target.id === 'batch-form') {
    const names = document.getElementById('batch-names').value.split('\n');
    run(e.target.querySelector('button'), async () => {
      const r = await call('POST', 'sim/deposits', { names, amount });
      await render();
      flash(`${r.count}건의 입금을 만들었습니다`);
    });
  }
});

app.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act="state"]');
  if (!b) return;
  run(b, async () => {
    await call('POST', 'sim/state', { state: b.dataset.state });
    await render();
  });
});

run(null, render);
