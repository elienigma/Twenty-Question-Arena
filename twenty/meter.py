import threading
from dataclasses import dataclass


@dataclass(frozen=True)
class Call:
    seconds: float
    input_tokens: int | None
    output_tokens: int | None
    failed: bool = False


class Meter:
    def __init__(self):
        self.calls: list[Call] = []
        self.lock = threading.Lock()
        self.enabled = False

    def record(self, seconds: float, input_tokens: int | None,
               output_tokens: int | None, failed: bool = False) -> None:
        with self.lock:
            if self.enabled:
                self.calls.append(Call(seconds, input_tokens, output_tokens, failed))


meter = Meter()
