from typing import Optional

import customtkinter as ctk

from logic.network_usage import NetworkUsageMonitor, UsageSample
from ui import styles


class UsagePanel(ctk.CTkFrame):
    """
    psutil tabanlı saniyelik Download/Upload hızını ve yerel IP adresini gösteren panel.
    """

    def __init__(self, master=None, **kwargs):
        super().__init__(
            master,
            corner_radius=15,
            fg_color=styles.get_card_color(),
            **kwargs,
        )

        self._monitor: Optional[NetworkUsageMonitor] = None

        self._build_ui()
        self._start_monitor()

    def _build_ui(self) -> None:
        self.grid_rowconfigure((0, 1, 2), weight=0)
        self.grid_columnconfigure(0, weight=1)

        title_label = styles.create_title_label(self, "Trafik Paneli")
        title_label.grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))

        self._ip_label = ctk.CTkLabel(
            self,
            text="Local IP: -",
            font=ctk.CTkFont(size=14),
            text_color=styles.get_text_primary(),
        )
        self._ip_label.grid(row=1, column=0, sticky="w", padx=20, pady=(5, 0))

        self._download_label = ctk.CTkLabel(
            self,
            text="Trafik (Download): 0.0 KB/s",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=styles.get_title_color(),
        )
        self._download_label.grid(row=2, column=0, sticky="w", padx=20, pady=(10, 0))

        self._upload_label = ctk.CTkLabel(
            self,
            text="Trafik (Upload): 0.0 KB/s",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=styles.get_text_secondary(),
        )
        self._upload_label.grid(row=3, column=0, sticky="w", padx=20, pady=(5, 15))

    def refresh_theme(self) -> None:
        """Tema değişince renkleri günceller (açık temada ana yazılar koyu)."""
        try:
            self.configure(fg_color=styles.get_card_color())
            self._ip_label.configure(text_color=styles.get_text_primary())
            self._download_label.configure(text_color=styles.get_title_color())
            self._upload_label.configure(text_color=styles.get_text_secondary())
        except Exception:  # noqa: BLE001
            pass

    def _start_monitor(self) -> None:
        try:
            self._monitor = NetworkUsageMonitor(
                interval_seconds=1.0,
                callback=self._handle_sample_from_thread,
            )
            self._monitor.start()
        except Exception as exc:  # noqa: BLE001
            print(f"Error starting NetworkUsageMonitor: {exc}")

    def destroy(self) -> None:  # type: ignore[override]
        if self._monitor:
            self._monitor.stop()
        super().destroy()

    # Thread-safe: monitor thread'den çağrılır
    def _handle_sample_from_thread(self, sample: UsageSample) -> None:
        try:
            self.after(0, self._update_ui_with_sample, sample)
        except Exception as exc:  # noqa: BLE001
            print(f"Error scheduling UsagePanel UI update: {exc}")

    @staticmethod
    def _format_rate(value_kbps: float) -> str:
        """
        Hızı KB/s veya MB/s cinsinden okunabilir stringe çevirir.
        """
        if value_kbps >= 1024.0:
            mb_s = value_kbps / 1024.0
            return f"{mb_s:.2f} MB/s"
        return f"{value_kbps:.1f} KB/s"

    def _update_ui_with_sample(self, sample: UsageSample) -> None:
        try:
            self._ip_label.configure(text=f"Local IP: {sample.local_ip}")

            dl_text = f"Trafik (Download): {self._format_rate(sample.download_kbps)}"
            ul_text = f"Trafik (Upload): {self._format_rate(sample.upload_kbps)}"

            if sample.error:
                dl_text += " (error)"

            self._download_label.configure(text=dl_text)
            self._upload_label.configure(text=ul_text)
        except Exception as exc:  # noqa: BLE001
            print(f"Error updating UsagePanel UI: {exc}")

