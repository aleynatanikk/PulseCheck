import customtkinter as ctk

from config import settings


def get_hover_accent() -> str:
    return settings.HOVER_ACCENT


def get_hover_secondary() -> str:
    return settings.HOVER_SECONDARY


def get_text_primary() -> str:
    return settings.TEXT_PRIMARY


def get_text_secondary() -> str:
    return settings.TEXT_SECONDARY


def get_title_color() -> str:
    return settings.ACCENT_COLOR


def get_button_text_on_accent() -> str:
    return settings.TEXT_PRIMARY


def get_entry_bg() -> str:
    return settings.CARD_COLOR


def get_entry_text() -> str:
    return settings.TEXT_PRIMARY


def get_placeholder_text_color() -> str:
    return settings.TEXT_SECONDARY


def get_chart_bg() -> str:
    return "#101010"


def apply_global_theme() -> None:
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")


def get_background_color() -> str:
    return settings.BACKGROUND_COLOR


def get_card_color() -> str:
    return settings.CARD_COLOR


def get_accent_color() -> str:
    return settings.ACCENT_COLOR


def create_title_label(parent, text: str):
    return ctk.CTkLabel(
        parent,
        text=text,
        font=ctk.CTkFont(size=title_font_size(), weight="bold"),
        text_color=get_title_color(),
    )


def create_placeholder_label(parent, text: str = "Coming soon..."):
    return ctk.CTkLabel(
        parent,
        text=text,
        font=ctk.CTkFont(size=14),
        text_color=get_text_secondary(),
    )


def body_font_size() -> int:
    """Madde 2.3: Tüm ekranlarda okunabilir gövde font boyutu."""
    return 13


def title_font_size() -> int:
    """Panel/diyalog başlık font boyutu."""
    return 18

