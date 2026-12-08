"""Gözcü'nün veri modelleri.

Bütün kaynaklardan gelen veri, ayrıştırıldıktan sonra tek bir ortak
biçime (Fiyat) dönüştürülür. Böylece veritabanı ve alarm katmanı
verinin hangi kaynaktan geldiğini bilmek zorunda kalmaz.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Fiyat:
    """Bir varlığın belirli bir andaki fiyatı (TL cinsinden)."""

    varlik: str          # Örn: "USD", "GRAM_ALTIN", "BTC"
    alis: float | None   # Alış fiyatı (bazı kaynaklar vermez)
    satis: float         # Satış fiyatı; alarmlar bu değere bakar
    kaynak: str          # Örn: "tcmb", "truncgil", "coingecko"
    zaman: datetime      # Kaynağın verdiği zaman (yoksa toplama zamanı), UTC
    degisim_yuzde: float | None = None  # Kaynağın bildirdiği günlük % değişim


@dataclass
class Alarm:
    """Kullanıcının tanımladığı eşik kuralı."""

    id: int
    varlik: str
    yon: str          # "ustune" (eşiğin üstüne çıkınca) veya "altina"
    esik: float
    aktif: bool
    olusturma: str


# Alarm yönleri için izin verilen değerler
YONLER = ("ustune", "altina")
