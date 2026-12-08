"""Gözcü komut satırı arayüzü.

Kullanım örnekleri:
  python -m gozcu topla                     # bir kez veri topla
  python -m gozcu izle --dakika 15          # 15 dakikada bir sürekli topla
  python -m gozcu fiyatlar                  # son fiyatları göster
  python -m gozcu alarm ekle GRAM_ALTIN altina 6000
  python -m gozcu alarm liste
  python -m gozcu gecmis USD --gun 7
  python -m gozcu ozet GRAM_ALTIN --gun 30
  python -m gozcu disa-aktar BTC --dosya btc.csv
  python -m gozcu durum
"""

import argparse
import csv
import logging
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from gozcu import ayarlar, bicim, veri_hatti, veritabani
from gozcu.modeller import YONLER

ISTANBUL = ZoneInfo("Europe/Istanbul")


# ---------------------------------------------------------------- yardımcılar

def _yerel_saat(iso: str) -> str:
    """Veritabanındaki UTC zamanını İstanbul saatiyle gösterir."""
    zaman = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC"))
    return zaman.astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M")


def _sayi(deger, basamak: int = 4) -> str:
    return bicim.tl(deger, basamak)


def _tablo_yazdir(basliklar: list[str], satirlar: list[list[str]]) -> None:
    """Basit, hizalı bir metin tablosu yazdırır."""
    if not satirlar:
        print("Gösterilecek kayıt yok.")
        return
    genislikler = [max(len(str(x)) for x in sutun) for sutun in zip(basliklar, *satirlar)]
    cizgi = "  ".join("-" * g for g in genislikler)
    print("  ".join(b.ljust(g) for b, g in zip(basliklar, genislikler)))
    print(cizgi)
    for satir in satirlar:
        print("  ".join(str(x).ljust(g) for x, g in zip(satir, genislikler)))


# ---------------------------------------------------------------- komutlar

def komut_topla(baglanti, _args) -> int:
    sonuc = veri_hatti.calistir(baglanti)
    print(f"{sonuc.gelen} fiyat geldi, {sonuc.yeni} yeni kayıt yazıldı.")
    for kaynak, hata in sonuc.hatalar.items():
        print(f"  ! {kaynak} kaynağına ulaşılamadı: {hata}")
    if sonuc.tetiklenen_alarm:
        print(f"{sonuc.tetiklenen_alarm} alarm tetiklendi.")
    return 1 if sonuc.hatalar and not sonuc.gelen else 0


def komut_izle(baglanti, args) -> int:
    print(f"Gözcü çalışıyor: her {args.dakika} dakikada bir veri toplanacak. Durdurmak için Ctrl+C.")
    try:
        while True:
            print(f"\n[{datetime.now(ISTANBUL):%d.%m.%Y %H:%M}] Toplanıyor...")
            komut_topla(baglanti, args)
            time.sleep(args.dakika * 60)
    except KeyboardInterrupt:
        print("\nGözcü durduruldu.")
    return 0


def komut_fiyatlar(baglanti, _args) -> int:
    satirlar = [
        [s["varlik"], s["kaynak"], _sayi(s["alis"]), _sayi(s["satis"]),
         _sayi(s["degisim_yuzde"], 2), _yerel_saat(s["zaman"])]
        for s in veritabani.son_fiyatlar(baglanti)
    ]
    _tablo_yazdir(["Varlık", "Kaynak", "Alış (TL)", "Satış (TL)", "Değişim %", "Zaman"], satirlar)
    return 0


def komut_gecmis(baglanti, args) -> int:
    satirlar = [
        [_yerel_saat(s["zaman"]), s["kaynak"], _sayi(s["satis"])]
        for s in veritabani.gecmis(baglanti, args.varlik.upper(), args.gun, args.kaynak)
    ]
    _tablo_yazdir(["Zaman", "Kaynak", "Satış (TL)"], satirlar)
    return 0


def komut_ozet(baglanti, args) -> int:
    satirlar = [
        [s["gun"], _sayi(s["en_dusuk"]), _sayi(s["en_yuksek"]), _sayi(s["ortalama"]),
         _sayi(s["kapanis"]), s["olcum"]]
        for s in veritabani.gunluk_ozet(baglanti, args.varlik.upper(), args.gun)
    ]
    _tablo_yazdir(["Gün", "En düşük", "En yüksek", "Ortalama", "Kapanış", "Ölçüm"], satirlar)
    return 0


def komut_disa_aktar(baglanti, args) -> int:
    kayitlar = veritabani.gecmis(baglanti, args.varlik.upper(), args.gun)
    with open(args.dosya, "w", newline="", encoding="utf-8-sig") as dosya:  # -sig: Excel Türkçe karakterleri doğru açsın
        yazici = csv.writer(dosya, delimiter=";")
        yazici.writerow(["zaman_utc", "varlik", "kaynak", "alis", "satis", "degisim_yuzde"])
        for s in kayitlar:
            yazici.writerow([s["zaman"], s["varlik"], s["kaynak"], s["alis"], s["satis"], s["degisim_yuzde"]])
    print(f"{len(kayitlar)} kayıt {args.dosya} dosyasına yazıldı.")
    return 0


