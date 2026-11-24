-- 모임장부 DB 스키마. 모임 하나, 회비 청구 하나를 가정한다.

CREATE TABLE IF NOT EXISTS users (
  id            SERIAL PRIMARY KEY,
  name          TEXT NOT NULL,
  student_id    TEXT NOT NULL,
  login_id      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('treasurer', 'member'))
);

CREATE TABLE IF NOT EXISTS club (
  id       INT PRIMARY KEY CHECK (id = 1),
  name     TEXT NOT NULL,
  title    TEXT NOT NULL,
  amount   INT  NOT NULL CHECK (amount > 0),
  due_date DATE NOT NULL
);

-- 은행 연결 정보. 연결 키는 S4에서 유출·교체 대상이 된다.
CREATE TABLE IF NOT EXISTS bank_link (
  id              INT PRIMARY KEY CHECK (id = 1),
  bank            TEXT NOT NULL,
  account         TEXT NOT NULL,
  holder          TEXT NOT NULL,
  api_key         TEXT NOT NULL,
  key_rotated_at  TIMESTAMPTZ NOT NULL,
  status          TEXT NOT NULL DEFAULT 'ok',
  last_sync_at    TIMESTAMPTZ,
  last_attempt_at TIMESTAMPTZ,
  last_seq        BIGINT NOT NULL DEFAULT 0
);

-- 은행에서 가져온 입금. tx_id가 같으면 다시 넣지 않는다.
CREATE TABLE IF NOT EXISTS deposits (
  id      SERIAL PRIMARY KEY,
  tx_id   TEXT NOT NULL UNIQUE,
  at      TIMESTAMPTZ NOT NULL,
  name    TEXT NOT NULL,
  amount  INT  NOT NULL,
  status  TEXT NOT NULL CHECK (status IN ('matched', 'review', 'ignored')),
  reason  TEXT NOT NULL,
  user_id INT REFERENCES users(id)
);

-- 회원당 납부는 한 번. 기본 키로 중복 납부를 DB에서 막는다.
CREATE TABLE IF NOT EXISTS payments (
  user_id    INT PRIMARY KEY REFERENCES users(id),
  method     TEXT NOT NULL CHECK (method IN ('auto', 'manual', 'confirmed')),
  deposit_id INT REFERENCES deposits(id),
  at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS expenses (
  id         SERIAL PRIMARY KEY,
  date       DATE NOT NULL,
  title      TEXT NOT NULL,
  category   TEXT NOT NULL,
  amount     INT  NOT NULL CHECK (amount > 0),
  memo       TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL,
  canceled   BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 누가 언제 무엇을 바꿨는지. 회원 전체에게 공개되는 기록.
CREATE TABLE IF NOT EXISTS changes (
  id   SERIAL PRIMARY KEY,
  at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  who  TEXT NOT NULL,
  text TEXT NOT NULL
);
