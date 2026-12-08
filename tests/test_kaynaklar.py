"""Kaynak ayrıştırıcılarının testleri (internete çıkmadan, örnek verilerle)."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gozcu.kaynaklar import coingecko, tcmb, truncgil
from gozcu.kaynaklar.ortak import KaynakHatasi, sayiya_cevir

ORNEK = Path(__file__).parent / "ornek_veri"


def test_sayiya_cevir_farkli_bicimler():
    assert sayiya_cevir(51.0051) == 51.0051
    assert sayiya_cevir("6.200,51") == 6200.51
    assert sayiya_cevir("%0,35") == 0.35
    assert sayiya_cevir("51.0205") == 51.0205
    assert sayiya_cevir("") is None
    assert sayiya_cevir(None) is None
    assert sayiya_cevir("yok") is None


def test_tcmb_ayristir():
    fiyatlar = tcmb.ayristir((ORNEK / "tcmb.xml").read_bytes(), dovizler=["USD", "EUR", "JPY", "XDR"])
    sozluk = {f.varlik: f for f in fiyatlar}

    assert set(sozluk) == {"USD", "EUR", "JPY"}  # XDR'nin satış fiyatı boş, atlanmalı
    assert sozluk["USD"].satis == 51.0205
    assert sozluk["USD"].alis == 50.9287
    assert sozluk["JPY"].satis == pytest.approx(0.3303)  # 100 birim üzerinden gelir
    # Bülten 07.12.2026 15:30 İstanbul = 12:30 UTC
    assert sozluk["USD"].zaman == datetime(2026, 12, 7, 12, 30, tzinfo=timezone.utc)
    assert all(f.kaynak == "tcmb" for f in fiyatlar)


def test_tcmb_bozuk_xml_hata_verir():
    with pytest.raises(KaynakHatasi):
        tcmb.ayristir(b"<bozuk")


def test_truncgil_ayristir():
    veri = json.loads((ORNEK / "truncgil.json").read_text(encoding="utf-8"))
    fiyatlar = truncgil.ayristir(veri)
    sozluk = {f.varlik: f for f in fiyatlar}

    assert sozluk["GRAM_ALTIN"].satis == 6200.51
    assert sozluk["CEYREK_ALTIN"].alis == 10130
    assert sozluk["GRAM_GUMUS"].satis == 78.45          # Türkçe metin biçimi
    assert sozluk["GRAM_GUMUS"].degisim_yuzde == 0.35
    assert "XU100" not in sozluk                       # ayarlarda olmayan kalem alınmaz
    assert "YARIM_ALTIN" not in sozluk                 # 0 gelen fiyat atlanmalı
    assert "TAM_ALTIN" not in sozluk                   # veride olmayan kalem sorun çıkarmaz
    # 2026-12-08 01:05:01 İstanbul = 2026-12-07 22:05:01 UTC
    assert sozluk["USD"].zaman == datetime(2026, 12, 7, 22, 5, 1, tzinfo=timezone.utc)


def test_coingecko_ayristir():
    veri = json.loads((ORNEK / "coingecko.json").read_text(encoding="utf-8"))
    fiyatlar = coingecko.ayristir(veri)
    sozluk = {f.varlik: f for f in fiyatlar}

    assert set(sozluk) == {"BTC", "ETH", "SOL"}
    assert sozluk["BTC"].satis == 4512345.67
    assert sozluk["BTC"].alis is None
    assert sozluk["ETH"].degisim_yuzde == -0.5123
    assert sozluk["BTC"].zaman == datetime.fromtimestamp(1796710800, tz=timezone.utc)


def test_beklenmeyen_bicim_hata_verir():
    with pytest.raises(KaynakHatasi):
        truncgil.ayristir(["liste", "değil", "sözlük"])
    with pytest.raises(KaynakHatasi):
        coingecko.ayristir("metin")


def test_turkce_sayi_bicimi():
    from gozcu.bicim import tl
    assert tl(12345.678) == "12.345,6780"
    assert tl(51.0205, 2) == "51,02"
    assert tl(None) == "-"
