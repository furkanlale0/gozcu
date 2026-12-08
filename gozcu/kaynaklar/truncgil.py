"""Serbest piyasa döviz ve altın fiyatları.

Kaynak: https://finans.truncgil.com/v4/today.json
Altın (gram, çeyrek, yarım, tam, ons) ve gümüş fiyatları buradan alınır.
"""

from datetime import datetime

from gozcu import ayarlar
from gozcu.kaynaklar.ortak import KaynakHatasi, indir, istanbuldan_utc, sayiya_cevir, simdi_utc
from gozcu.modeller import Fiyat

KAYNAK_ADI = "truncgil"


def getir() -> list[Fiyat]:
    """Truncgil'den güncel fiyatları indirip ayrıştırır."""
    yanit = indir(ayarlar.TRUNCGIL_URL)
    try:
        veri = yanit.json()
    except ValueError as hata:
        raise KaynakHatasi(f"Truncgil yanıtı JSON değil: {hata}") from hata
    return ayristir(veri)


def ayristir(veri: dict, kalemler: dict[str, str] | None = None) -> list[Fiyat]:
    """Truncgil JSON'unu Fiyat listesine çevirir."""
    kalemler = kalemler or ayarlar.TRUNCGIL_KALEMLER
    if not isinstance(veri, dict):
        raise KaynakHatasi("Truncgil verisi beklenen biçimde değil")

    # Güncelleme zamanı "2026-12-08 01:05:01" biçiminde, İstanbul saatiyle gelir
    zaman = simdi_utc()
    guncelleme = veri.get("Update_Date")
    if guncelleme:
        try:
            zaman = istanbuldan_utc(datetime.strptime(guncelleme, "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            pass  # Biçim değişmişse toplama zamanını kullanırız

    fiyatlar = []
    for anahtar, varlik in kalemler.items():
        kalem = veri.get(anahtar)
        if not isinstance(kalem, dict):
            continue
        satis = sayiya_cevir(kalem.get("Selling"))
        if satis is None or satis <= 0:  # boş ya da 0 gelen fiyat geçersizdir
            continue
        fiyatlar.append(
            Fiyat(
                varlik=varlik,
                alis=sayiya_cevir(kalem.get("Buying")),
                satis=satis,
                kaynak=KAYNAK_ADI,
                zaman=zaman,
                degisim_yuzde=sayiya_cevir(kalem.get("Change")),
            )
        )
    return fiyatlar
