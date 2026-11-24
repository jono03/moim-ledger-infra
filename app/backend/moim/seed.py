"""가짜 데이터 넣기. 실제 개인정보는 쓰지 않는다.

사용: python -m moim.seed [--reset]
비밀번호는 환경 변수 MOIM_SEED_PASSWORD로 받는다(모든 시험 계정 공통).
은행 쪽 입금 내역은 가짜 은행이 따로 갖고 있고, 앱은 처음 조회할 때 가져와 대조한다.
"""

import os
import sys
from datetime import date, timedelta

import bcrypt

from .db import init_schema, pool, tx

NAMES = ["오세린", "이서준", "최유나", "김하늘", "박도윤", "정민재", "한지우", "강예린", "윤지호", "장수아", "임건우", "서다은"]


def main() -> None:
    password = os.environ.get("MOIM_SEED_PASSWORD")
    if not password:
        sys.exit("MOIM_SEED_PASSWORD 환경 변수가 필요합니다")
    bank_key = os.environ.get("MOIM_BANK_INITIAL_KEY")
    if not bank_key:
        sys.exit("MOIM_BANK_INITIAL_KEY 환경 변수가 필요합니다")
    reset = "--reset" in sys.argv

    pool.open()
    init_schema()
    with tx() as conn:
        if reset:
            conn.execute("TRUNCATE changes, expenses, payments, deposits, bank_link, club, users RESTART IDENTITY CASCADE")
        if conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]:
            print("이미 데이터가 있습니다. 처음부터 넣으려면 --reset")
            return

        pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        for i, name in enumerate(NAMES):
            login_id = "chongmu" if i == 0 else "member" if i == 1 else f"user{i}"
            conn.execute(
                "INSERT INTO users (name, student_id, login_id, password_hash, role) VALUES (%s, %s, %s, %s, %s)",
                (name, f"9920 {17 + i * 13:04d}", login_id, pw_hash, "treasurer" if i == 0 else "member"),
            )
        today = date.today()
        conn.execute(
            "INSERT INTO club VALUES (1, '단국 산악부', '2학기 회비', 30000, %s)", (today + timedelta(days=13),)
        )
        conn.execute(
            """INSERT INTO bank_link (id, bank, account, holder, api_key, key_rotated_at)
               VALUES (1, '가람은행', '900-12-345678', '단국 산악부', %s, now() - interval '46 days')""",
            (bank_key,),
        )
        # 정민재(6번)는 은행 입금 없이 총무가 확인한 납부
        conn.execute("INSERT INTO payments (user_id, method, at) VALUES (6, 'manual', now() - interval '20 hours')")
        for d, title, cat, amount, memo in [
            (-9, "가을 정기 산행 버스", "행사", 80000, "25인승 왕복"),
            (-19, "신입 환영회 간식", "행사", 32500, ""),
            (-27, "동아리방 비품", "운영", 28000, ""),
            (-66, "동아리 박람회 현수막", "홍보", 18000, ""),
        ]:
            conn.execute(
                "INSERT INTO expenses (date, title, category, amount, memo, created_by) VALUES (%s, %s, %s, %s, %s, '오세린')",
                (today + timedelta(days=d), title, cat, amount, memo),
            )
        for minutes, text in [
            (60 * 20, "수동 납부 처리: 정민재"),
            (60 * 24 * 9, "지출 기록: 가을 정기 산행 버스 80,000원"),
            (60 * 24 * 10, "회비 청구: 2학기 회비 30,000원"),
        ]:
            conn.execute(
                "INSERT INTO changes (at, who, text) VALUES (now() - make_interval(mins => %s), '오세린', %s)",
                (minutes, text),
            )
    print("가짜 데이터를 넣었습니다")


if __name__ == "__main__":
    main()
