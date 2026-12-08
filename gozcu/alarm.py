"""Alarm kontrolü.

Her toplamadan sonra aktif alarmlar, ilgili varlığın en güncel fiyatıyla
karşılaştırılır. Eşik aşılırsa bildirim gönderilir ve alarm pasif yapılır
(aynı alarm her toplamada tekrar tekrar çalmasın diye).
"""

import sqlite3

from gozcu import bicim, bildirim, veritabani
from gozcu.modeller import Alarm


def esik_asildi_mi(alarm: Alarm, fiyat: float) -> bool:
    """Fiyatın alarm koşulunu sağlayıp sağlamadığını söyler."""
    if alarm.yon == "ustune":
        return fiyat >= alarm.esik
    return fiyat <= alarm.esik


def kontrol_et(baglanti: sqlite3.Connection, bildir=bildirim.gonder) -> list[Alarm]:
    """Aktif alarmları kontrol eder, tetiklenenlerin listesini döner."""
    tetiklenenler = []
    for alarm in veritabani.alarmlari_listele(baglanti, sadece_aktif=True):
        son = veritabani.son_fiyat(baglanti, alarm.varlik)
        if son is None:
            continue  # Bu varlık için henüz veri yok

        if esik_asildi_mi(alarm, son["satis"]):
            yon_metni = "üstüne çıktı" if alarm.yon == "ustune" else "altına indi"
            bildir(
                f"{alarm.varlik} {bicim.tl(son['satis'])} TL ile {bicim.tl(alarm.esik)} TL eşiğinin "
                f"{yon_metni} (kaynak: {son['kaynak']}, alarm #{alarm.id})"
            )
            veritabani.alarm_tetiklendi(baglanti, alarm, son["satis"], son["kaynak"])
            tetiklenenler.append(alarm)
    return tetiklenenler
