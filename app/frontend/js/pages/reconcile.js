// 총무: 입금 대조
import { api } from '../api.js';
import { boot, esc, won, fmtDay, fmtTime, ago, flash, run, ask } from '../app.js';

const app = document.getElementById('app');

function resultCell(dep) {
  if (dep.status === 'matched') {
    return `<span class="badge paid">${esc(dep.reason)}</span> <span class="muted">${esc(dep.userName)} 납부 처리</span>`;
  }
  if (dep.status === 'ignored') {
    return `<span class="badge skip">회비 아님</span> <span class="muted">${esc(dep.reason)}</span>`;
  }
  // 이름이 비슷한 후보가 없으면 아무도 미리 골라 두지 않는다. 엉뚱한 회원으로 확정하는 실수를 막는다.
  const options = (dep.candidates[0]?.likely ? '' : '<option value="">회원 선택</option>')
    + dep.candidates.map((c) => `<option value="${c.userId}">${esc(c.name)}${c.likely ? ' (이름 비슷)' : ''}</option>`).join('');
  return `<div class="inline">
    <span class="badge check">확인 필요</span>
    ${dep.candidates.length
      ? `<select aria-label="납부 처리할 회원" data-for="${dep.id}">${options}</select>
         <button class="btn small primary" type="button" data-act="confirm" data-id="${dep.id}">이 회원으로 확정</button>`
      : '<span class="muted">이 금액의 미납 회원 없음</span>'}
    <button class="btn small" type="button" data-act="ignore" data-id="${dep.id}">회비 아님</button>
  </div>
  <div class="muted small">${esc(dep.reason)}</div>`;
}

async function render() {
  const d = await api.getReconcile();
  const ok = d.bank.status === 'ok';
  app.innerHTML = `
    <div class="page-head">
      <div>
        <h1>입금 대조</h1>
        <p class="muted" style="margin-top: 4px">은행 입금 내역을 주기적으로 가져와 회비 청구와 맞춥니다</p>
      </div>
      <button class="btn" type="button" data-act="sync">지금 다시 조회</button>
    </div>

    <section class="stats">
      <div class="card stat"><div class="label">마지막 조회 성공</div><div class="value">${ago(d.bank.lastSyncAt)}</div></div>
      <div class="card stat"><div class="label">자동 대조</div><div class="value">${d.autoCount}건</div></div>
      <div class="card stat"><div class="label">확인 필요</div><div class="value">${d.reviewCount}건</div></div>
      <div class="card stat"><div class="label">은행 연결</div><div class="value">${ok ? '정상' : '응답 없음'}</div></div>
    </section>

    <section class="split">
      <div class="card main">
        <h2>입금 내역</h2>
        <div class="table-wrap"><table>
          <thead><tr><th>입금 일시</th><th>입금자명</th><th class="num">금액</th><th>대조 결과</th></tr></thead>
          <tbody>
          ${d.deposits.length === 0 ? '<tr><td colspan="4" class="empty">가져온 입금 내역이 없습니다</td></tr>' : d.deposits.map((dep) => `
            <tr${dep.status === 'review' ? ' class="attention"' : ''}>
              <td class="muted">${fmtTime(dep.at)}</td>
              <td>${esc(dep.name)}</td>
              <td class="num">${won(dep.amount)}</td>
              <td>${resultCell(dep)}</td>
            </tr>`).join('')}
          </tbody>
        </table></div>
      </div>

      <div class="side">
        <div class="card">
          <h2>연결된 계좌</h2>
          <div class="kv"><span>은행</span><span>${esc(d.bank.bank)}</span></div>
          <div class="kv"><span>계좌</span><span>${esc(d.bank.account)}</span></div>
          <div class="kv"><span>권한</span><span>입금 내역 조회 전용</span></div>
          <div class="kv"><span>연결 키 교체일</span><span>${fmtDay(d.bank.keyRotatedAt.slice(0, 10))}</span></div>
          <p class="muted small" style="margin: 12px 0">이 서비스는 계좌에서 돈을 꺼낼 수 없습니다</p>
          <button class="btn block" type="button" data-act="rotate">연결 키 교체</button>
        </div>
      </div>
    </section>`;
}

app.addEventListener('click', (e) => {
  const b = e.target.closest('[data-act]');
  if (!b) return;
  const { act, id } = b.dataset;
  run(b, async () => {
    if (act === 'sync') {
      b.textContent = '조회 중';
      let r;
      try {
        r = await api.syncDeposits();
      } finally {
        await render();
      }
      flash(r.imported ? `새 입금 ${r.imported}건: 자동 대조 ${r.matched}, 확인 필요 ${r.review}, 회비 아님 ${r.ignored}` : '새로 들어온 입금이 없습니다');
      return;
    }
    if (act === 'confirm') {
      await api.confirmDeposit(id, app.querySelector(`select[data-for="${id}"]`).value);
    } else if (act === 'ignore') {
      await api.ignoreDeposit(id);
    } else if (act === 'rotate') {
      if (!(await ask('연결 키를 교체할까요? 이전 키는 바로 쓸 수 없게 됩니다', '교체'))) return;
      await api.rotateKey();
      await render();
      flash('연결 키를 교체했습니다');
      return;
    }
    await render();
  });
});

boot('reconcile', ['treasurer']).then((me) => me && run(null, render));
