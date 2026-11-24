// 총무: 지출 기록하기
import { api } from '../api.js';
import { boot, go, run, today } from '../app.js';

const app = document.getElementById('app');
const CATEGORIES = ['행사', '운영', '홍보', '기타'];

function render() {
  app.innerHTML = `
    <div>
      <h1>지출 기록하기</h1>
      <p class="muted" style="margin-top: 4px">기록하면 바로 회원 전체에게 공개됩니다. 잘못 기록했으면 장부에서 취소합니다</p>
    </div>
    <form class="card form" id="exp-form" novalidate>
      <div class="field">
        <label for="exp-date">날짜</label>
        <input id="exp-date" name="date" type="date" max="${today()}" value="${today()}">
      </div>
      <div class="field">
        <label for="exp-title">내용</label>
        <input id="exp-title" name="title" type="text" placeholder="가을 정기 산행 버스">
      </div>
      <div class="field">
        <label for="exp-category">분류</label>
        <select id="exp-category" name="category">${CATEGORIES.map((c) => `<option>${c}</option>`).join('')}</select>
      </div>
      <div class="field">
        <label for="exp-amount">금액 (원)</label>
        <input id="exp-amount" name="amount" type="number" min="1" step="100" placeholder="80000">
        <span class="hint">잔액보다 큰 금액은 기록할 수 없습니다</span>
      </div>
      <div class="field">
        <label for="exp-memo">메모</label>
        <textarea id="exp-memo" name="memo" rows="3" placeholder="25인승 왕복"></textarea>
      </div>
      <div class="actions">
        <button class="btn primary" type="submit">기록하기</button>
        <a class="btn" href="ledger.html">취소</a>
      </div>
    </form>`;
  const form = document.getElementById('exp-form');
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    run(form.querySelector('button'), async () => {
      await api.addExpense(Object.fromEntries(new FormData(form)));
      go('ledger.html', '지출을 기록했습니다');
    });
  });
}

boot('ledger', ['treasurer']).then((me) => me && render());
