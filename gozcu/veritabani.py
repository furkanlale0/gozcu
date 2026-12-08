"""SQLite veritabanı katmanı.

Tablolar:
  fiyatlar           -> toplanan bütün fiyatlar (zaman serisi)
  alarmlar           -> kullanıcının eşik kuralları
  alarm_gecmisi      -> tetiklenen alarmların kaydı
  toplama_kayitlari  -> her kaynağın her çalıştırmadaki sonucu (başarılı/hata)

fiyatlar tablosundaki UNIQUE(varlik, kaynak, zaman) kısıtı sayesinde aynı
veri ikinci kez toplanırsa tekrar yazılmaz; hat güvenle tekrar çalıştırılabilir.
"""

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from gozcu.modeller import YONLER, Alarm, Fiyat

SEMA = """
CREATE TABLE IF NOT EXISTS fiyatlar (
    id              INTEGER PRIMARY KEY,
    varlik          TEXT NOT NULL,
    kaynak          TEXT NOT NULL,
    zaman           TEXT NOT NULL,          -- kaynağın verdiği zaman (ISO 8601, UTC)
    alis            REAL,
    satis           REAL NOT NULL,
    degisim_yuzde   REAL,
    toplama_zamani  TEXT NOT NULL,          -- Gözcü'nün veriyi çektiği an
    UNIQUE (varlik, kaynak, zaman)
);
CREATE INDEX IF NOT EXISTS idx_fiyatlar_varlik_zaman ON fiyatlar (varlik, zaman);

CREATE TABLE IF NOT EXISTS alarmlar (
    id          INTEGER PRIMARY KEY,
    varlik      TEXT NOT NULL,
    yon         TEXT NOT NULL CHECK (yon IN ('ustune', 'altina')),
    esik        REAL NOT NULL,
    aktif       INTEGER NOT NULL DEFAULT 1,
    olusturma   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alarm_gecmisi (
    id                  INTEGER PRIMARY KEY,
    alarm_id            INTEGER NOT NULL REFERENCES alarmlar (id),
    tetiklenme_zamani   TEXT NOT NULL,
    fiyat               REAL NOT NULL,
    kaynak              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS toplama_kayitlari (
    id              INTEGER PRIMARY KEY,
    zaman           TEXT NOT NULL,
    kaynak          TEXT NOT NULL,
    durum           TEXT NOT NULL CHECK (durum IN ('basarili', 'hata')),
    gelen_kayit     INTEGER NOT NULL DEFAULT 0,
    yeni_kayit      INTEGER NOT NULL DEFAULT 0,
    hata_mesaji     TEXT
);
"""


def _iso(zaman: datetime) -> str:
    """Zamanı veritabanında sıralanabilir ISO metnine çevirir (UTC)."""
    return zaman.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def baglan(yol: Path | str) -> sqlite3.Connection:
    """Veritabanına bağlanır, gerekirse klasörü ve tabloları oluşturur."""
    if str(yol) != ":memory:":
        Path(yol).parent.mkdir(parents=True, exist_ok=True)
    baglanti = sqlite3.connect(yol)
    baglanti.row_factory = sqlite3.Row
    baglanti.execute("PRAGMA foreign_keys = ON")
    baglanti.executescript(SEMA)
    return baglanti


# ---------------------------------------------------------------- fiyatlar

