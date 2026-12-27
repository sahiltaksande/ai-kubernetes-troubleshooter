import threading
import time


class RequestRateLimiter:

    def __init__(
        self,
        requests_per_minute: int,
    ):

        if requests_per_minute <= 0:

            raise ValueError(
                "Request rate must be positive."
            )

        self.interval = (
            60.0 / requests_per_minute
        )

        self.next_allowed = 0.0

        self.lock = threading.Lock()

    def acquire(self) -> None:

        with self.lock:

            now = time.monotonic()

            wait = max(
                0.0,
                self.next_allowed - now,
            )

            if wait > 0:

                time.sleep(wait)

            self.next_allowed = (
                time.monotonic()
                + self.interval
            )
