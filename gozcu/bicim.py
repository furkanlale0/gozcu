"""Sayıları Türkçe biçimde gösterme yardımcısı."""


def tl(deger, basamak: int = 4) -> str:
    """12345.678 -> "12.345,6780" biçimine çevirir. None için "-" döner."""
    if deger is None:
        return "-"
    metin = f"{deger:,.{basamak}f}"
    return metin.replace(",", "_").replace(".", ",").replace("_", ".")
