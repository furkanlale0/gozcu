"""Gözcü ayarları.

Değiştirmek istediğiniz değerler burada toplanmıştır. Veritabanı yolu
GOZCU_VERITABANI ortam değişkeniyle de değiştirilebilir.
"""

import os
from pathlib import Path

# Veritabanı dosyası: varsayılan olarak proje klasöründeki veri/gozcu.db
PROJE_KLASORU = Path(__file__).resolve().parent.parent
VERITABANI_YOLU = Path(os.environ.get("GOZCU_VERITABANI", PROJE_KLASORU / "veri" / "gozcu.db"))
LOG_YOLU = PROJE_KLASORU / "veri" / "gozcu.log"

# İstek zaman aşımı (saniye) ve kimlik
ZAMAN_ASIMI = 15
KULLANICI_ARACISI = "Gozcu/1.0 (github.com/furkanlale0/gozcu)"

# Kaynak adresleri
TCMB_URL = "https://www.tcmb.gov.tr/kurlar/today.xml"
TRUNCGIL_URL = "https://finans.truncgil.com/v4/today.json"
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"

# TCMB'den alınacak döviz kodları (resmi kur)
TCMB_DOVIZLER = ["USD", "EUR", "GBP", "CHF"]

# Truncgil'den alınacak kalemler: kaynaktaki anahtar -> Gözcü'deki varlık adı
TRUNCGIL_KALEMLER = {
    "USD": "USD",
    "EUR": "EUR",
    "GBP": "GBP",
    "GRA": "GRAM_ALTIN",
    "CEYREKALTIN": "CEYREK_ALTIN",
    "YARIMALTIN": "YARIM_ALTIN",
    "TAMALTIN": "TAM_ALTIN",
    "ONS": "ONS_ALTIN",
    "GUMUS": "GRAM_GUMUS",
}

# CoinGecko'dan alınacak kriptolar: CoinGecko kimliği -> Gözcü'deki varlık adı
COINGECKO_KRIPTOLAR = {
    "bitcoin": "BTC",
    "ethereum": "ETH",
    "solana": "SOL",
}

# "izle" komutunun varsayılan toplama aralığı (dakika)
VARSAYILAN_ARALIK_DAKIKA = 15
