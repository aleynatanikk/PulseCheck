from typing import Optional, TYPE_CHECKING, Tuple

import customtkinter as ctk

from ui import styles

if TYPE_CHECKING:
    from ui.quality_panel import QualityPanel


EXCELLENT_COLOR = "#22c95c"  # Yeşil
GOOD_COLOR = "#f3c623"  # Sarı
WEAK_COLOR = "#ff4444"  # Kırmızı
WAITING_COLOR = "#2a2a2a"


def _quality_from_avg_ping(avg_ms: Optional[float]) -> Tuple[str, str]:
    """Ortalama ping'e göre durum metni + arka plan rengini döndürür."""
    if avg_ms is None:
        return "Bekleniyor", WAITING_COLOR
    if avg_ms < 50.0:
        return "Mükemmel", EXCELLENT_COLOR
    if avg_ms <= 100.0:
        return "İyi", GOOD_COLOR
    return "Zayıf", WEAK_COLOR


class AnalysisSummaryPanel(ctk.CTkFrame):
    """Kalite özetini gösteren panel."""

    def __init__(self, master=None, quality_panel: Optional["QualityPanel"] = None, **kwargs):
        super().__init__(
            master,
            corner_radius=15,
            fg_color=styles.get_card_color(),
            **kwargs,
        )

        self._quality_panel = quality_panel
        self._refresh_interval_sec = 0.5
        self._refresh_job = None

        self._build_ui()
        self._schedule_refresh()

    def _build_ui(self) -> None:
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        title_label = styles.create_title_label(self, "Analiz Özeti")
        title_label.grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))

        # İstatistikler listesi
        items_frame = ctk.CTkFrame(self, fg_color="transparent")
        items_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 15))
        items_frame.grid_rowconfigure((0, 1, 2, 3), weight=0)
        items_frame.grid_columnconfigure(0, weight=1)
        items_frame.grid_columnconfigure(1, weight=1)

        name_font = ctk.CTkFont(size=13)
        value_font = ctk.CTkFont(size=16, weight="bold")

        self._avg_name = ctk.CTkLabel(
            items_frame,
            text="Ortalama Ping:",
            font=name_font,
            text_color=styles.get_text_secondary(),
        )
        self._avg_name.grid(row=0, column=0, sticky="w", pady=(6, 0))

        self._avg_value = ctk.CTkLabel(
            items_frame,
            text="- ms",
            font=value_font,
            text_color=styles.get_title_color(),
        )
        self._avg_value.grid(row=0, column=1, sticky="e", pady=(6, 0))

        self._max_name = ctk.CTkLabel(
            items_frame,
            text="Maksimum Ping:",
            font=name_font,
            text_color=styles.get_text_secondary(),
        )
        self._max_name.grid(row=1, column=0, sticky="w", pady=(6, 0))

        self._max_value = ctk.CTkLabel(
            items_frame,
            text="- ms",
            font=value_font,
            text_color=styles.get_title_color(),
        )
        self._max_value.grid(row=1, column=1, sticky="e", pady=(6, 0))

        # Kalite durumu etiket (renkli)
        self._quality_status_label = ctk.CTkLabel(
            items_frame,
            text="Kalite Durumu: Bekleniyor",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=styles.get_text_primary(),
            fg_color=WAITING_COLOR,
            corner_radius=10,
            padx=12,
            pady=10,
        )
        self._quality_status_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))

        # Uptime
        self._uptime_name = ctk.CTkLabel(
            items_frame,
            text="Aktif İzleme Uptime:",
            font=name_font,
            text_color=styles.get_text_secondary(),
        )
        self._uptime_name.grid(row=3, column=0, sticky="w", pady=(8, 0))

        self._uptime_value = ctk.CTkLabel(
            items_frame,
            text="- dk",
            font=value_font,
            text_color=styles.get_title_color(),
        )
        self._uptime_value.grid(row=3, column=1, sticky="e", pady=(8, 0))

    def _schedule_refresh(self) -> None:
        self._refresh_job = self.after(int(self._refresh_interval_sec * 1000), self._refresh)

    def _refresh(self) -> None:
        try:
            if self._quality_panel is None:
                return

            avg = self._quality_panel.get_recent_ping_average_ms()
            mx = self._quality_panel.get_recent_ping_max_ms()
            uptime_min = self._quality_panel.get_uptime_minutes()

            avg_text = f"{avg:.1f} ms" if avg is not None else "- ms"
            mx_text = f"{mx:.1f} ms" if mx is not None else "- ms"
            self._avg_value.configure(text=avg_text)
            self._max_value.configure(text=mx_text)
            self._uptime_value.configure(text=f"{uptime_min:.1f} dk")

            status_text, bg = _quality_from_avg_ping(avg)
            self._quality_status_label.configure(
                text=f"Kalite Durumu: {status_text}",
                fg_color=bg,
            )
        except Exception:
            # UI güncelleme hataları uygulamayı düşürmesin
            pass
        finally:
            self._schedule_refresh()

    def get_analysis_summary_for_report(self) -> str:
        """Rapor çıktısına eklenecek kısa metin."""
        avg = self._quality_panel.get_recent_ping_average_ms() if self._quality_panel else None
        mx = self._quality_panel.get_recent_ping_max_ms() if self._quality_panel else None
        uptime_min = self._quality_panel.get_uptime_minutes() if self._quality_panel else 0.0

        status_text, _ = _quality_from_avg_ping(avg)
        avg_text = f"{avg:.1f} ms" if avg is not None else "timeout yok / ölçüm bekleniyor"
        mx_text = f"{mx:.1f} ms" if mx is not None else "-"
        return (
            f"Ortalama Ping: {avg_text} | Maksimum Ping: {mx_text} | "
            f"Kalite: {status_text} | Uptime: {uptime_min:.1f} dk"
        )

    def destroy(self) -> None:  # type: ignore[override]
        try:
            if self._refresh_job is not None:
                self.after_cancel(self._refresh_job)
        except Exception:
            pass
        super().destroy()

