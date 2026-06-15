import sys
import traceback
from pathlib import Path

import customtkinter as ctk

from config import settings
from logic.logger_service import get_logger
from ui import styles
from ui.help_dialog import show_help_dialog
from ui.log_panel import LogPanel
from ui.analysis_summary_panel import AnalysisSummaryPanel
from ui.quality_panel import QualityPanel
from ui.usage_panel import UsagePanel


def global_exception_hook(exc_type, exc_value, exc_traceback):
    """
    Uygulama genelinde yakalanamayan hataları loglamak için genel exception hook.
    Şimdilik konsola basıyor; ileride log dosyasına ve Log Panel'e entegre edilecek.
    """
    error_message = "".join(
        traceback.format_exception(exc_type, exc_value, exc_traceback)
    )
    print("UNHANDLED EXCEPTION:", error_message)


sys.excepthook = global_exception_hook


class PulseCheckApp(ctk.CTk):
    def __init__(self):
        try:
            super().__init__()
            self._logger = get_logger()
            self._configure_theme()
            self._configure_window()
            self._create_layout()
            # Uygulama açılış mesajı
            self._logger.log_info("Pulse Check Sistemi Aktif")
        except Exception as exc:
            print(f"Initialization error in PulseCheckApp: {exc}")
            traceback.print_exc()
            # Başlatma başarısızsa pencereyi kapat
            self.destroy()

    def _configure_theme(self) -> None:
        """Tema ve arka plan ayarlarını yapar."""
        try:
            styles.apply_global_theme()
            self.configure(fg_color=styles.get_background_color())
        except Exception as exc:
            print(f"Error while configuring theme: {exc}")
            traceback.print_exc()

    def _configure_window(self) -> None:
        """Ana pencere ayarları."""
        try:
            self.title(settings.APP_TITLE)

            geometry_str = f"{settings.WINDOW_WIDTH}x{settings.WINDOW_HEIGHT}"
            self.geometry(geometry_str)
            self.minsize(settings.WINDOW_MIN_WIDTH, settings.WINDOW_MIN_HEIGHT)

            # Üst şerit (Yardım) + 2x2 grid + altında rapor butonu
            self.grid_rowconfigure(0, weight=0)
            self.grid_rowconfigure(1, weight=1)
            self.grid_rowconfigure(2, weight=1)
            self.grid_rowconfigure(3, weight=0)
            self.grid_columnconfigure(0, weight=1)
            self.grid_columnconfigure(1, weight=1)
        except Exception as exc:
            print(f"Error while configuring window: {exc}")
            traceback.print_exc()

    def _create_panel_frame(self, parent, title: str):
        """
        Ortak panel görünümü için yardımcı fonksiyon.
        İleride BasePanel sınıfına taşınacak.
        """
        try:
            frame = ctk.CTkFrame(
                parent,
                corner_radius=15,
                fg_color=styles.get_card_color(),
            )
            frame.grid_propagate(False)

            title_label = styles.create_title_label(frame, title)
            title_label.pack(anchor="w", padx=20, pady=(15, 5))

            content_label = styles.create_placeholder_label(frame)
            content_label.pack(expand=True)

            return frame
        except Exception as exc:
            print(f"Error while creating panel '{title}': {exc}")
            traceback.print_exc()
            return None

    def _create_layout(self) -> None:
        """2x2 kart düzeni oluşturan ana layout fonksiyonu."""
        try:
            # Üst: Yardım (?) butonu sağda (sadece koyu mod)
            top_bar = ctk.CTkFrame(self, fg_color="transparent")
            top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=15, pady=(10, 0))
            top_bar.grid_columnconfigure(0, weight=1)
            help_btn = ctk.CTkButton(
                top_bar,
                text="?",
                width=36,
                height=32,
                command=lambda: show_help_dialog(self),
                fg_color=styles.get_card_color(),
                hover_color=styles.get_hover_secondary(),
                corner_radius=12,
                font=ctk.CTkFont(size=16, weight="bold"),
                border_width=1,
                border_color=styles.get_accent_color(),
                text_color=styles.get_accent_color(),
            )
            help_btn.grid(row=0, column=1, sticky="e", padx=(0, 20))

            # Quality Panel (1, 0)
            quality_container = ctk.CTkFrame(self, fg_color="transparent")
            quality_container.grid(row=1, column=0, padx=15, pady=15, sticky="nsew")
            quality_container.grid_rowconfigure(0, weight=1)
            quality_container.grid_columnconfigure(0, weight=1)

            self._quality_panel = QualityPanel(quality_container)
            self._quality_panel.grid(row=0, column=0, sticky="nsew")

            # Analysis Summary Panel (1, 1)
            analysis_container = ctk.CTkFrame(self, fg_color="transparent")
            analysis_container.grid(row=1, column=1, padx=15, pady=15, sticky="nsew")
            analysis_container.grid_rowconfigure(0, weight=1)
            analysis_container.grid_columnconfigure(0, weight=1)

            analysis_panel = AnalysisSummaryPanel(
                analysis_container,
                quality_panel=self._quality_panel,
            )
            analysis_panel.grid(row=0, column=0, sticky="nsew")
            self._analysis_panel = analysis_panel

            # Usage Panel (2, 0)
            usage_container = ctk.CTkFrame(self, fg_color="transparent")
            usage_container.grid(row=2, column=0, padx=15, pady=15, sticky="nsew")
            usage_container.grid_rowconfigure(0, weight=1)
            usage_container.grid_columnconfigure(0, weight=1)

            usage_panel = UsagePanel(usage_container)
            usage_panel.grid(row=0, column=0, sticky="nsew")
            self._usage_panel = usage_panel

            # Log Panel (2, 1)
            log_container = ctk.CTkFrame(self, fg_color="transparent")
            log_container.grid(row=2, column=1, padx=15, pady=15, sticky="nsew")
            log_container.grid_rowconfigure(0, weight=1)
            log_container.grid_columnconfigure(0, weight=1)

            log_panel = LogPanel(log_container)
            log_panel.grid(row=0, column=0, sticky="nsew")
            self._log_panel = log_panel

            # Alt: Raporu Dışa Aktar butonu
            footer = ctk.CTkFrame(self, fg_color="transparent")
            footer.grid(row=3, column=0, columnspan=2, sticky="ew", padx=15, pady=(0, 15))
            footer.grid_columnconfigure(0, weight=1)
            self._export_btn = ctk.CTkButton(
                footer,
                text="Raporu Dışa Aktar (TXT)",
                command=self._export_report,
                fg_color=styles.get_accent_color(),
                hover_color=styles.get_hover_accent(),
                height=48,
                corner_radius=16,
                font=ctk.CTkFont(size=16, weight="bold"),
                text_color=styles.get_button_text_on_accent(),
                border_width=1,
                border_color="#000000",
            )
            self._export_btn.grid(row=0, column=0, sticky="ew", padx=20)
        except Exception as exc:
            print(f"Error while creating layout: {exc}")
            traceback.print_exc()

    def _export_report(self) -> None:
        """Quality verileri, son 20 log ve analiz özetini pulse_report_TARİH.txt olarak kaydeder."""
        try:
            from datetime import datetime
            now = datetime.now()
            # Raporu, uygulamanın bulunduğu klasöre kaydet:
            # - PyInstaller vb. ile paketlendiyse: .exe'nin yanına
            # - Script olarak çalışıyorsa: main.py'nin yanına
            if getattr(sys, "frozen", False):
                base_dir = Path(sys.executable).resolve().parent
            else:
                base_dir = Path(__file__).resolve().parent

            reports_dir = base_dir / "Raporlar"
            reports_dir.mkdir(parents=True, exist_ok=True)

            report_filename = now.strftime("pulse_report_%Y-%m-%d_%H-%M-%S.txt")
            report_path = reports_dir / report_filename
            # Madde 3.2: Veri doğruluğu – rapor verilerinin başına Doğrulanmış Veri ibaresi
            lines = [
                "=" * 60,
                "Doğrulanmış Veri",
                "=" * 60,
                "",
                "PULSE CHECK - RAPOR",
                now.strftime("%Y-%m-%d %H:%M:%S"),
                "=" * 60,
                "",
                "--- QUALITY PANEL (Anlık + İstatistik) ---",
                self._quality_panel.get_ping_stats_for_report(),
                "",
                "--- LOG (Son 20 Kayıt) ---",
            ]
            history = self._logger.get_log_history()
            for ev in history[-20:]:
                lines.append(ev.format_for_display())
            lines.extend([
                "",
                "--- ANALİZ ÖZETİ (TÜM SÜRE) ---",
                self._analysis_panel.get_analysis_summary_for_report(),
                "",
                "=" * 60,
            ])
            with open(report_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self._logger.log_success("Rapor başarıyla oluşturuldu!")
        except Exception as exc:  # noqa: BLE001
            self._logger.log_error(f"Rapor dışa aktarma hatası: {exc}")
            traceback.print_exc()


def main() -> None:
    try:
        app = PulseCheckApp()
        app.mainloop()
    except Exception as exc:
        print(f"Fatal error in main(): {exc}")
        traceback.print_exc()


if __name__ == "__main__":
    main()

