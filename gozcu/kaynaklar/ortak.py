"""Kaynakların ortak kullandığı yardımcılar."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

from gozcu import ayarlar

ISTANBUL = ZoneInfo("Europe/Istanbul")


class KaynakHatasi(Exception):
    """Bir kaynaktan veri alınamadığında ya da veri ayrıştırılamadığında fırlatılır."""


def indir(url: str, parametreler: dict | None = None) -> requests.Response:
    """Adresi indirir; ağ hatalarını KaynakHatasi'na çevirir."""
    try:
        yanit = requests.get(
            url,
            params=parametreler,
            timeout=ayarlar.ZAMAN_ASIMI,
            headers={"User-Agent": ayarlar.KULLANICI_ARACISI},
        )
        yanit.raise_for_status()
        return yanit
    except requests.RequestException as hata:
        raise KaynakHatasi(f"{url} indirilemedi: {hata}") from hata


def sayiya_cevir(deger) -> float | None:
    """Kaynaktan gelen değeri sayıya çevirir.

    Hem 51.0051 gibi sayıları hem de "6.200,51" ya da "%0,01" gibi
    Türkçe biçimli metinleri kabul eder. Boş veya geçersizse None döner.
    """
    if deger is None:
        return None
    if isinstance(deger, (int, float)):
        return float(deger)
    metin = str(deger).strip().replace("%", "").replace(" ", "")
    if not metin:
        return None
    # Türkçe biçim: binlik ayırıcı nokta, ondalık ayırıcı virgül
    if "," in metin:
        metin = metin.replace(".", "").replace(",", ".")
    try:
        return float(metin)
    except ValueError:
        return None


def simdi_utc() -> datetime:
    """Şu anki zamanı saniye hassasiyetinde, UTC olarak verir."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def istanbuldan_utc(yerel: datetime) -> datetime:
    """İstanbul saatiyle verilmiş zamanı UTC'ye çevirir."""
    return yerel.replace(tzinfo=ISTANBUL).astimezone(timezone.utc)
