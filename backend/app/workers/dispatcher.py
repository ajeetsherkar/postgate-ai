import logging

from app.services.dispatcher import run_dispatcher


def main() -> None:
    logging.basicConfig(
        level="INFO",
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.info("Starting PostGate dispatcher.")
    run_dispatcher(poll_interval_seconds=5)


if __name__ == "__main__":
    main()
