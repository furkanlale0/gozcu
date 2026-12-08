"""TCMB gösterge niteliğindeki resmi döviz kurları.

Kaynak: https://www.tcmb.gov.tr/kurlar/today.xml
TCMB kurları iş günlerinde saat 15:30'da bir kez yayımlar; bu yüzden
gün içinde kaç kez toplanırsa toplansın aynı bülten tek kayıt olur.
"""

import xml.etree.ElementTree as ET
from datetime import datetime

from gozcu import ayarlar
from gozcu.kaynaklar.ortak import KaynakHatasi, indir, istanbuldan_utc, sayiya_cevir
from gozcu.modeller import Fiyat

KAYNAK_ADI = "tcmb"


def getir() -> list[Fiyat]:
    """TCMB'den bugünkü kurları indirip ayrıştırır."""
    yanit = indir(ayarlar.TCMB_URL)
    return ayristir(yanit.content)


def ayristir(xml_verisi: bytes | str, dovizler: list[str] | None = None) -> list[Fiyat]:
    """TCMB XML bültenini Fiyat listesine çevirir."""
    dovizler = dovizler or ayarlar.TCMB_DOVIZLER
    try:
        kok = ET.fromstring(xml_verisi)
    except ET.ParseError as hata:
        raise KaynakHatasi(f"TCMB XML'i okunamadı: {hata}") from hata

    # Bülten tarihi kök etikette "07.12.2026" biçiminde gelir; saat 15:30 kabul edilir
    tarih_metni = kok.attrib.get("Tarih")
    if not tarih_metni:
        raise KaynakHatasi("TCMB bülteninde tarih bilgisi yok")
    bulten_zamani = istanbuldan_utc(datetime.strptime(tarih_metni + " 15:30", "%d.%m.%Y %H:%M"))

    fiyatlar = []
    for doviz in kok.findall("Currency"):
        kod = doviz.attrib.get("CurrencyCode") or doviz.attrib.get("Kod")
        if kod not in dovizler:
            continue

        birim = sayiya_cevir(doviz.findtext("Unit")) or 1  # JPY gibi kurlar 100 birim üzerinden gelir
        alis = sayiya_cevir(doviz.findtext("ForexBuying"))
        satis = sayiya_cevir(doviz.findtext("ForexSelling"))
        if satis is None or satis <= 0:  # boş ya da 0 gelen fiyat geçersizdir
            continue  # Satış fiyatı yoksa bu kaydı atlıyoruz

        fiyatlar.append(
            Fiyat(
                varlik=kod,
                alis=alis / birim if alis is not None else None,
                satis=satis / birim,
                kaynak=KAYNAK_ADI,
                zaman=bulten_zamani,
            )
        )
    return fiyatlar
