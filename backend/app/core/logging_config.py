import contextvars
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import settings

request_id_context: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)
_configured = False


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = request_id_context.get()
        return True


def configure_logging() -> None:
    global _configured

    root_logger = logging.getLogger()
    logging.getLogger("uvicorn.access").disabled = True
    level = getattr(logging, settings.LOG_LEVEL.upper(), None)
    if not isinstance(level, int):
        raise ValueError(f"Invalid LOG_LEVEL: {settings.LOG_LEVEL}")

    root_logger.setLevel(level)
    request_id_filter = RequestIdFilter()
    for handler in root_logger.handlers:
        if not any(isinstance(item, RequestIdFilter) for item in handler.filters):
            handler.addFilter(request_id_filter)

    if _configured:
        return

    log_directory = Path(settings.LOG_DIR)
    log_directory.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s [request_id=%(request_id)s] "
        "%(name)s: %(message)s"
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(request_id_filter)

    file_handler = RotatingFileHandler(
        log_directory / settings.LOG_FILE,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(request_id_filter)

    user_actions_logger = logging.getLogger("app.user_activity")
    user_actions_logger.setLevel(level)
    user_actions_logger.propagate = False
    user_actions_file_handler = RotatingFileHandler(
        log_directory / "user_actions.log",
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    user_actions_file_handler.setFormatter(formatter)
    user_actions_file_handler.addFilter(request_id_filter)
    user_actions_logger.addHandler(user_actions_file_handler)

    root_logger.addHandler(stream_handler)
    root_logger.addHandler(file_handler)
    _configured = True
