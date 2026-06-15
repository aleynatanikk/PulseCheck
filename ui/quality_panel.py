import collections
import re
import time
from typing import Deque, List, Optional, Tuple

import customtkinter as ctk
import tkinter as tk
import tkinter.messagebox as messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from config import settings
from logic.logger_service import get_logger
from logic.network_quality import NetworkQualityMonitor, QualitySample
from ui import styles

LATENCY_HIGH_MS = 100.0  # Bu değerin üzeri kırmızı + log uyarısı
CONSECUTIVE_HIGH_FOR_WARNING = 3  # Üst üste bu kadar paket 100ms'yi geçerse log uyarısı (spike'ları yok sayar)
DEFAULT_PING_TARGET = "google.com"

# Geçerli format: sadece web sitesi adresi (domain), örn. google.com
# Hostname: en az bir harf, en az bir nokta (domain.tld), harf/rakam/nokta/tire
_HOSTNAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{1,253}$")


def _is_valid_ping_target(value: str) -> bool:
    """Sadece web sitesi linki (domain) kabul eder; boş, sadece rakam (örn. 5436) veya geçersiz format False (Madde 3.3)."""
    s = (value or "").strip()
    if not s:
        return False
    # Sadece rakam veya rakam+ağırlıklı ise reddet (örn. 5436, 12.34)
    if s.replace(".", "").replace("-", "").isdigit():
        return False
    # En az bir harf içermeli (web sitesi adı)
    if not any(c.isalpha() for c in s):
        return False
    # En az bir nokta olmalı (domain formatı: site.com)
    if "." not in s:
        return False
    return bool(_HOSTNAME_RE.match(s))


