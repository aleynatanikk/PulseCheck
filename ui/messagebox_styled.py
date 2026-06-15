# ui/messagebox_styled.py – Tema ile uyumlu uyarı mesaj kutusu (Checklist Madde 2.4)

import customtkinter as ctk

from ui import styles

# Uyarı başlık rengi (koyu mod)
WARNING_TITLE_COLOR = "#f0c040"


def show_warning(parent, title: str, message: str) -> None:
    """
    Şık, tema uyumlu uyarı mesaj kutusu.
    Log'a ek olarak kullanıcı hatalarında / ağ taraması hatalarında ekranda gösterilir.
    """
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("440x240")
    win.minsize(380, 200)
    win.configure(fg_color=styles.get_background_color())
    win.transient(parent)

    # Üst şerit: ikon + başlık
    header = ctk.CTkFrame(win, fg_color="transparent")
    header.pack(fill="x", padx=24, pady=(24, 12))
    lbl_icon = ctk.CTkLabel(
        header,
        text="⚠",
        font=ctk.CTkFont(size=28),
        text_color=WARNING_TITLE_COLOR,
    )
    lbl_icon.pack(side="left", padx=(0, 12))
    lbl_title = ctk.CTkLabel(
        header,
        text=title,
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=WARNING_TITLE_COLOR,
    )
    lbl_title.pack(side="left", fill="x", expand=True)

    # Mesaj kutusu: yuvarlatılmış, ferah padding, ince sol çizgi vurgusu
    msg_frame = ctk.CTkFrame(
        win,
        fg_color=styles.get_card_color(),
        corner_radius=12,
        border_width=1,
        border_color=styles.get_accent_color(),
    )
    msg_frame.pack(fill="both", expand=True, padx=24, pady=(0, 20))
    lbl_msg = ctk.CTkLabel(
        msg_frame,
        text=message,
        font=ctk.CTkFont(size=14),
        text_color=styles.get_text_primary(),
        wraplength=360,
        justify="left",
        anchor="w",
    )
    lbl_msg.pack(padx=24, pady=24, anchor="w", fill="x")

    def on_ok() -> None:
        win.destroy()

    btn_ok = ctk.CTkButton(
        win,
        text="Tamam",
        command=on_ok,
        fg_color=styles.get_accent_color(),
        hover_color=styles.get_hover_accent(),
        text_color=styles.get_button_text_on_accent(),
        width=140,
        height=40,
        corner_radius=10,
        font=ctk.CTkFont(size=14, weight="bold"),
    )
    btn_ok.pack(pady=(0, 24))

    win.focus_force()
    win.grab_set()
    win.wait_window()
