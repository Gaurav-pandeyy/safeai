"""Start the local wallet demo from a fresh checkout."""

import os
import secrets
import subprocess
import sys
import venv
from hashlib import sha256
from pathlib import Path

VENV = Path(".venv")
REQUIREMENTS = ("requirements.txt", "requirements-dev.txt")


def prepare_environment() -> Path:
    python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        print("Creating .venv", flush=True)
        venv.create(VENV, with_pip=True)

    dependencies = sha256()
    for filename in REQUIREMENTS:
        dependencies.update(Path(filename).read_bytes())
    stamp = VENV / ".wallet-requirements"
    fingerprint = dependencies.hexdigest()
    if not stamp.is_file() or stamp.read_text(encoding="ascii") != fingerprint:
        print("Installing dependencies from requirements-dev.txt", flush=True)
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", "requirements-dev.txt"],
            check=True,
        )
        stamp.write_text(fingerprint, encoding="ascii")
    return python


def start_local_server() -> None:
    from dotenv import load_dotenv
    import uvicorn

    env_file = Path(".env")
    load_dotenv(env_file)
    if (os.getenv("VERCEL") == "1" or os.getenv("DEPLOYMENT_ENV") == "production"
            or os.getenv("DATABASE_URL") or os.getenv("SESSION_STORE_URL")):
        raise SystemExit("The local launcher uses SQLite. Run the ASGI app directly for hosted mode.")

    missing = {}
    for name in ("OPERATOR_TOKEN", "TOKEN_HASH_SALT"):
        if not os.getenv(name):
            missing[name] = secrets.token_urlsafe(32)
    if missing:
        with env_file.open("a", encoding="utf-8") as file:
            for name, value in missing.items():
                file.write(f"\n{name}={value}\n")
        os.environ.update(missing)
        print("Saved generated local credentials in .env", flush=True)

    print(f"Local operator sign-in token: {os.environ['OPERATOR_TOKEN']}", flush=True)
    print("Swagger UI: http://127.0.0.1:8000/docs", flush=True)
    uvicorn.run("app:app", host="127.0.0.1", port=8000)


def main() -> None:
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 or newer is required.")
    if not Path("app.py").is_file():
        raise SystemExit("Run python -m wallet from the repository root.")

    if Path(sys.prefix).resolve() != VENV.resolve():
        python = prepare_environment()
        raise SystemExit(subprocess.call([str(python), "-m", "wallet"]))
    prepare_environment()
    start_local_server()


if __name__ == "__main__":
    main()
