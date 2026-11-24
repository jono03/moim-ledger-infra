// 회원(총무 포함): 내 회비
import { api } from '../api.js';
import { boot, esc, won, fmtDay, fmtTime, daysLeft, flash, run } from '../app.js';

const app = document.getElementById('app');

function duesCard(d, account) {
  if (d.paid) {
    return `<section class="card">
      <div class="page-head" style="align-items: center">
        <h1 style="font-size: 20px">${esc(d.title)}</h1>
        <span class="badge paid">납부</span>
      </div>
      <div class="amount">${won(d.amount)}</div>
      <p class="muted small">${fmtTime(d.paidAt)} 납부 확인</p>
    </section>`;
  }
  return `<section class="card">
    <div class="page-head" style="align-items: center">
      <h1 style="font-size: 20px">${esc(d.title)}</h1>
      <span class="badge unpaid">미납</span>
    </div>
    <div class="amount">${won(d.amount)}</div>
    <p class="muted small">마감 ${fmtDay(d.dueDate)} · ${daysLeft(d.dueDate)}</p>
    <div class="account">
      <div class="muted small">입금 계좌</div>
      <strong>${esc(account.bank)} ${esc(account.account)}</strong>
      <div class="muted small">예금주 ${esc(account.holder)}</div>
    </div>
    <button class="btn primary block" type="button" data-act="copy" data-text="${esc(account.account)}">계좌번호 복사</button>
    <p class="muted small" style="margin-top: 8px">입금자명을 본인 이름 그대로, 금액을 ${won(d.amount)} 그대로 보내면 자동으로 확인됩니다</p>
  </section>`;
}

async function render() {
  const d = await api.getMyPage();
  app.innerHTML = `
    ${duesCard(d.dues, d.account)}

    <section class="card">
      <div class="page-head" style="align-items: baseline">
        <h2 style="margin: 0">우리 모임 잔액</h2>
        <strong style="font-size: 20px">${won(d.balance)}</strong>
      </div>
      <p class="muted small">${esc(d.dues.title)} · ${d.progress.total}명 중 ${d.progress.paid}명 납부</p>
      <div class="bar"><div style="width: ${Math.round((d.progress.paid / d.progress.total) * 100)}%"></div></div>
    </section>

    <section class="card">
      <h2>회비는 여기에 쓰였어요</h2>
      ${d.recentExpenses.length ? d.recentExpenses.map((e) => `<div class="row"><span>${esc(e.title)}</span><strong>${won(e.amount)}</strong></div>`).join('') : '<p class="muted">아직 지출이 없습니다</p>'}
      <a href="ledger.html" style="display: inline-block; margin-top: 8px"><strong>장부 전체 보기</strong></a>
    </section>`;
}

// 클립보드 API가 막힌 환경(권한 없음, http 등)에서는 예전 방식으로 복사한다.
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const t = document.createElement('textarea');
    t.value = text;
    t.setAttribute('readonly', '');
    t.style.position = 'absolute';
    t.style.left = '-9999px';
    document.body.append(t);
    t.select();
    const ok = document.execCommand('copy');
    t.remove();
    return ok;
  }
}

app.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act="copy"]');
  if (!b) return;
  run(b, async () => {
    if (await copyText(b.dataset.text)) flash('계좌번호를 복사했습니다');
    else flash(`복사하지 못했습니다. 계좌번호는 ${b.dataset.text} 입니다`, 'error');
  });
});

boot('member').then((me) => me && run(null, render));
