// S1(DB 주 서버 장애) 측정용 부하. 읽기(현황)와 쓰기(1원 지출 기록)를 일정한 속도로 계속 보낸다.
// 요청마다 결과를 한 줄씩 남겨, 끝난 뒤 언제부터 언제까지 실패했는지와 응답받은 쓰기가 DB에 다 있는지 맞춰 본다.
// 사용: k6 run -q -e RUN=before1 -e DURATION=6m s1.js 2> s1-before1.log
import http from 'k6/http';

const T = JSON.parse(open('./target.json'));
const RUN = __ENV.RUN || 'run';

export const options = {
  insecureSkipTLSVerify: true, // 사설 인증서
  noConnectionReuse: __ENV.NO_REUSE === '1',
  scenarios: {
    read: {
      executor: 'constant-arrival-rate', exec: 'read',
      rate: Number(__ENV.READ_RPS || 10), timeUnit: '1s',
      duration: __ENV.DURATION || '6m', preAllocatedVUs: 20, maxVUs: 60,
    },
    write: {
      executor: 'constant-arrival-rate', exec: 'write',
      rate: Number(__ENV.WRITE_RPS || 2), timeUnit: '1s',
      duration: __ENV.DURATION || '6m', preAllocatedVUs: 10, maxVUs: 40,
    },
  },
};

const params = { timeout: '5s', headers: { 'Content-Type': 'application/json' } };

// 로그인은 시작할 때 한 번만 한다. VU마다 로그인하면 비밀번호 확인(bcrypt)이 몰려 측정이 흐려진다
export function setup() {
  // 앞 시험의 되돌리기(DB 전환 등) 직후에는 첫 요청이 시간 초과될 수 있어 몇 번 다시 시도한다
  let r;
  for (let i = 0; i < 5; i++) {
    r = http.post(`${T.base}/api/login`, JSON.stringify({ loginId: T.loginId, password: T.password }), params);
    if (r.status === 200) break;
    console.log(`LOGIN 재시도 ${i + 1}: ${r.status}`);
  }
  if (r.status !== 200) throw new Error(`로그인 실패 ${r.status}`);
  // 초기화 직후에는 은행 입금이 아직 장부에 없어 잔액이 0이다. 먼저 조회해 둬야 1원 지출이 '잔액 초과'로 막히지 않는다
  for (let i = 0; i < 5; i++) {
    const s = http.post(`${T.base}/api/deposits/sync`, null, params);
    console.log(`SYNC ${s.status} ${s.body}`);
    if (s.status === 200) break;
  }
  return { sid: r.cookies.moim_sid[0].value };
}

function useSession(data) {
  http.cookieJar().set(T.base, 'moim_sid', data.sid);
}

function record(kind, r) {
  console.log(`R ${Date.now()} ${kind} ${r.status} ${Math.round(r.timings.duration)} ${r.error_code || 0} ${r.proto || "-"}`);
  if (r.status === 0) console.log(`E ${r.error}`);
}

export function read(data) {
  useSession(data);
  const r = http.get(`${T.base}/api/dashboard`, params);
  record('read', r);
}

export function write(data) {
  useSession(data);
  const title = `${RUN}-${__VU}-${__ITER}`;
  const today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10); // KST
  const r = http.post(`${T.base}/api/expenses`, JSON.stringify({ date: today, title, amount: 1, category: '기타' }), params);
  record('write', r);
  if (r.status === 200) console.log(`ACK ${title}`);
}
