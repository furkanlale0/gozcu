"""Veri kaynakları.

Her kaynak modülünde iki fonksiyon vardır:
  getir()          -> internetten indirir ve ayrıştırır
  ayristir(veri)   -> ham veriyi Fiyat listesine çevirir (testlerde kullanılır)

Yeni bir kaynak eklemek için aynı yapıda bir modül yazıp KAYNAKLAR
sözlüğüne eklemek yeterlidir.
"""

from gozcu.kaynaklar import coingecko, tcmb, truncgil

KAYNAKLAR = {
    tcmb.KAYNAK_ADI: tcmb.getir,
    truncgil.KAYNAK_ADI: truncgil.getir,
    coingecko.KAYNAK_ADI: coingecko.getir,
}
