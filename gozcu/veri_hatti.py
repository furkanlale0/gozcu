"""Veri hattı: topla -> kaydet -> alarmları kontrol et.

Bir kaynak hata verirse diğerleri çalışmaya devam eder; hata,
toplama_kayitlari tablosuna ve log dosyasına yazılır.
"""

import logging
import sqlite3
from dataclasses import dataclass, field

from gozcu import alarm, veritabani
from gozcu.kaynaklar import KAYNAKLAR
from gozcu.kaynaklar.ortak import KaynakHatasi, simdi_utc

log = logging.getLogger("gozcu")


@dataclass
class HatSonucu:
    """Bir hat çalıştırmasının özeti."""

    gelen: int = 0
    yeni: int = 0
    hatalar: dict[str, str] = field(default_factory=dict)
    tetiklenen_alarm: int = 0


def calistir(baglanti: sqlite3.Connection, kaynaklar: dict | None = None) -> HatSonucu:
    """Tüm kaynaklardan veriyi toplar, kaydeder ve alarmları kontrol eder."""
    kaynaklar = kaynaklar if kaynaklar is not None else KAYNAKLAR
    sonuc = HatSonucu()
    toplama_zamani = simdi_utc()

    for ad, getir in kaynaklar.items():
        try:
            fiyatlar = getir()
        except KaynakHatasi as hata:
            log.error("%s kaynağı başarısız: %s", ad, hata)
            sonuc.hatalar[ad] = str(hata)
            veritabani.toplama_kaydi_ekle(baglanti, toplama_zamani, ad, "hata", hata=str(hata))
            continue

        yeni = veritabani.fiyatlari_kaydet(baglanti, fiyatlar, toplama_zamani)
        veritabani.toplama_kaydi_ekle(baglanti, toplama_zamani, ad, "basarili", len(fiyatlar), yeni)
        log.info("%s: %d fiyat geldi, %d yeni kayıt", ad, len(fiyatlar), yeni)
        sonuc.gelen += len(fiyatlar)
        sonuc.yeni += yeni

    sonuc.tetiklenen_alarm = len(alarm.kontrol_et(baglanti))
    return sonuc
