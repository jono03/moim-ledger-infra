// 용량 시험: 한 단계(RATE 요청/초)를 DURATION 동안 일정하게. 읽기 85%(현황 70, 내 납부 15) + 쓰기 15%(1원 지출).
// 실패는 종류별로 센다: LB 연결 끊김(RST), 시간 초과, 5xx, 그 밖. 결과는 --summary-export로 받는다.
import http from 'k6/http';
import { Counter } from 'k6/metrics';

const T = JSON.parse(open('./target.json'));
const RATE = Number(__ENV.RATE || 20);
const rst = new Counter('err_rst'), tmo = new Counter('err_timeout'), e5 = new Counter('err_5xx'), eo = new Counter('err_other');

export const options = {
  insecureSkipTLSVerify: true,
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
  // 판정용이 아니라 읽기·쓰기 p95를 따로 받으려고 건다(k6는 임계값이 걸린 하위 지표만 요약에 넣음)
  thresholds: { 'http_req_duration{kind:read}': ['p(95)<60000'], 'http_req_duration{kind:write}': ['p(95)<60000'] },
  scenarios: {
    load: {
      executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s',
      duration: __ENV.DURATION || '60s', preAllocatedVUs: Math.max(20, RATE), maxVUs: Math.max(100, RATE * 4),
    },
  },
};

const params = (kind) => ({ timeout: '5s', headers: { 'Content-Type': 'application/json' }, tags: { kind } });

export function setup() {
  for (let i = 0; i < 5; i++) {
    const r = http.post(`${T.base}/api/login`, JSON.stringify({ loginId: T.loginId, password: T.password }), params('setup'));
    if (r.status === 200) {
      http.post(`${T.base}/api/deposits/sync`, null, params('setup'));
      return { sid: r.cookies.moim_sid[0].value };
    }
  }
  throw new Error('로그인 실패');
}

function classify(r) {
  if (r.status >= 200 && r.status < 400) return;
  if (r.error_code === 1220) rst.add(1);
  else if (r.error_code === 1050) tmo.add(1);
  else if (r.status >= 500) e5.add(1);
  else eo.add(1);
}

export default function (data) {
  http.cookieJar().set(T.base, 'moim_sid', data.sid);
  const x = Math.random();
  let r;
  if (x < 0.70) r = http.get(`${T.base}/api/dashboard`, params('read'));
  else if (x < 0.85) r = http.get(`${T.base}/api/ledger`, params('read'));
  else {
    const today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
    r = http.post(`${T.base}/api/expenses`, JSON.stringify({ date: today, title: `cap-${__VU}-${__ITER}`, amount: 1, category: '기타' }), params('write'));
  }
  classify(r);
}
