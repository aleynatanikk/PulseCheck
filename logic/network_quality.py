import threading
import time
from dataclasses import dataclass
from statistics import mean
from typing import Callable, List, Optional

from ping3 import ping

from config import settings


@dataclass
class QualitySample:
    timestamp: float
    latency_ms: Optional[float]
    jitter_ms: float
    packet_loss_pct: float
    error: Optional[str] = None


class NetworkQualityMonitor:
    """
    Ping3 kullanarak gecikme, jitter ve paket kaybını hesaplayan izleme sınıfı.
    UI'dan bağımsız, sadece veri üretir.
    """

    def __init__(
        self,
        target: str = settings.PING_TARGET,
        interval_seconds: float = settings.PING_INTERVAL_SECONDS,
        timeout_seconds: float = settings.PING_TIMEOUT_SECONDS,
        max_history: int = 50,
        callback: Optional[Callable[[QualitySample], None]] = None,
    ) -> None:
        self._target = target
        self._interval = interval_seconds
        self._timeout = timeout_seconds
        self._max_history = max_history
        self._callback = callback

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latency_history: List[float] = []
        self._total_sent = 0
        self._total_lost = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="NetworkQualityMonitor", daemon=True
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
                except Exception as callback_exc:  # noqa: BLE001
                    # Callback içindeki hatalar izleme thread'ini öldürmesin
                    print(f"Error in NetworkQualityMonitor callback: {callback_exc}")

            elapsed = time.time() - start_time
            sleep_for = max(0.0, self._interval - elapsed)
            if self._stop_event.wait(timeout=sleep_for):
                break

    def _measure_once(self) -> QualitySample:
        latency_ms: Optional[float] = None
        error: Optional[str] = None

        with self._lock:
            self._total_sent += 1

        try:
            result = ping(self._target, timeout=self._timeout, unit="ms")
            if result is None:
                with self._lock:
                    self._total_lost += 1
                error = "Request Timeout"
            else:
                latency_ms = float(result)
                # Windows'ta bazen bağlantı yokken ping 0.0 döner; geçerli ölçüm sayma
                if latency_ms <= 0.0:
                    with self._lock:
                        self._total_lost += 1
                    latency_ms = None
                    error = "Request Timeout"
                else:
                    with self._lock:
                        self._latency_history.append(latency_ms)
                        if len(self._latency_history) > self._max_history:
                            self._latency_history.pop(0)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
            with self._lock:
                self._total_lost += 1

        jitter_ms = self._calculate_jitter()
        packet_loss_pct = self._calculate_packet_loss()

        return QualitySample(
            timestamp=time.time(),
            latency_ms=latency_ms,
            jitter_ms=jitter_ms,
            packet_loss_pct=packet_loss_pct,
            error=error,
        )

    def _calculate_jitter(self) -> float:
        with self._lock:
            # Son 10 ölçüm üzerinden jitter hesapla
            window = self._latency_history[-10:]
            if len(window) < 2:
                return 0.0
            diffs = [
                abs(window[i] - window[i - 1]) for i in range(1, len(window))
            ]
        return float(mean(diffs)) if diffs else 0.0

    def _calculate_packet_loss(self) -> float:
        with self._lock:
            if self._total_sent == 0:
                return 0.0
            return (self._total_lost / self._total_sent) * 100.0