class QualityPanel(ctk.CTkFrame):
    """
    Gecikme, jitter ve paket kaybını gösteren panel.
    Grafik: >100ms kırmızı, <=100ms yeşil; paket kaybı noktalarında kırmızı işaret.
    """

    def __init__(self, master=None, **kwargs):
        super().__init__(
            master,
            corner_radius=15,
            fg_color=styles.get_card_color(),
            **kwargs,
        )

        self._ping_target = DEFAULT_PING_TARGET
        self._monitor: Optional[NetworkQualityMonitor] = None
        # Program boyunca (uygulama açılışından itibaren) başarılı ping'lerden
        # "Ortalama Ping" ve "Maksimum Ping" hesaplamak için.
        self._uptime_start_time = time.time()
        self._all_time_ping_count: int = 0
        self._all_time_ping_sum_ms: float = 0.0
        self._all_time_ping_max_ms: Optional[float] = None
        # (latency_ms veya None, paket_kaybı_oldu_mu)
        self._chart_data: Deque[Tuple[Optional[float], bool]] = collections.deque(maxlen=50)
        self._logger = get_logger()
        self._is_online: Optional[bool] = None
        self._consecutive_high_count: int = 0  # Üst üste 100ms üzeri paket sayısı (ardışık kontrol)
        self._last_latency: Optional[float] = None
        self._last_jitter: float = 0.0
        self._last_packet_loss: float = 0.0
        self._last_chart_redraw_time: float = 0.0
        self._chart_redraw_interval_sec: float = 0.5  # Madde 4.3: Grafik çizimi throttle

        self._build_ui()
        self._start_monitor()

    def _build_ui(self) -> None:
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Başlık
        title_label = styles.create_title_label(self, "Quality Panel")
        title_label.grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))

        # Dinamik ping hedefi: Entry + Uygula (Madde 3.3: geçersiz adreste messagebox uyarısı)
        target_frame = ctk.CTkFrame(self, fg_color="transparent")
        target_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 6))
        target_frame.grid_columnconfigure(0, weight=1)
        self._target_entry = ctk.CTkEntry(
            target_frame,
            placeholder_text="Web sitesi girin (Örn: google.com)",
            width=260,
            height=28,
            font=ctk.CTkFont(size=12),
            fg_color=styles.get_entry_bg(),
            border_color=styles.get_accent_color(),
            text_color=styles.get_entry_text(),
            placeholder_text_color=styles.get_placeholder_text_color(),
        )
        self._target_entry.insert(0, DEFAULT_PING_TARGET)
        self._target_entry.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self._apply_ping_btn = ctk.CTkButton(
            target_frame,
            text="Uygula",
            width=92,
            height=32,
            command=self._on_apply_ping_target,
            fg_color=styles.get_accent_color(),
            hover_color=styles.get_hover_accent(),
            text_color=styles.get_button_text_on_accent(),
            corner_radius=12,
            border_width=1,
            border_color="#000000",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self._apply_ping_btn.grid(row=0, column=1, sticky="w")

        # Üst kısım: büyük fontla anlık latency
        metrics_frame = ctk.CTkFrame(self, fg_color="transparent")
        metrics_frame.grid(row=2, column=0, sticky="nsew", padx=20, pady=10)
        metrics_frame.grid_columnconfigure(0, weight=1)
        metrics_frame.grid_columnconfigure(1, weight=1)

        self._latency_label = ctk.CTkLabel(
            metrics_frame,
            text="Latency: - ms",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=styles.get_title_color(),
        )
        self._latency_label.grid(row=0, column=0, columnspan=2, sticky="w")

        # Altında jitter ve paket kaybı (Madde 2.3: okunabilir renk ve boyut)
        self._jitter_label = ctk.CTkLabel(
            metrics_frame,
            text="Jitter (son 10): - ms",
            font=ctk.CTkFont(size=14),
            text_color=styles.get_text_primary(),
        )
        self._jitter_label.grid(row=1, column=0, sticky="w", pady=(8, 0))

        self._packet_loss_label = ctk.CTkLabel(
            metrics_frame,
            text="Packet Loss: - %",
            font=ctk.CTkFont(size=14),
            text_color=styles.get_text_primary(),
        )
        self._packet_loss_label.grid(row=1, column=1, sticky="w", pady=(8, 0))

        # Alt kısım: latency grafiği (matplotlib)
        # CTkFrame içinde FigureCanvasTkAgg kullanımı winfo_exists hatası veriyor; sadece tk.Frame kullanıyoruz.
        self._chart_tk_frame = tk.Frame(self, bg=styles.get_chart_bg())
        self._chart_tk_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._chart_tk_frame.grid_rowconfigure(0, weight=1)
        self._chart_tk_frame.grid_columnconfigure(0, weight=1)

        fig = Figure(figsize=(4, 2), dpi=100)
        fig.subplots_adjust(bottom=0.28, left=0.10, right=0.97, top=0.88)
        self._ax = fig.add_subplot(111)
        self._ax.set_facecolor(styles.get_chart_bg())
        fig.patch.set_facecolor(styles.get_chart_bg())

        self._ax.set_title("Latency (ms)", color=styles.get_text_primary(), fontsize=10)
        self._ax.tick_params(axis="both", colors=styles.get_text_secondary(), labelsize=7)
        self._ax.axhline(y=LATENCY_HIGH_MS, color="#ff4444", linestyle="--", linewidth=0.8, alpha=0.7)
        for spine in self._ax.spines.values():
            spine.set_color(styles.get_text_secondary())
        self._ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10, min_n_ticks=3))

        self._line_green, = self._ax.plot([], [], color=settings.ACCENT_COLOR, linewidth=2)
        self._line_red, = self._ax.plot([], [], color="#ff4444", linewidth=2)
        self._loss_stems = None

        self._canvas = FigureCanvasTkAgg(fig, master=self._chart_tk_frame)
        self._canvas.draw()
        self._canvas.get_tk_widget().pack(fill="both", expand=True)
        self._fig = fig
        self._title_label = title_label

    def refresh_theme(self) -> None:
        """Tema değişince renkleri günceller (açık tema: koyu yazılar, beyaz entry, grafik açık gri)."""
        try:
            self.configure(fg_color=styles.get_card_color())
            if hasattr(self, "_title_label"):
                self._title_label.configure(text_color=styles.get_title_color())
            # Giriş alanı: açık temada beyaz, yazı koyu
            if hasattr(self, "_target_entry"):
                self._target_entry.configure(
                    fg_color=styles.get_entry_bg(),
                    border_color=styles.get_accent_color(),
                    text_color=styles.get_entry_text(),
                    placeholder_text_color=styles.get_placeholder_text_color(),
                )
            # Uygula butonu: yeşil kalır, yazı beyaz (açık temada okunabilir)
            if hasattr(self, "_apply_ping_btn"):
                self._apply_ping_btn.configure(
                    fg_color=styles.get_accent_color(),
                    hover_color=styles.get_hover_accent(),
                    text_color=styles.get_button_text_on_accent(),
                )
            # Ana yazılar: açık temada koyu lacivert/koyu gri (neon yeşil sadece vurgularda)
            self._latency_label.configure(text_color=styles.get_title_color())
            self._jitter_label.configure(text_color=styles.get_text_primary())
            self._packet_loss_label.configure(text_color=styles.get_text_primary())
            # Grafik: açık temada açık gri arka plan, sayılar koyu (kontrast)
            chart_bg = styles.get_chart_bg()
            self._fig.patch.set_facecolor(chart_bg)
            self._ax.set_facecolor(chart_bg)
            self._ax.set_title("Latency (ms)", color=styles.get_text_primary(), fontsize=10)
            self._ax.tick_params(axis="both", colors=styles.get_text_secondary(), labelsize=7)
            for spine in self._ax.spines.values():
                spine.set_color(styles.get_text_secondary())
            self._chart_tk_frame.configure(bg=chart_bg)
            try:
                self._canvas.draw_idle()
            except Exception:
                pass
        except Exception:  # noqa: BLE001
            pass

    def _on_apply_ping_target(self) -> None:
        """Kullanıcı 'Uygula' dediğinde: giriş kontrolü, geçersizse messagebox, geçerliyse ping hedefini değiştir."""
        raw = self._target_entry.get()
        if not _is_valid_ping_target(raw):
            messagebox.showwarning("Geçersiz adres", "Lütfen geçerli bir web sitesi adresi girin (Örn: google.com).")
            return
        target = raw.strip()
        self._ping_target = target
        self._logger.log_info(f"Ping hedefi değiştirildi: {target}")
        # Mevcut izlemeyi durdur, grafik verisini sıfırla, yeni hedefle başlat
        if self._monitor:
            self._monitor.stop()
        self._chart_data.clear()
        self._consecutive_high_count = 0
        self._is_online = None
        self._start_monitor()

    def _start_monitor(self) -> None:
        try:
            self._monitor = NetworkQualityMonitor(
                target=self._ping_target,
                interval_seconds=settings.PING_INTERVAL_SECONDS,
                timeout_seconds=settings.PING_TIMEOUT_SECONDS,
                callback=self._handle_sample_from_thread,
            )
            self._monitor.start()
        except Exception as exc:  # noqa: BLE001
            print(f"Error starting NetworkQualityMonitor: {exc}")

    def destroy(self) -> None:  # type: ignore[override]
        if self._monitor:
            self._monitor.stop()
        super().destroy()

    # Thread-safe: monitor thread'den çağrılır, UI güncellemesini main thread'e delege eder
    def _handle_sample_from_thread(self, sample: QualitySample) -> None:
        try:
            self.after(0, self._update_ui_with_sample, sample)
        except Exception as exc:  # noqa: BLE001
            print(f"Error scheduling UI update: {exc}")

    def _update_ui_with_sample(self, sample: QualitySample) -> None:
        try:
            # Geçerli bağlantı: latency var, hata yok, ve 0 ms değil (Windows'ta 0 = başarısız)
            online_now = (
                sample.latency_ms is not None
                and sample.latency_ms > 0.0
                and sample.error is None
            )

            # Bağlantı durumu değişimlerini tespit et (edge detection)
            if self._is_online is None:
                # İlk ölçüm, sadece state'i kaydet
                self._is_online = online_now
            elif self._is_online and not online_now:
                # Online'dan offline'a geçti
                self._is_online = False
                self._logger.log_warning("Bağlantı Sorunu!")
            elif self._is_online is False and online_now:
                self._is_online = True
                self._logger.log_info("Bağlantı Kuruldu")

            # All-time ping istatistiklerini güncelle
            if online_now and sample.latency_ms is not None:
                self._all_time_ping_count += 1
                self._all_time_ping_sum_ms += sample.latency_ms
                if self._all_time_ping_max_ms is None:
                    self._all_time_ping_max_ms = sample.latency_ms
                else:
                    self._all_time_ping_max_ms = max(self._all_time_ping_max_ms, sample.latency_ms)

            loss_occurred = sample.latency_ms is None
            self._chart_data.append((sample.latency_ms, loss_occurred))

            # Packet loss'u son ölçüm penceresine göre hesapla (daha hızlı tepki verir)
            n_recent = len(self._chart_data)
            recent_losses = sum(1 for _, loss in self._chart_data if loss)
            recent_loss_pct = (recent_losses / n_recent * 100.0) if n_recent else 0.0

            # Ardışık kontrol: sadece üst üste 3 paket 100ms'yi geçerse uyarı (anlık spike'ları yok sayar)
            if sample.latency_ms is not None and sample.latency_ms > LATENCY_HIGH_MS:
                self._consecutive_high_count += 1
                if self._consecutive_high_count == CONSECUTIVE_HIGH_FOR_WARNING:
                    self._logger.log_warning("Yüksek gecikme algılandı!")
                    self._consecutive_high_count = CONSECUTIVE_HIGH_FOR_WARNING  # Tekrar loglamamak için
            else:
                self._consecutive_high_count = 0

            if online_now and sample.latency_ms is not None:
                latency_text = f"Latency: {sample.latency_ms:.1f} ms"
            else:
                latency_text = "Latency: timeout"

            jitter_text = f"Jitter (son 10): {sample.jitter_ms:.1f} ms"
            loss_text = f"Packet Loss: {recent_loss_pct:.1f} %"

            self._last_jitter = sample.jitter_ms
            self._last_packet_loss = recent_loss_pct
            self._last_latency = sample.latency_ms if sample.latency_ms is not None else None

            if sample.error:
                latency_text += " (error)"

            self._latency_label.configure(text=latency_text)
            self._jitter_label.configure(text=jitter_text)
            self._packet_loss_label.configure(text=loss_text)

            # Madde 4.3: Grafik çizimini throttle et (işlemci yükü azaltma)
            now_sec = time.time()
            if now_sec - self._last_chart_redraw_time >= self._chart_redraw_interval_sec:
                self._last_chart_redraw_time = now_sec
                self._redraw_chart()
        except Exception as exc:  # noqa: BLE001
            print(f"Error updating QualityPanel UI: {exc}")

    def _redraw_chart(self) -> None:
        try:
            n = len(self._chart_data)
            xs = list(range(n))
            ys: List[float] = []
            loss_indices: List[int] = []
            for i, (lat, loss) in enumerate(self._chart_data):
                val = lat if lat is not None else 0.0
                ys.append(val)
                if loss:
                    loss_indices.append(i)

            y_green = [y if y <= LATENCY_HIGH_MS and y > 0 else float("nan") for y in ys]
            y_red = [y if y > LATENCY_HIGH_MS else float("nan") for y in ys]

            self._line_green.set_data(xs, y_green)
            self._line_red.set_data(xs, y_red)

            if self._loss_stems is not None:
                try:
                    self._loss_stems.remove()
                except Exception:  # noqa: BLE001
                    pass
            if loss_indices:
                loss_x = [xs[i] for i in loss_indices]
                self._loss_stems = self._ax.scatter(
                    loss_x, [0.0] * len(loss_x), color="#ff4444", s=40, marker="^", zorder=5,
                )
            else:
                self._loss_stems = None

            if xs:
                self._ax.set_xlim(-0.5, max(0, n - 1) + 0.5)
                valid_ys = [y for y in ys if y > 0]
                if valid_ys:
                    y_min = min(valid_ys) * 0.9
                    y_max = max(max(valid_ys), LATENCY_HIGH_MS) * 1.15
                    self._ax.set_ylim(0, y_max)
                else:
                    self._ax.set_ylim(0, 100)

            self._canvas.draw_idle()
        except Exception as exc:  # noqa: BLE001
            print(f"Error redrawing latency chart: {exc}")

    def get_ping_stats_for_report(self) -> str:
        """Rapor için Quality Panel verileri: anlık değerler + özet istatistik."""
        try:
            parts = []
            lat_str = f"{self._last_latency:.1f} ms" if self._last_latency is not None else "timeout"
            parts.append(f"Anlık - Latency: {lat_str} | Jitter: {self._last_jitter:.1f} ms | Packet Loss: {self._last_packet_loss:.1f} %")
            if not self._chart_data:
                return "\n".join(parts) + "\n(İstatistik henüz toplanmadı.)"
            vals = [v[0] for v in self._chart_data if v[0] is not None and v[0] > 0]
            losses = sum(1 for v in self._chart_data if v[1])
            n = len(self._chart_data)
            avg = sum(vals) / len(vals) if vals else 0
            mx = max(vals) if vals else 0
            mn = min(vals) if vals else 0
            loss_pct = (losses / n * 100) if n else 0
            parts.append(f"Örnek: {n} | Kayıp: {losses} (%{loss_pct:.1f}) | Gecikme min/max/ort: {mn:.1f} / {mx:.1f} / {avg:.1f} ms | 100ms üzeri: {sum(1 for v in vals if v > LATENCY_HIGH_MS)}")
            return "\n".join(parts)
        except Exception:  # noqa: BLE001
            return "Quality Panel verisi alınamadı."

    def get_all_time_ping_average_ms(self) -> Optional[float]:
        """Program boyunca başarılı ping'lerin (timeout/error olmayan) ortalaması."""
        if self._all_time_ping_count <= 0:
            return None
        return self._all_time_ping_sum_ms / float(self._all_time_ping_count)

    def get_all_time_ping_max_ms(self) -> Optional[float]:
        """Program boyunca başarılı ping'lerin maksimumu."""
        return self._all_time_ping_max_ms

    def get_recent_ping_average_ms(self) -> Optional[float]:
        """
        Son ölçüm penceresindeki (grafikteki son örnekler) başarılı ping'lerin ortalaması.
        Bu değer, bağlantı değişimlerine daha hızlı tepki verir.
        """
        vals = [v[0] for v in self._chart_data if v[0] is not None and v[0] > 0]
        if not vals:
            return None
        return sum(vals) / float(len(vals))

    def get_recent_ping_max_ms(self) -> Optional[float]:
        """Son ölçüm penceresindeki (grafikteki son örnekler) başarılı ping'lerin maksimumu."""
        vals = [v[0] for v in self._chart_data if v[0] is not None and v[0] > 0]
        if not vals:
            return None
        return max(vals)

    def get_uptime_minutes(self) -> float:
        """Kalite monitörü aktifken geçen süre (dakika)."""
        elapsed_sec = time.time() - self._uptime_start_time
        return max(0.0, elapsed_sec / 60.0)

