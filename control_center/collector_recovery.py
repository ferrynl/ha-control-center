"""Keep independent monitor failures from permanently killing their threads."""
import logging

LOGGER = logging.getLogger(__name__)
RETRY_SECONDS = 5


def run_monitor(monitor, stop):
    """Restart only the failed monitor, never create concurrent collectors."""
    name = type(monitor).__name__
    while not stop.is_set():
        try:
            monitor.run(stop)
        except Exception:
            # Do not log exception text or traceback: it may contain credentials.
            if not stop.is_set():
                LOGGER.error("Collector %s failed; retrying", name)
        else:
            if not stop.is_set():
                LOGGER.warning("Collector %s returned unexpectedly; retrying", name)
        if stop.wait(RETRY_SECONDS):
            return
