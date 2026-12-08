"""Kripto para fiyatları (TL cinsinden).

Kaynak: CoinGecko ücretsiz "simple/price" uç noktası (anahtar gerektirmez).
"""

from datetime import datetime, timezone

from gozcu import ayarlar
from gozcu.kaynaklar.ortak import KaynakHatasi, indir, sayiya_cevir, simdi_utc
from gozcu.modeller import Fiyat

KAYNAK_ADI = "coingecko"


def getir() -> list[Fiyat]:
    """CoinGecko'dan seçili kriptoların TL fiyatlarını indirip ayrıştırır."""
    parametreler = {
        "ids": ",".join(ayarlar.COINGECKO_KRIPTOLAR),
        "vs_currencies": "try",
        "include_24hr_change": "true",
        "include_last_updated_at": "true",
    }
    yanit = indir(ayarlar.COINGECKO_URL, parametreler)
    try:
        veri = yanit.json()
    except ValueError as hata:
        raise KaynakHatasi(f"CoinGecko yanıtı JSON değil: {hata}") from hata
    return ayristir(veri)


def ayristir(veri: dict, kriptolar: dict[str, str] | None = None) -> list[Fiyat]:
    """CoinGecko JSON'unu Fiyat listesine çevirir."""
    kriptolar = kriptolar or ayarlar.COINGECKO_KRIPTOLAR
    if not isinstance(veri, dict):
        raise KaynakHatasi("CoinGecko verisi beklenen biçimde değil")

    fiyatlar = []
    for kimlik, varlik in kriptolar.items():
        kalem = veri.get(kimlik)
        if not isinstance(kalem, dict):
            continue
        satis = sayiya_cevir(kalem.get("try"))
        if satis is None or satis <= 0:  # boş ya da 0 gelen fiyat geçersizdir
            continue

        # Kaynağın son güncelleme zamanı (Unix saniyesi) varsa onu kullanırız
        zaman = simdi_utc()
        if kalem.get("last_updated_at"):
            zaman = datetime.fromtimestamp(int(kalem["last_updated_at"]), tz=timezone.utc)

        fiyatlar.append(
            Fiyat(
                varlik=varlik,
                alis=None,  # CoinGecko tek fiyat verir
                satis=satis,
                kaynak=KAYNAK_ADI,
                zaman=zaman,
                degisim_yuzde=sayiya_cevir(kalem.get("try_24h_change")),
            )
        )
    return fiyatlar
