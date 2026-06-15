from typing import Optional

import customtkinter as ctk

from logic.logger_service import LogEvent, get_logger
from ui import styles


class LogPanel(ctk.CTkFrame):
    """
    Uygulama olay günlüğünü gösteren panel.
    LoggerService'e abone olur ve gelen logları ekrana yansıtır.
    """

    def __init__(self, master=None, **kwargs):
        super().__init__(
            master,
            corner_radius=15,
            fg_color=styles.get_card_color(),
            **kwargs,
        )

        self._logger = get_logger()
        self._subscription_registered = False

        self._build_ui()
        self._subscribe()

    def _build_ui(self) -> None:
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        title_label = styles.create_title_label(self, "Log Panel")
        title_label.grid(row=0, column=0, sticky="w", padx=20, pady=(15, 5))

        self._textbox = ctk.CTkTextbox(
            self,
            fg_color="#101010",
            text_color=styles.get_text_primary(),
            font=ctk.CTkFont(size=styles.body_font_size()),
            state="disabled",
            wrap="word",
        )
        self._textbox.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

    def refresh_theme(self) -> None:
        """Tema değişince renkleri günceller."""
        try:
            self.configure(fg_color=styles.get_card_color())
            self._textbox.configure(
                text_color=styles.get_text_primary(),
                fg_color="#101010",
            )
        except Exception:  # noqa: BLE001
            pass

    def _subscribe(self) -> None:
        if self._subscription_registered:
            return
        try:
            self._logger.subscribe(self._handle_log_event_from_logger)
            self._subscription_registered = True
        except Exception as exc:  # noqa: BLE001
            print(f"Error subscribing to LoggerService: {exc}")

    def destroy(self) -> None:  # type: ignore[override]
        if self._subscription_registered:
            try:
                self._logger.unsubscribe(self._handle_log_event_from_logger)
            except Exception as exc:  # noqa: BLE001
                print(f"Error unsubscribing from LoggerService: {exc}")
        super().destroy()

    # LoggerService farklı threadlerden çağırabilir; UI güncellemesini ana threade taşıyoruz.
    def _handle_log_event_from_logger(self, event: LogEvent) -> None:
        try:
            self.after(0, self._append_log_to_textbox, event)
        except Exception as exc:  # noqa: BLE001
            print(f"Error scheduling log append: {exc}")

    def _append_log_to_textbox(self, event: LogEvent) -> None:
        try:
            self._textbox.configure(state="normal")

            line = event.format_for_display() + "\n"
            if event.level == "SUCCESS":
                tag = "success"
                if "success" not in self._textbox.tag_names():
                    self._textbox.tag_config("success", foreground=styles.get_accent_color())
                self._textbox.insert("end", line, tag)
            elif event.level in {"ERROR", "WARNING"}:
                tag = "alert"
                if "alert" not in self._textbox.tag_names():
                    self._textbox.tag_config("alert", foreground="#ff4c4c")
                self._textbox.insert("end", line, tag)
            else:
                self._textbox.insert("end", line)

            self._textbox.see("end")
            self._textbox.configure(state="disabled")
        except Exception as exc:  # noqa: BLE001
            print(f"Error appending log to textbox: {exc}")

