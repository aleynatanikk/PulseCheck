# ui/help_dialog.py – Uygulama içi kullanım kılavuzu penceresi

import customtkinter as ctk

from ui import styles

KILAVUZ_METNI = """
Pulse Check Kullanım Kılavuzu

1. Giriş
Pulse Check, internet bağlantınızın stabilitesini ölçmek ve ağ güvenliğinizi denetlemek için geliştirilmiş profesyonel bir analiz aracıdır. Sadece hız testi yapmaz, bağlantının "sağlık" durumunu (Jitter ve Packet Loss) analiz eder.

2. Paneller ve Anlamları

Quality Panel (Kalite Paneli):
  • Latency: İnternetinizin tepki süresidir. 100ms altı idealdir.
  • Jitter: Ping arasındaki dalgalanmadır. Düşük olması bağlantının kararlı olduğunu gösterir.
  • Grafik: Yeşil çizgi kararlı, kırmızı uçlar ise anlık takılmaları (lag) temsil eder.

  Dinamik Hedefleme: Yazılım, sadece sabit bir sunucuyu değil, kullanıcının girdiği herhangi bir Web sitesini analiz edebilir. Bu özellik, yerel ağdaki cihazlar ile global sunucular arasındaki kalite farkını kıyaslamak ve arıza tespiti yapmak amacıyla eklenmiştir.

Analiz Özeti (Analysis Summary):
  • Ortalama Ping ve Maksimum Ping: Son ölçüm penceresinden anlık hesaplanan istatistikler.
  • Kalite Durumu etiketi: Ortalama ping’e göre “Mükemmel / İyi / Zayıf”.
  • Aktif İzleme Uptime: Kaç dakikadır izleme yapıldığını gösterir.

Usage Panel: Bilgisayarınızın ağ kartından geçen anlık trafiği gösterir (speedtest değildir).

3. Renk Kodları
  🟢 Yeşil: Her şey yolunda, bağlantı mükemmel.
  🟡 Sarı: Ağda hafif bir yoğunluk veya gecikme var.
  🔴 Kırmızı: Kritik gecikme veya bağlantı kaybı (Packet Loss) mevcut.

4. Sıkça Sorulan Sorular (SSS)
  Download/Upload neden Speedtest ile aynı değil?
    Usage Panel speedtest yapmaz; bilgisayarınızın ağ kartından geçen anlık trafiği gösterir. Arka plandaki uygulamalar da değeri etkiler.

  Jitter tam olarak nedir?
    Quality Panel’deki jitter, ping sürelerindeki dalgalanmadır (ms). Video/indirme sırasında artması normaldir.

  “Timeout / Packet Loss” neden görünüyor?
    Hedef sunucuya ping yanıtı gelmediğinde veya bağlantı kısa süreli koptuğunda oluşur. Wi‑Fi çekim, yoğunluk ve hedef sunucu etkiler.

  Grafik neden kırmızıya dönüyor?
    Gecikme 100ms eşiğini geçtiğinde sistem sizi görsel olarak uyarır.

  Kalite Durumu etiketi neden hemen değişmiyor?
    Etiket, son ölçüm penceresindeki ortalama ping’e göre hesaplanır; birkaç ölçümün toplanması gerekebilir.
"""


def show_help_dialog(parent) -> None:
    """Küçük bir Toplevel pencerede kullanım kılavuzunu gösterir."""
    win = ctk.CTkToplevel(parent)
    win.title("Yardım – Pulse Check")
    win.geometry("440x420")
    win.minsize(380, 360)
    win.configure(fg_color=styles.get_background_color())

    baslik = ctk.CTkLabel(
        win,
        text="Pulse Check Kullanım Kılavuzu",
        font=ctk.CTkFont(size=16, weight="bold"),
        text_color=styles.get_accent_color(),
    )
    baslik.pack(pady=(14, 8))

    cerceve = ctk.CTkFrame(win, fg_color=styles.get_card_color(), corner_radius=10)
    cerceve.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    textbox = ctk.CTkTextbox(
        cerceve,
        font=ctk.CTkFont(size=styles.body_font_size()),
        text_color=styles.get_text_primary(),
        fg_color="transparent",
        wrap="word",
    )
    textbox.pack(fill="both", expand=True, padx=12, pady=12)
    textbox.insert("1.0", KILAVUZ_METNI.strip())
    textbox.configure(state="disabled")

    win.transient(parent)
    win.focus_force()