def komut_durum(baglanti, _args) -> int:
    satirlar = [
        [_yerel_saat(s["zaman"]), s["kaynak"], s["durum"], s["gelen_kayit"], s["yeni_kayit"], s["hata_mesaji"] or ""]
        for s in veritabani.son_toplamalar(baglanti)
    ]
    _tablo_yazdir(["Zaman", "Kaynak", "Durum", "Gelen", "Yeni", "Hata"], satirlar)
    return 0


def komut_alarm(baglanti, args) -> int:
    if args.alarm_komutu == "ekle":
        varlik = args.varlik.upper()
        if varlik not in veritabani.varliklar(baglanti):
            print(f"Uyarı: {varlik} için henüz veri yok. Varlık adını 'fiyatlar' komutuyla kontrol edin.")
        alarm_id = veritabani.alarm_ekle(baglanti, varlik, args.yon, args.esik)
        yon_metni = "üstüne çıkınca" if args.yon == "ustune" else "altına inince"
        print(f"Alarm #{alarm_id} eklendi: {varlik} {_sayi(args.esik)} TL {yon_metni} haber verilecek.")
    elif args.alarm_komutu == "liste":
        satirlar = [
            [a.id, a.varlik, a.yon, _sayi(a.esik), "aktif" if a.aktif else "tetiklendi", _yerel_saat(a.olusturma)]
            for a in veritabani.alarmlari_listele(baglanti)
        ]
        _tablo_yazdir(["No", "Varlık", "Yön", "Eşik (TL)", "Durum", "Oluşturma"], satirlar)
    elif args.alarm_komutu == "sil":
        if veritabani.alarm_sil(baglanti, args.id):
            print(f"Alarm #{args.id} silindi.")
        else:
            print(f"#{args.id} numaralı alarm bulunamadı.")
            return 1
    elif args.alarm_komutu == "gecmis":
        satirlar = [
            [_yerel_saat(s["tetiklenme_zamani"]), s["alarm_id"], s["varlik"], s["yon"],
             _sayi(s["esik"]), _sayi(s["fiyat"]), s["kaynak"]]
            for s in veritabani.alarm_gecmisi(baglanti)
        ]
        _tablo_yazdir(["Zaman", "Alarm", "Varlık", "Yön", "Eşik", "Fiyat", "Kaynak"], satirlar)
    return 0


# ---------------------------------------------------------------- argümanlar

def ayristirici_olustur() -> argparse.ArgumentParser:
    ana = argparse.ArgumentParser(prog="gozcu", description="Gözcü: döviz, altın ve kripto fiyat takip ve alarm sistemi")
    alt = ana.add_subparsers(dest="komut", required=True)

    alt.add_parser("topla", help="Tüm kaynaklardan bir kez veri topla").set_defaults(fonksiyon=komut_topla)

    p = alt.add_parser("izle", help="Belirli aralıklarla sürekli veri topla")
    p.add_argument("--dakika", type=int, default=ayarlar.VARSAYILAN_ARALIK_DAKIKA)
    p.set_defaults(fonksiyon=komut_izle)

    alt.add_parser("fiyatlar", help="Son fiyatları göster").set_defaults(fonksiyon=komut_fiyatlar)

    p = alt.add_parser("gecmis", help="Bir varlığın fiyat geçmişi")
    p.add_argument("varlik")
    p.add_argument("--gun", type=int, default=7)
    p.add_argument("--kaynak")
    p.set_defaults(fonksiyon=komut_gecmis)

    p = alt.add_parser("ozet", help="Günlük en düşük / en yüksek / ortalama / kapanış")
    p.add_argument("varlik")
    p.add_argument("--gun", type=int, default=30)
    p.set_defaults(fonksiyon=komut_ozet)

    p = alt.add_parser("disa-aktar", help="Fiyat geçmişini CSV dosyasına aktar")
    p.add_argument("varlik")
    p.add_argument("--dosya", required=True)
    p.add_argument("--gun", type=int, default=365)
    p.set_defaults(fonksiyon=komut_disa_aktar)

    alt.add_parser("durum", help="Son toplama çalıştırmalarının sonucu").set_defaults(fonksiyon=komut_durum)

    p = alt.add_parser("alarm", help="Alarm işlemleri")
    p.set_defaults(fonksiyon=komut_alarm)
    alarm_alt = p.add_subparsers(dest="alarm_komutu", required=True)
    e = alarm_alt.add_parser("ekle", help="Yeni alarm ekle")
    e.add_argument("varlik")
    e.add_argument("yon", choices=YONLER)
    e.add_argument("esik", type=float)
    alarm_alt.add_parser("liste", help="Alarmları listele")
    s = alarm_alt.add_parser("sil", help="Alarm sil")
    s.add_argument("id", type=int)
    alarm_alt.add_parser("gecmis", help="Tetiklenen alarmlar")

    return ana


def _log_ayarla() -> None:
    ayarlar.LOG_YOLU.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=ayarlar.LOG_YOLU,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    # Windows konsolunda Türkçe karakterler bozulmasın
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")

    args = ayristirici_olustur().parse_args(argv)
    _log_ayarla()
    baglanti = veritabani.baglan(ayarlar.VERITABANI_YOLU)
    try:
        return args.fonksiyon(baglanti, args)
    finally:
        baglanti.close()
