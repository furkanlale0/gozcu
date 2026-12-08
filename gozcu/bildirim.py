"""Alarm bildirimleri.

Her alarm konsola ve log dosyasına yazılır. İsteğe bağlı olarak
Telegram'a da gönderilebilir: bunun için iki ortam değişkeni tanımlayın:
  GOZCU_TELEGRAM_TOKEN   -> BotFather'dan alınan bot anahtarı
  GOZCU_TELEGRAM_SOHBET  -> mesajın gideceği sohbet numarası (chat id)
"""

import logging
import os

import requests

log = logging.getLogger("gozcu")


def gonder(mesaj: str) -> None:
    """Bildirimi tüm açık kanallara gönderir."""
    print(f"\n[ALARM] {mesaj}\n")
    log.warning("ALARM: %s", mesaj)
    _telegrama_gonder(mesaj)


def _telegrama_gonder(mesaj: str) -> None:
    token = os.environ.get("GOZCU_TELEGRAM_TOKEN")
    sohbet = os.environ.get("GOZCU_TELEGRAM_SOHBET")
    if not token or not sohbet:
        return  # Telegram ayarlanmamış, sessizce geç
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": sohbet, "text": f"Gözcü: {mesaj}"},
            timeout=10,
        ).raise_for_status()
    except requests.RequestException as hata:
        log.error("Telegram bildirimi gönderilemedi: %s", hata)
