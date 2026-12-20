from pathlib import Path
import sys
import portalocker
from weekly_pipeline import main

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "automation/.pipeline.lock"

with LOCK.open("a+b") as lock:
    try:
        portalocker.lock(
            lock,
            portalocker.LOCK_EX | portalocker.LOCK_NB
        )
    except portalocker.exceptions.LockException:
        print("Another pipeline is already running.")
        sys.exit(1)

    try:
        print("Pipeline lock acquired.", flush=True)
        main()
    finally:
        portalocker.unlock(lock)
