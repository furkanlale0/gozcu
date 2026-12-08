"""Veritabanı, veri hattı ve alarm testleri (bellek içi veritabanıyla)."""

from datetime import datetime, timedelta, timezone

import pytest

from gozcu import alarm, veri_hatti, veritabani
from gozcu.kaynaklar.ortak import KaynakHatasi
from gozcu.modeller import Fiyat


def _simdi():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _fiyat(varlik="USD", satis=51.0, kaynak="test", zaman=None):
    return Fiyat(varlik=varlik, alis=satis - 0.1, satis=satis, kaynak=kaynak, zaman=zaman or _simdi())


@pytest.fixture
def baglanti():
    b = veritabani.baglan(":memory:")
    yield b
    b.close()


def test_ayni_veri_iki_kez_yazilmaz(baglanti):
    zaman = _simdi()
    fiyatlar = [_fiyat("USD", 51.0, zaman=zaman), _fiyat("EUR", 55.0, zaman=zaman)]

    assert veritabani.fiyatlari_kaydet(baglanti, fiyatlar, zaman) == 2
    assert veritabani.fiyatlari_kaydet(baglanti, fiyatlar, zaman) == 0  # tekrar çalıştırma güvenli
    assert baglanti.execute("SELECT COUNT(*) FROM fiyatlar").fetchone()[0] == 2


def test_son_fiyat_en_guncel_kaydi_doner(baglanti):
    simdi = _simdi()
    veritabani.fiyatlari_kaydet(baglanti, [
        _fiyat("USD", 50.0, "tcmb", simdi - timedelta(hours=5)),
        _fiyat("USD", 51.5, "truncgil", simdi),
    ], simdi)

    son = veritabani.son_fiyat(baglanti, "USD")
    assert son["satis"] == 51.5 and son["kaynak"] == "truncgil"
    assert len(veritabani.son_fiyatlar(baglanti)) == 2  # kaynak başına bir satır


def test_gunluk_ozet(baglanti):
    simdi = _simdi()
    veritabani.fiyatlari_kaydet(baglanti, [
        _fiyat("BTC", 100.0, zaman=simdi - timedelta(minutes=30)),
        _fiyat("BTC", 120.0, zaman=simdi - timedelta(minutes=20)),
        _fiyat("BTC", 110.0, zaman=simdi - timedelta(minutes=10)),
    ], simdi)

    ozet = veritabani.gunluk_ozet(baglanti, "BTC")
    son_gun = ozet[-1]
    assert son_gun["kapanis"] == 110.0
    assert max(g["en_yuksek"] for g in ozet) == 120.0
    assert sum(g["olcum"] for g in ozet) == 3


@pytest.mark.parametrize("yon,esik,fiyat,beklenen", [
    ("ustune", 52.0, 52.0, True),
    ("ustune", 52.0, 51.9, False),
    ("altina", 6000.0, 5999.0, True),
    ("altina", 6000.0, 6000.5, False),
])
def test_esik_asildi_mi(yon, esik, fiyat, beklenen):
    from gozcu.modeller import Alarm
    a = Alarm(id=1, varlik="X", yon=yon, esik=esik, aktif=True, olusturma="")
    assert alarm.esik_asildi_mi(a, fiyat) is beklenen


def test_alarm_bir_kez_calar(baglanti):
    veritabani.fiyatlari_kaydet(baglanti, [_fiyat("GRAM_ALTIN", 5950.0)], _simdi())
    veritabani.alarm_ekle(baglanti, "gram_altin", "altina", 6000)
    veritabani.alarm_ekle(baglanti, "GRAM_ALTIN", "ustune", 7000)  # tetiklenmemeli

    mesajlar = []
    tetiklenen = alarm.kontrol_et(baglanti, bildir=mesajlar.append)
    assert len(tetiklenen) == 1 and len(mesajlar) == 1
    assert "GRAM_ALTIN" in mesajlar[0]

    # İkinci kontrolde aynı alarm tekrar çalmamalı
    assert alarm.kontrol_et(baglanti, bildir=mesajlar.append) == []
    assert len(veritabani.alarm_gecmisi(baglanti)) == 1


def test_gecersiz_yon_reddedilir(baglanti):
    with pytest.raises(ValueError):
        veritabani.alarm_ekle(baglanti, "USD", "yukari", 50)


def test_hat_bir_kaynak_bozulsa_da_devam_eder(baglanti):
    def saglam():
        return [_fiyat("USD", 51.0, "saglam")]

    def bozuk():
        raise KaynakHatasi("bağlantı zaman aşımı")

    sonuc = veri_hatti.calistir(baglanti, {"saglam": saglam, "bozuk": bozuk})
    assert sonuc.yeni == 1
    assert "bozuk" in sonuc.hatalar

    durumlar = {s["kaynak"]: s["durum"] for s in veritabani.son_toplamalar(baglanti)}
    assert durumlar == {"saglam": "basarili", "bozuk": "hata"}
