// 총무: 회비 현황
import { api } from '../api.js';
import { boot, esc, won, fmtDay, fmtTime, ago, daysLeft, run } from '../app.js';

const app = document.getElementById('app');
const METHOD = { auto: '자동 대조', manual: '총무 수동 확인', confirmed: '총무가 입금 확정' };

function bankCard(bank) {
  const state = bank.status === 'ok'
    ? `마지막 조회 ${ago(bank.lastSyncAt)} · ${esc(bank.bank)}`
    : `은행 응답 없음 · 마지막 성공 ${ago(bank.lastSyncAt)}`;
  return `<div class="card">
    <h2>입금 대조</h2>
    <p class="muted">${state}</p>
    <p style="margin: 8px 0 12px">${bank.reviewCount ? `확인이 필요한 입금 ${bank.reviewCount}건` : '확인이 필요한 입금 없음'}</p>
    <a href="reconcile.html"><strong>대조 내역 보기</strong></a>
  </div>`;
}

async function render() {
  const d = await api.getDashboard();
  const pct = Math.round((d.paidCount / d.total) * 100);
  app.innerHTML = `
    <div>
      <h1>${esc(d.dues.title)}</h1>
      <p class="muted" style="margin-top: 4px">1인 ${won(d.dues.amount)} · 마감 ${fmtDay(d.dues.dueDate)} (${daysLeft(d.dues.dueDate)}) · ${esc(d.bank.bank)} 입금 내역과 자동 대조</p>
    </div>

    <section class="stats">
      <div class="card stat"><div class="label">납부 인원</div><div class="value">${d.paidCount} / ${d.total}명</div>
        <div class="bar"><div style="width: ${pct}%"></div></div></div>
      <div class="card stat"><div class="label">모인 금액</div><div class="value">${won(d.collected)}</div>
        <div class="muted small">목표 ${won(d.goal)}</div></div>
      <div class="card stat"><div class="label">지출</div><div class="value">${won(d.spent)}</div>
        <div class="muted small">${d.expenseCount}건</div></div>
      <div class="card stat"><div class="label">잔액</div><div class="value">${won(d.balance)}</div>
        <div class="muted small">회원 전체에게 공개 중</div></div>
    </section>

    <section class="split">
      <div class="card main">
        <h2>납부 현황</h2>
        <div class="table-wrap"><table>
          <thead><tr><th>이름</th><th>학번</th><th>확인 방법</th><th>상태</th><th></th></tr></thead>
          <tbody>
          ${d.members.map((m) => `<tr>
            <td>${esc(m.name)}</td>
            <td class="muted">${esc(m.studentId)}</td>
            <td class="muted">${m.paid ? `${fmtTime(m.at)} ${METHOD[m.method]}` : '입금 내역 없음'}</td>
            <td><span class="badge ${m.paid ? 'paid' : 'unpaid'}">${m.paid ? '납부' : '미납'}</span></td>
            <td class="num">${m.paid ? '' : `<button class="btn small" type="button" data-act="pay" data-id="${m.userId}">수동 납부 처리</button>`}</td>
          </tr>`).join('')}
          </tbody>
        </table></div>
      </div>
      <div class="side">
        ${bankCard(d.bank)}
        <div class="card">
          <h2>최근 지출</h2>
          ${d.recentExpenses.length ? d.recentExpenses.map((e) => `<div class="row"><span>${esc(e.title)}</span><strong>${won(e.amount)}</strong></div>`).join('') : '<p class="muted">아직 지출이 없습니다</p>'}
          <a href="ledger.html" style="display: inline-block; margin-top: 8px"><strong>장부 전체 보기</strong></a>
        </div>
      </div>
    </section>`;
}

app.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act="pay"]');
  if (!b) return;
  run(b, async () => {
    await api.markPaid(b.dataset.id);
    await render();
  });
});

boot('index', ['treasurer']).then((me) => me && run(null, render));
