"""은행 입금을 회비와 맞추는 규칙. 프론트 가짜 API(api.js)와 같은 규칙이다.

1) 금액이 회비와 다르면 회비가 아니다.
2) 미납 회원 중 이름이 정확히 같은 사람이 한 명이면 자동 납부 처리.
3) 그 외(이름 불일치, 이미 납부, 같은 이름 여러 명)는 총무 확인으로 넘긴다.
"""

import httpx

from . import config
from .db import tx


class BankUnavailable(Exception):
    pass


def classify(conn, name: str, amount: int, dues_amount: int) -> tuple[str, str, int | None]:
    if amount != dues_amount:
        return "ignored", "회비 금액과 다름", None
    rows = conn.execute(
        """SELECT u.id, (p.user_id IS NOT NULL) AS paid
           FROM users u LEFT JOIN payments p ON p.user_id = u.id
           WHERE u.name = %s""",
        (name.strip(),),
    ).fetchall()
    unpaid = [r["id"] for r in rows if not r["paid"]]
    if len(unpaid) == 1:
        return "matched", "자동 대조", unpaid[0]
    if len(unpaid) > 1:
        return "review", "같은 이름의 회원이 여러 명", None
    if rows:
        return "review", "이미 납부한 회원의 입금", None
    return "review", "입금자명이 회원 이름과 다름", None


def pull() -> dict:
    """은행에서 새 입금을 가져와 대조한다. 결과 건수를 돌려준다."""
    with tx() as conn:
        link = conn.execute("SELECT * FROM bank_link WHERE id = 1 FOR UPDATE").fetchone()
        conn.execute("UPDATE bank_link SET last_attempt_at = now() WHERE id = 1")

    try:
        r = httpx.get(
            f"{config.BANK_URL}/v1/accounts/{link['account']}/transactions",
            params={"after": link["last_seq"]},
            headers={"X-API-Key": link["api_key"]},
            timeout=config.BANK_TIMEOUT,
        )
        r.raise_for_status()
        items = r.json()["transactions"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        with tx() as conn:
            conn.execute("UPDATE bank_link SET status = 'fail' WHERE id = 1")
        raise BankUnavailable(str(e)) from e

    result = {"imported": 0, "matched": 0, "review": 0, "ignored": 0}
    with tx() as conn:
        dues_amount = conn.execute("SELECT amount FROM club WHERE id = 1").fetchone()["amount"]
        last_seq = link["last_seq"]
        for t in items:
            last_seq = max(last_seq, t["seq"])
            status, reason, user_id = classify(conn, t["name"], t["amount"], dues_amount)
            row = conn.execute(
                """INSERT INTO deposits (tx_id, at, name, amount, status, reason, user_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (tx_id) DO NOTHING RETURNING id""",
                (t["id"], t["at"], t["name"], t["amount"], status, reason, user_id),
            ).fetchone()
            if row is None:
                continue  # 이미 가져온 입금
            if status == "matched":
                conn.execute(
                    """INSERT INTO payments (user_id, method, deposit_id, at)
                       VALUES (%s, 'auto', %s, %s) ON CONFLICT DO NOTHING""",
                    (user_id, row["id"], t["at"]),
                )
            result["imported"] += 1
            result[status] += 1
        conn.execute(
            "UPDATE bank_link SET status = 'ok', last_sync_at = now(), last_seq = %s WHERE id = 1",
            (last_seq,),
        )
    return result


def rotate_key() -> None:
    """은행에 새 연결 키를 요청하고, 받은 키로 바꾼다. 이전 키는 은행에서 바로 무효가 된다."""
    with tx() as conn:
        link = conn.execute("SELECT * FROM bank_link WHERE id = 1 FOR UPDATE").fetchone()
        try:
            r = httpx.post(
                f"{config.BANK_URL}/v1/keys/rotate",
                headers={"X-API-Key": link["api_key"]},
                timeout=config.BANK_TIMEOUT,
            )
            r.raise_for_status()
            new_key = r.json()["key"]
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise BankUnavailable(str(e)) from e
        conn.execute(
            "UPDATE bank_link SET api_key = %s, key_rotated_at = now() WHERE id = 1",
            (new_key,),
        )
