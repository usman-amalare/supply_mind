"""Worker process entry point: ``python -m supplymind.worker``."""

from __future__ import annotations

import logging
import sys

from supplymind.clock import SystemClock
from supplymind.config import get_settings
from supplymind.core.logging import configure_logging
from supplymind.db.session import make_engine, make_session_factory
from supplymind.modules.jobs.worker import Worker

_logger = logging.getLogger("supplymind.worker")


def main(argv: list[str] | None = None) -> int:
    del argv
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    worker = Worker(session_factory, settings, clock=SystemClock())
    worker.install_signal_handlers()
    try:
        worker.run()
    except Exception:
        _logger.exception("worker crashed")
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
