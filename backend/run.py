import os
from app import create_app

default_env = "production" if os.getenv("VERCEL") else "development"
env = os.getenv("FLASK_ENV") or default_env
app = create_app(env)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=(env == "development"), use_reloader=False)
