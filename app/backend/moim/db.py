"""PostgreSQL 연결 풀. 요청마다 연결을 새로 맺지 않는다(4주차 연결 풀링)."""

from contextlib import contextmanager
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

pool = ConnectionPool(
    config.DATABASE_URL,
    min_size=2,
    max_size=10,
    timeout=5,
    kwargs={"row_factory": dict_row},
    # DB가 재시작되면 풀에 끊긴 연결이 남는다. 내주기 전에 살아 있는지 보고, 죽었으면 새로 맺는다
    check=ConnectionPool.check_connection,
    open=False,
)


@contextmanager
def tx():
    """트랜잭션 하나. 블록이 끝나면 커밋, 예외가 나면 롤백."""
    with pool.connection() as conn:
        with conn.transaction():
            yield conn


def init_schema() -> None:
    sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    with tx() as conn:
        conn.execute(sql)
