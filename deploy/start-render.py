"""Start only when the Render deployment has persistent storage and free-tier AI configured."""
import os

import uvicorn


def main():
    required = (
        "BUTLER_POSTGRES_URL",
        "BUTLER_CLOUDFLARE_ACCOUNT_ID",
        "BUTLER_CLOUDFLARE_API_TOKEN",
        "BUTLER_DEMO_PASSWORD",
    )
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise SystemExit("Missing Render configuration: " + ", ".join(missing))
    os.environ["BUTLER_AI_PROVIDER"] = "workers_ai"
    os.environ["BUTLER_SECURE_COOKIE"] = "1"
    os.environ["BUTLER_PUBLIC_DEMO"] = "1"
    uvicorn.run("backend.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "10000")),
                proxy_headers=True)


if __name__ == "__main__":
    main()
