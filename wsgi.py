"""WSGI 入口 — 给 gunicorn / waitress 等生产服务器使用。

启动示例：
    Linux:    gunicorn wsgi:app -b 0.0.0.0:5000
    Windows:  waitress-serve --host=0.0.0.0 --port=5000 wsgi:app
"""

import os
from pathlib import Path

# 可选加载 .env（本地开发用，生产平台直接注入环境变量）
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass

# SECRET_KEY 兜底：缺失或过短时自动生成，避免 session 不安全
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 16:
    import secrets
    SECRET_KEY = secrets.token_hex(32)
    os.environ["SECRET_KEY"] = SECRET_KEY
    print(f"[!] 未配置 SECRET_KEY，已自动生成随机密钥: {SECRET_KEY[:8]}...")

from app import create_app

app = create_app()
