// 모임장부 API 호출. 서버는 app/backend (FastAPI)이고, 규칙과 응답 모양은 서버가 정한다.
// 같은 주소(Nginx 뒤)에서 /api/... 로 부른다. 로그인은 HttpOnly 쿠키로 유지된다.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function call(method, path, body) {
  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, '서버에 연결하지 못했습니다');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data.detail || '처리하지 못했습니다');
  return data;
}

export const api = {
  login: (loginId, password) => call('POST', '/login', { loginId, password }),
  logout: () => call('POST', '/logout'),
  me: () => call('GET', '/me'),

  // 총무: 회비 현황
  getDashboard: () => call('GET', '/dashboard'),
  markPaid: (userId) => call('POST', `/members/${encodeURIComponent(userId)}/pay`),

  // 총무: 입금 대조
  syncDeposits: () => call('POST', '/deposits/sync'),
  getReconcile: () => call('GET', '/reconcile'),
  confirmDeposit: (depositId, userId) => call('POST', `/deposits/${encodeURIComponent(depositId)}/confirm`, { userId: userId ? Number(userId) : null }),
  ignoreDeposit: (depositId) => call('POST', `/deposits/${encodeURIComponent(depositId)}/ignore`),
  rotateKey: () => call('POST', '/bank/rotate-key'),

  // 장부
  getLedger: () => call('GET', '/ledger'),
  addExpense: (form) => call('POST', '/expenses', form),
  cancelExpense: (id) => call('POST', `/expenses/${encodeURIComponent(id)}/cancel`),

  // 회원
  getMyPage: () => call('GET', '/my'),
};
