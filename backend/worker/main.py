"""Worker entrypoint. Day 1: lifecycle skeleton only (DB connectivity + graceful shutdown).
Job claiming, execution and recovery are implemented on Day 4."""
import logging
import signal
import threading

from sqlalchemy import text

from app.config import get_settings
from app.db import engine

log = logging.getLogger("datapilot.worker")
stop = threading.Event()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    s = get_settings()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    log.info("worker started (mode=%s)", "demo" if s.demo_mode else f"llm:{s.groq_model}")
    while not stop.wait(5.0):
        pass  # Day 4: claim -> process loop
    log.info("worker stopped")


if __name__ == "__main__":
    main()
