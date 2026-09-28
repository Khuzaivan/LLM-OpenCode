# -*- coding: utf-8 -*-
"""Boot script untuk menjalankan service T-Nose dan server Laravel."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TNOSE_DIR = ROOT / "services" / "tnose-xai"
ENV_PATH = ROOT / ".env"


def load_env():
    with ENV_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def ensure_tnose():
    """Jalankan service FastAPI kalau belum aktif."""
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:5007/health", timeout=3)
        print("[tnose] sudah aktif di http://127.0.0.1:5007")
        return True
    except Exception:
        pass

    print("[tnose] menjalankan FastAPI...")
    proc = subprocess.Popen(
        [sys.executable, "run.py"],
        cwd=str(TNOSE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    for _ in range(30):
        try:
            urllib.request.urlopen("http://127.0.0.1:5007/health", timeout=3)
            print("[tnose] aktif.")
            return proc
        except Exception:
            import time
            time.sleep(1)
    raise SystemExit("Service T-Nose gagal jalan setelah 30 detik.")


def main():
    load_env()
    ensure_tnose()
    print("Buka http://localhost:8000/teh")


if __name__ == "__main__":
    main()