def fiyatlari_kaydet(baglanti: sqlite3.Connection, fiyatlar: list[Fiyat], toplama_zamani: datetime) -> int:
    """Fiyatları yazar; daha önce yazılmış olanları atlar. Yeni kayıt sayısını döner."""
    onceki = baglanti.total_changes
    baglanti.executemany(
        """INSERT OR IGNORE INTO fiyatlar
           (varlik, kaynak, zaman, alis, satis, degisim_yuzde, toplama_zamani)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [
            (f.varlik, f.kaynak, _iso(f.zaman), f.alis, f.satis, f.degisim_yuzde, _iso(toplama_zamani))
            for f in fiyatlar
        ],
    )
    baglanti.commit()
    return baglanti.total_changes - onceki


def son_fiyatlar(baglanti: sqlite3.Connection) -> list[sqlite3.Row]:
    """Her varlık ve kaynak için en son fiyatı döner."""
    return baglanti.execute(
        """SELECT f.* FROM fiyatlar f
           JOIN (SELECT varlik, kaynak, MAX(zaman) AS son
                 FROM fiyatlar GROUP BY varlik, kaynak) s
             ON f.varlik = s.varlik AND f.kaynak = s.kaynak AND f.zaman = s.son
           ORDER BY f.varlik, f.kaynak"""
    ).fetchall()


def son_fiyat(baglanti: sqlite3.Connection, varlik: str) -> sqlite3.Row | None:
    """Bir varlığın, hangi kaynaktan gelirse gelsin, en güncel fiyatını döner."""
    return baglanti.execute(
        "SELECT * FROM fiyatlar WHERE varlik = ? ORDER BY zaman DESC, id DESC LIMIT 1",
        (varlik,),
    ).fetchone()


def gecmis(baglanti: sqlite3.Connection, varlik: str, gun: int = 7, kaynak: str | None = None) -> list[sqlite3.Row]:
    """Bir varlığın son `gun` gündeki fiyat geçmişini eskiden yeniye döner."""
    baslangic = _iso(datetime.now(timezone.utc) - timedelta(days=gun))
    sorgu = "SELECT * FROM fiyatlar WHERE varlik = ? AND zaman >= ?"
    parametreler: list = [varlik, baslangic]
    if kaynak:
        sorgu += " AND kaynak = ?"
        parametreler.append(kaynak)
    sorgu += " ORDER BY zaman"
    return baglanti.execute(sorgu, parametreler).fetchall()


def gunluk_ozet(baglanti: sqlite3.Connection, varlik: str, gun: int = 30) -> list[sqlite3.Row]:
    """Günlük en düşük, en yüksek, ortalama ve kapanış fiyatlarını döner (İstanbul günü)."""
    baslangic = _iso(datetime.now(timezone.utc) - timedelta(days=gun))
    return baglanti.execute(
        """WITH gunluk AS (
               SELECT DATE(zaman, '+3 hours') AS gun, satis, zaman
               FROM fiyatlar WHERE varlik = ? AND zaman >= ?
           )
           SELECT gun,
                  MIN(satis) AS en_dusuk,
                  MAX(satis) AS en_yuksek,
                  ROUND(AVG(satis), 4) AS ortalama,
                  (SELECT g2.satis FROM gunluk g2 WHERE g2.gun = g.gun
                   ORDER BY g2.zaman DESC LIMIT 1) AS kapanis,
                  COUNT(*) AS olcum
           FROM gunluk g GROUP BY gun ORDER BY gun""",
        (varlik, baslangic),
    ).fetchall()


def varliklar(baglanti: sqlite3.Connection) -> list[str]:
    """Veritabanında kaydı bulunan varlıkların listesi."""
    return [s["varlik"] for s in baglanti.execute("SELECT DISTINCT varlik FROM fiyatlar ORDER BY varlik")]


# ---------------------------------------------------------------- alarmlar

def _alarm(satir: sqlite3.Row) -> Alarm:
    return Alarm(
        id=satir["id"], varlik=satir["varlik"], yon=satir["yon"],
        esik=satir["esik"], aktif=bool(satir["aktif"]), olusturma=satir["olusturma"],
    )


def alarm_ekle(baglanti: sqlite3.Connection, varlik: str, yon: str, esik: float) -> int:
    """Yeni alarm ekler, alarmın numarasını döner."""
    if yon not in YONLER:
        raise ValueError(f"Yön '{yon}' geçersiz; şunlardan biri olmalı: {', '.join(YONLER)}")
    imlec = baglanti.execute(
        "INSERT INTO alarmlar (varlik, yon, esik, olusturma) VALUES (?, ?, ?, ?)",
        (varlik.upper(), yon, esik, _iso(datetime.now(timezone.utc))),
    )
    baglanti.commit()
    return imlec.lastrowid


def alarmlari_listele(baglanti: sqlite3.Connection, sadece_aktif: bool = False) -> list[Alarm]:
    sorgu = "SELECT * FROM alarmlar"
    if sadece_aktif:
        sorgu += " WHERE aktif = 1"
    return [_alarm(s) for s in baglanti.execute(sorgu + " ORDER BY id")]


def alarm_sil(baglanti: sqlite3.Connection, alarm_id: int) -> bool:
    """Alarmı ve geçmişini siler. Böyle bir alarm yoksa False döner."""
    baglanti.execute("DELETE FROM alarm_gecmisi WHERE alarm_id = ?", (alarm_id,))
    imlec = baglanti.execute("DELETE FROM alarmlar WHERE id = ?", (alarm_id,))
    baglanti.commit()
    return imlec.rowcount > 0


def alarm_tetiklendi(baglanti: sqlite3.Connection, alarm: Alarm, fiyat: float, kaynak: str) -> None:
    """Tetiklenen alarmı geçmişe yazar ve tekrar çalmaması için pasif yapar."""
    baglanti.execute(
        "INSERT INTO alarm_gecmisi (alarm_id, tetiklenme_zamani, fiyat, kaynak) VALUES (?, ?, ?, ?)",
        (alarm.id, _iso(datetime.now(timezone.utc)), fiyat, kaynak),
    )
    baglanti.execute("UPDATE alarmlar SET aktif = 0 WHERE id = ?", (alarm.id,))
    baglanti.commit()


def alarm_gecmisi(baglanti: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return baglanti.execute(
        """SELECT g.*, a.varlik, a.yon, a.esik FROM alarm_gecmisi g
           JOIN alarmlar a ON a.id = g.alarm_id
           ORDER BY g.tetiklenme_zamani DESC LIMIT ?""",
        (limit,),
    ).fetchall()


# ---------------------------------------------------------------- toplama kayıtları

def toplama_kaydi_ekle(
    baglanti: sqlite3.Connection, zaman: datetime, kaynak: str, durum: str,
    gelen: int = 0, yeni: int = 0, hata: str | None = None,
) -> None:
    baglanti.execute(
        """INSERT INTO toplama_kayitlari (zaman, kaynak, durum, gelen_kayit, yeni_kayit, hata_mesaji)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (_iso(zaman), kaynak, durum, gelen, yeni, hata),
    )
    baglanti.commit()


def son_toplamalar(baglanti: sqlite3.Connection, limit: int = 15) -> list[sqlite3.Row]:
    return baglanti.execute(
        "SELECT * FROM toplama_kayitlari ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
