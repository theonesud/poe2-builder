import os
import sys

import axiom_py
from loguru import logger


def _make_axiom_sink(token: str, dataset: str):

    client = axiom_py.Client(token)

    def sink(message):
        record = message.record
        try:
            client.ingest_events(
                dataset=dataset,
                events=[
                    {
                        "_time": record["time"].isoformat(),
                        "level": record["level"].name,
                        "message": str(record["message"]),
                        "logger": record["name"],
                        "function": record["function"],
                        "line": record["line"],
                    }
                ],
            )
        except Exception:
            pass

    return sink


def setup_logger(axiom_token: str, env: str):
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    logger.remove()
    logger.add(
        sys.stdout,
        format="{time:YYYY-MM-DD HH:mm:ss!UTC} | <green>{level}</green> | <cyan>{name}:{function}:{line}</cyan> - <level>{message}</level>",
        level="INFO",
    )
    logger.add(
        os.path.join(log_dir, "{time:YYYY-MM-DD!UTC}.log"),
        rotation="00:00",
        format="{time:YYYY-MM-DD HH:mm:ss!UTC} | {level} | {name}:{function}:{line} - {message}",
        level="DEBUG",
    )

    if env == "prod":
        logger.add(
            _make_axiom_sink(axiom_token, f"{env}-info"),
            level="INFO",
            serialize=False,
            enqueue=True,
        )
        logger.add(
            _make_axiom_sink(axiom_token, f"{env}-error"),
            level="ERROR",
            serialize=False,
            enqueue=True,
        )

    return logger
