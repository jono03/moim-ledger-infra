"""로그인 세션과 로그인 실패 제한. 둘 다 Redis에 둬서 앱 서버 여러 대가 공유한다(4주차 Stateless)."""

import secrets

import redis

from . import config


def _connect() -> redis.Redis:
    if not config.REDIS_SENTINELS:
        return redis.Redis.from_url(config.REDIS_URL, decode_responses=True, socket_timeout=2)
    # 주 서버가 바뀌면 연결이 끊기고, 다음 요청에서 Sentinel에게 새 주 서버를 다시 묻는다
    from redis.sentinel import Sentinel

    nodes = [(h.rsplit(":", 1)[0], int(h.rsplit(":", 1)[1])) for h in config.REDIS_SENTINELS]
    sentinel = Sentinel(
        nodes,
        socket_timeout=1,
        sentinel_kwargs={"password": config.REDIS_PASSWORD, "socket_timeout": 1},
    )
    return sentinel.master_for(
        config.REDIS_SENTINEL_MASTER,
        password=config.REDIS_PASSWORD,
        decode_responses=True,
        socket_timeout=2,
    )


r = _connect()


def create(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    r.set(f"sess:{token}", user_id, ex=config.SESSION_TTL)
    return token


def get(token: str | None) -> int | None:
    if not token:
        return None
    key = f"sess:{token}"
    user_id = r.get(key)
    if user_id is None:
        return None
    r.expire(key, config.SESSION_TTL)  # 쓰는 동안은 연장
    return int(user_id)


def delete(token: str | None) -> None:
    if token:
        r.delete(f"sess:{token}")


def login_blocked(ip: str) -> bool:
    n = r.get(f"loginfail:{ip}")
    return n is not None and int(n) >= config.LOGIN_FAIL_MAX


def login_failed(ip: str) -> None:
    key = f"loginfail:{ip}"
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, config.LOGIN_FAIL_WINDOW)
    pipe.execute()


def login_ok(ip: str) -> None:
    r.delete(f"loginfail:{ip}")


def try_lock(name: str, ttl: int) -> bool:
    """여러 서버 중 한 대만 작업을 잡게 한다. ttl초 뒤 자동으로 풀린다."""
    return bool(r.set(f"lock:{name}", config.NODE_NAME, nx=True, ex=ttl))
