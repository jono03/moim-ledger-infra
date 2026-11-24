// 지출 장부. 총무는 기록·수정·취소를 하고, 회원은 보기만 한다.
import { api } from '../api.js';
import { boot, esc, won, fmtDay, fmtTime, run, ask } from '../app.js';

const app = document.getElementById('app');

async function render() {
  const d = await api.getLedger();
  const edit = d.canEdit;
  app.innerHTML = `
    <div class="page-head">
      <div>
        <div class="inline">
          <h1>지출 장부</h1>
          <span class="badge paid">회원 ${d.memberCount}명에게 공개 중</span>
        </div>
        <p class="muted" style="margin-top: 4px">회비가 어디에 쓰였는지 회원 누구나 볼 수 있습니다</p>
      </div>
      ${edit ? '<a class="btn primary" href="expense.html">지출 기록하기</a>' : ''}
    </div>

    <section class="stats">
      <div class="card stat"><div class="label">들어온 돈</div><div class="value">${won(d.income)}</div></div>
      <div class="card stat"><div class="label">쓴 돈</div><div class="value">${won(d.spent)}</div></div>
      <div class="card stat"><div class="label">잔액</div><div class="value">${won(d.balance)}</div></div>
    </section>

    <section class="split">
      <div class="card main">
        <h2>지출 내역</h2>
        <div class="table-wrap"><table>
          <thead><tr><th>날짜</th><th>내용</th><th>분류</th><th class="num">금액</th><th>${edit ? '' : '기록'}</th></tr></thead>
          <tbody>
          ${d.expenses.length === 0 ? '<tr><td colspan="5" class="empty">아직 지출이 없습니다</td></tr>' : d.expenses.map((e) => `
            <tr${e.canceled ? ' class="canceled"' : ''}>
              <td class="muted">${fmtDay(e.date)}</td>
              <td>${esc(e.title)}${e.memo ? `<div class="muted small">${esc(e.memo)}</div>` : ''}</td>
              <td class="muted">${esc(e.category)}</td>
              <td class="num">${won(e.amount)}</td>
              <td class="num">${e.canceled ? '<span class="muted small">취소됨</span>'
                : edit ? `<button class="btn small" type="button" data-act="cancel" data-id="${e.id}" data-title="${esc(e.title)}">취소</button>`
                : `<span class="muted small">${esc(e.createdBy)}</span>`}</td>
            </tr>`).join('')}
          </tbody>
        </table></div>
      </div>

      <div class="side">
        <div class="card">
          <h2 style="margin-bottom: 4px">변경 기록</h2>
          <p class="muted small" style="margin-bottom: 12px">납부 처리와 지출 기록은 누가 언제 했는지 남습니다</p>
          ${d.changes.length === 0 ? '<p class="muted">기록이 없습니다</p>' : d.changes.map((c) => `
            <div class="log"><div>${esc(c.text)}</div>
            <div class="muted small">${esc(c.who)} · ${fmtTime(c.at)}</div></div>`).join('')}
        </div>
      </div>
    </section>`;
}

app.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act="cancel"]');
  if (!b) return;
  run(b, async () => {
    if (!(await ask(`"${b.dataset.title}" 지출을 취소할까요? 장부에는 취소된 기록으로 남습니다`, '지출 취소'))) return;
    await api.cancelExpense(b.dataset.id);
    await render();
  });
});

boot('ledger').then((me) => me && run(null, render));
