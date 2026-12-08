# Gözcü

Döviz, altın ve kripto fiyatlarını düzenli olarak toplayan, kendi veritabanında zaman serisi olarak saklayan ve belirlediğiniz eşik aşıldığında haber veren küçük bir veri hattı.

Örnek: "Gram altın 6.000 TL'nin altına inerse haber ver" ya da "Dolar 52 TL'yi geçerse haber ver".

![Testler](https://github.com/furkanlale0/gozcu/actions/workflows/testler.yml/badge.svg)

## Neler yapıyor?

- **Toplama:** Üç ücretsiz kaynaktan veri çeker (API anahtarı gerekmez).

  | Kaynak | Ne alınıyor | Sıklık |
  | --- | --- | --- |
  | [TCMB](https://www.tcmb.gov.tr/kurlar/today.xml) | Resmi döviz kurları (USD, EUR, GBP, CHF) | Günde bir bülten |
  | [Truncgil Finans](https://finans.truncgil.com/v4/today.json) | Serbest piyasa döviz, gram/çeyrek/yarım/tam/ons altın, gümüş | Gün içinde sık |
  | [CoinGecko](https://www.coingecko.com/en/api) | BTC, ETH, SOL (TL cinsinden) | Gün içinde sık |

- **Dönüştürme:** Her kaynağın farklı biçimdeki verisi (XML, JSON, Türkçe sayı biçimi `6.200,51`, İstanbul saati) tek bir ortak modele (`Fiyat`) çevrilir. Bütün zamanlar UTC olarak saklanır.
- **Yükleme:** Veriler SQLite veritabanına yazılır. `UNIQUE(varlik, kaynak, zaman)` kısıtı sayesinde hat kaç kez çalışırsa çalışsın aynı veri ikinci kez yazılmaz.
- **Alarm:** Her toplamadan sonra aktif alarmlar kontrol edilir. Eşik aşılınca konsola ve log dosyasına yazılır, isteğe bağlı olarak Telegram'a da gönderilir. Alarm bir kez çalar, sonra pasif olur.
- **Raporlama:** Son fiyatlar, fiyat geçmişi, günlük özet (en düşük / en yüksek / ortalama / kapanış) ve CSV'ye dışa aktarma.
- **İzlenebilirlik:** Her çalıştırmada her kaynağın sonucu (başarılı/hata, gelen ve yeni kayıt sayısı) `toplama_kayitlari` tablosuna yazılır. Bir kaynak çökerse diğerleri çalışmaya devam eder.

## Mimari

```mermaid
flowchart LR
    A[TCMB<br/>XML] --> D
    B[Truncgil<br/>JSON] --> D
    C[CoinGecko<br/>JSON] --> D
    D[Ayrıştırma<br/>ortak Fiyat modeli] --> E[(SQLite<br/>fiyatlar)]
    E --> F{Alarm kontrolü}
    F -->|eşik aşıldı| G[Konsol / log / Telegram]
    E --> H[Raporlar ve CSV]
    D -.-> K[(toplama_kayitlari)]
```

```
gozcu/
├── kaynaklar/          # Her veri kaynağı için ayrı modül (getir + ayristir)
│   ├── tcmb.py
│   ├── truncgil.py
│   ├── coingecko.py
│   └── ortak.py        # İndirme, sayı ve saat dönüşümleri
├── veri_hatti.py       # Topla -> kaydet -> alarm kontrol
├── veritabani.py       # Şema ve bütün SQL sorguları
├── alarm.py            # Eşik kontrolü
├── bildirim.py         # Konsol, log ve Telegram bildirimi
├── cli.py              # Komut satırı arayüzü
└── ayarlar.py          # İzlenen varlıklar, adresler, dosya yolları
tests/                  # İnternete çıkmadan, örnek verilerle çalışan testler
```

### Veritabanı şeması

| Tablo | Açıklama |
| --- | --- |
| `fiyatlar` | varlik, kaynak, zaman, alis, satis, degisim_yuzde, toplama_zamani |
| `alarmlar` | varlik, yon (`ustune` / `altina`), esik, aktif |
| `alarm_gecmisi` | Hangi alarm, ne zaman, hangi fiyatta çaldı |
| `toplama_kayitlari` | Her çalıştırmada her kaynağın durumu ve hata mesajı |

## Kurulum

Python 3.10 veya üstü gerekir.

```bash
git clone https://github.com/furkanlale0/gozcu.git
cd gozcu
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

## Kullanım

```bash
python -m gozcu topla                            # Bütün kaynaklardan bir kez veri topla
python -m gozcu fiyatlar                         # Son fiyatları göster
python -m gozcu izle --dakika 15                 # 15 dakikada bir sürekli topla (Ctrl+C ile durur)

python -m gozcu alarm ekle GRAM_ALTIN altina 6000
python -m gozcu alarm ekle USD ustune 52
python -m gozcu alarm liste
python -m gozcu alarm gecmis
python -m gozcu alarm sil 2

python -m gozcu gecmis USD --gun 7               # Son 7 günün fiyatları
python -m gozcu ozet GRAM_ALTIN --gun 30         # Günlük en düşük / en yüksek / ortalama / kapanış
python -m gozcu disa-aktar BTC --dosya btc.csv   # CSV'ye aktar (Excel'de açılır)
python -m gozcu durum                            # Son toplamalar başarılı mı?
```

Varlık adları: `USD`, `EUR`, `GBP`, `CHF`, `GRAM_ALTIN`, `CEYREK_ALTIN`, `YARIM_ALTIN`, `TAM_ALTIN`, `ONS_ALTIN`, `GRAM_GUMUS`, `BTC`, `ETH`, `SOL`. Listeyi `gozcu/ayarlar.py` dosyasından değiştirebilirsiniz.

Örnek çıktı:

```
Varlık        Kaynak    Alış (TL)    Satış (TL)   Değişim %  Zaman
------------  --------  -----------  -----------  ---------  ----------------
CEYREK_ALTIN  truncgil  10.130,0000  10.297,0000  -0,05      08.12.2026 01:05
GRAM_ALTIN    truncgil  6.199,5300   6.200,5100   -0,01      08.12.2026 01:05
USD           tcmb      50,9287      51,0205      -          07.12.2026 15:30
USD           truncgil  51,0051      51,0111      0,01       08.12.2026 01:05
```

### Arka planda otomatik çalıştırma (Windows)

Bilgisayar açıkken her 15 dakikada bir toplamak için Görev Zamanlayıcı'ya bir görev ekleyebilirsiniz:

```bat
schtasks /Create /SC MINUTE /MO 15 /TN "Gozcu" /TR "cmd /c cd /d C:\yol\gozcu && .venv\Scripts\python.exe -m gozcu topla" /F
```

`C:\yol\gozcu` yerine projenin bilgisayarınızdaki klasörünü yazın.

### Telegram bildirimi (isteğe bağlı)

1. Telegram'da `@BotFather` ile bir bot oluşturup anahtarını (token) alın.
2. Bota bir mesaj atın ve `https://api.telegram.org/bot<TOKEN>/getUpdates` adresinden sohbet numaranızı (`chat.id`) öğrenin.
3. Ortam değişkenlerini tanımlayın:

```bat
setx GOZCU_TELEGRAM_TOKEN "123456:ABC..."
setx GOZCU_TELEGRAM_SOHBET "123456789"
```

## Testler

```bash
pip install pytest
python -m pytest -v
```

Testler internete çıkmaz; `tests/ornek_veri/` klasöründeki gerçek biçimli örnek yanıtlarla ayrıştırıcıları, tekrar yazmayı önleyen kısıtı, alarm mantığını ve bir kaynak çöktüğünde hattın devam etmesini kontrol eder. GitHub Actions her gönderimde testleri Windows ve Linux'ta çalıştırır.

## Yol haritası

- Flutter ile mobil arayüz (fiyatlar, grafik ve alarm yönetimi)
- Fiyat grafikleri
- PostgreSQL desteği

## Lisans

MIT
