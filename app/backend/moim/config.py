"""설정은 전부 환경 변수로 받는다. 비밀 값은 코드에 두지 않는다."""

import os


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"환경 변수 {name}가 없습니다")
    return value


DATABASE_URL = env("MOIM_DATABASE_URL", "postgresql://moim@localhost:5432/moim")
REDIS_URL = env("MOIM_REDIS_URL", "redis://localhost:6379/0")
# 있으면 REDIS_URL 대신 Sentinel에게 지금 주 서버를 물어 붙는다("주소:포트,주소:포트,...")
REDIS_SENTINELS = [h.strip() for h in env("MOIM_REDIS_SENTINELS", "").split(",") if h.strip()]
REDIS_SENTINEL_MASTER = env("MOIM_REDIS_SENTINEL_MASTER", "moim")
REDIS_PASSWORD = env("MOIM_REDIS_PASSWORD", "") or None
BANK_URL = env("MOIM_BANK_URL", "http://localhost:8090")

# 로그인 세션
SESSION_TTL = int(env("MOIM_SESSION_TTL", "7200"))
COOKIE_SECURE = env("MOIM_COOKIE_SECURE", "false") == "true"

# 은행 입금 내역을 가져오는 주기(초). 앱 서버 여러 대 중 한 대만 실행한다.
SYNC_INTERVAL = int(env("MOIM_SYNC_INTERVAL", "60"))
BANK_TIMEOUT = float(env("MOIM_BANK_TIMEOUT", "5"))

# 로그인 실패 제한: 같은 주소에서 WINDOW초 동안 MAX번
LOGIN_FAIL_MAX = int(env("MOIM_LOGIN_FAIL_MAX", "5"))
LOGIN_FAIL_WINDOW = int(env("MOIM_LOGIN_FAIL_WINDOW", "300"))

NODE_NAME = env("MOIM_NODE_NAME", os.uname().nodename)

# 로컬 개발 때만 화면 파일을 앱이 직접 내보낸다. 운영에서는 Nginx가 내보낸다.
STATIC_DIR = os.environ.get("MOIM_STATIC_DIR")
