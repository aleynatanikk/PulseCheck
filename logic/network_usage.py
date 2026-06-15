import socket
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import psutil


@dataclass
class UsageSample:
    timestamp: float
    local_ip: str
    download_kbps: float
    upload_kbps: float
    error: Optional[str] = None


class NetworkUsageMonitor:
    """
    psutil kullanarak saniyelik download/upload hızını ve yerel IP adresini ölçer.
    UI'dan bağımsızdır; callback ile veri iletir.
    """

    def __init__(
        self,
        interval_seconds: float = 1.0,
        callback: Optional[Callable[[UsageSample], None]] = None,
    ) -> None:
        self._interval = interval_seconds
        self._callback = callback

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self._prev_bytes_sent: Optional[int] = None
        self._prev_bytes_recv: Optional[int] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="NetworkUsageMonitor", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            start_time = time.time()
            sample = self._measure_once()

            if self._callback:
                try:
                    self._callback(sample)
                except Exception as exc:  # noqa: BLE001
                    print(f"Error in NetworkUsageMonitor callback: {exc}")

            elapsed = time.time() - start_time
            sleep_for = max(0.0, self._interval - elapsed)
            if self._stop_event.wait(timeout=sleep_for):
                break

    def _measure_once(self) -> UsageSample:
        error: Optional[str] = None

        try:
            counters = psutil.net_io_counters()
            bytes_sent = counters.bytes_sent
            bytes_recv = counters.bytes_recv

            if self._prev_bytes_sent is None or self._prev_bytes_recv is None:
                download_kbps = 0.0
                upload_kbps = 0.0
            else:
                delta_sent = max(0, bytes_sent - self._prev_bytes_sent)
                delta_recv = max(0, bytes_recv - self._prev_bytes_recv)

                download_kbps = (delta_recv / self._interval) / 1024.0
                upload_kbps = (delta_sent / self._interval) / 1024.0

            self._prev_bytes_sent = bytes_sent
            self._prev_bytes_recv = bytes_recv

            local_ip = self._get_local_ip()
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
            local_ip = "N/A"
            download_kbps = 0.0
            upload_kbps = 0.0

        return UsageSample(
            timestamp=time.time(),
            local_ip=local_ip,
            download_kbps=download_kbps,
            upload_kbps=upload_kbps,
            error=error,
        )

    @staticmethod
    def _get_local_ip() -> str:
        """
        Yerel IP adresini belirlemek için UDP soketiyle internete bağlanmayı dener.
        Bu yöntem, host name bazlı çözümlemeden genelde daha güvenilir.
        """
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                ip, _ = s.getsockname()
            return ip
        except Exception:  # noqa: BLE001
            try:
                return socket.gethostbyname(socket.gethostname())
            except Exception:  # noqa: BLE001
                return "N/A"

