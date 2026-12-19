from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from araclar.alan_araclari import ORNEK_MAKALELER, ORNEK_PATENTLER, kaynak_kaydi_olustur
from araclar.mcp_istemci import ArastirmaMCPIstemcisi
from uygulama.durum import AjanDurumu


async def _mcp_ile_veri_topla(
    sorgular: list[str], azami_sonuc: int, canli_kullan: bool
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str], str]:
    """MCP sunucusu üzerinden akademik yayın ve patent verilerini toplar; hatada kontrollü devam eder."""
    istemci = ArastirmaMCPIstemcisi()
    ham_belgeler: list[dict[str, Any]] = []
    kaynaklar: list[dict[str, Any]] = []
    hatalar: list[str] = []
    sinirlamalar: list[str] = []
    canli_goruldu = False

    ana_sorgu = sorgular[0] if sorgular else "industrial electric motor energy efficiency"

    # 1. MCP üzerinden akademik yayın araması
    try:
        makale_yaniti = await istemci.arac_cagir(
            "akademik_makale_ara",
            {"sorgu": ana_sorgu, "azami_sonuc": azami_sonuc, "canli_kullan": canli_kullan},
        )
        if makale_yaniti.get("uyari"):
            sinirlamalar.append(str(makale_yaniti["uyari"]))
        if makale_yaniti.get("koken") == "canli":
            canli_goruldu = True
        for belge in makale_yaniti.get("belgeler", []):
            kaynak = kaynak_kaydi_olustur(
                belge, konumlayici=f"mcp:akademik_makale_ara?sorgu={ana_sorgu[:60]}"
            )
            belge["kaynak_kimligi"] = kaynak["kimlik"]
            ham_belgeler.append(belge)
            kaynaklar.append(kaynak)
    except Exception as hata:  # noqa: BLE001
        hatalar.append(f"MCP aracı akademik_makale_ara başarısız oldu: {hata}")
        sinirlamalar.append(
            "MCP akademik arama başarısız oldu; yerel örnek makalelerle kontrollü devam edildi."
        )
        for belge in ORNEK_MAKALELER[:azami_sonuc]:
            oge = dict(belge)
            kaynak = kaynak_kaydi_olustur(oge, konumlayici="yedek:ornek_makaleler")
            oge["kaynak_kimligi"] = kaynak["kimlik"]
            ham_belgeler.append(oge)
            kaynaklar.append(kaynak)

    # 2. MCP üzerinden canlı arXiv ön-baskı makale araması (sadece canlı modda)
    if canli_kullan:
        try:
            arxiv_yaniti = await istemci.arac_cagir(
                "arxiv_makale_ara",
                {
                    "sorgu": ana_sorgu,
                    "azami_sonuc": min(azami_sonuc, 5),
                    "canli_kullan": True,
                },
            )
            if arxiv_yaniti.get("uyari"):
                sinirlamalar.append(str(arxiv_yaniti["uyari"]))
            if arxiv_yaniti.get("koken") == "canli" and arxiv_yaniti.get("belgeler"):
                canli_goruldu = True
            for belge in arxiv_yaniti.get("belgeler", []):
                kaynak = kaynak_kaydi_olustur(
                    belge, konumlayici=f"mcp:arxiv_makale_ara?sorgu={ana_sorgu[:60]}"
                )
                belge["kaynak_kimligi"] = kaynak["kimlik"]
                ham_belgeler.append(belge)
                kaynaklar.append(kaynak)
        except Exception as hata:  # noqa: BLE001
            hatalar.append(f"MCP aracı arxiv_makale_ara başarısız oldu: {hata}")
            sinirlamalar.append("arXiv araması başarısız oldu; OpenAlex ve patentlerle devam edildi.")

    # 3. MCP üzerinden patent araması
    try:
        patent_yaniti = await istemci.arac_cagir(
            "patent_ara",
            {"sorgu": ana_sorgu, "azami_sonuc": azami_sonuc},
        )
        if patent_yaniti.get("uyari"):
            sinirlamalar.append(str(patent_yaniti["uyari"]))
        for belge in patent_yaniti.get("belgeler", []):
            kaynak = kaynak_kaydi_olustur(
                belge, konumlayici=f"mcp:patent_ara?sorgu={ana_sorgu[:60]}"
            )
            belge["kaynak_kimligi"] = kaynak["kimlik"]
            ham_belgeler.append(belge)
            kaynaklar.append(kaynak)
    except Exception as hata:  # noqa: BLE001
        hatalar.append(f"MCP aracı patent_ara başarısız oldu: {hata}")
        sinirlamalar.append(
            "MCP patent araması başarısız oldu; yerel örnek patentlerle kontrollü devam edildi."
        )
        for belge in ORNEK_PATENTLER[:azami_sonuc]:
            oge = dict(belge)
            kaynak = kaynak_kaydi_olustur(oge, konumlayici="yedek:ornek_patentler")
            oge["kaynak_kimligi"] = kaynak["kimlik"]
            ham_belgeler.append(oge)
            kaynaklar.append(kaynak)

    mod = "canli" if canli_goruldu else "cevrimdisi"
    return ham_belgeler, kaynaklar, hatalar, list(dict.fromkeys(sinirlamalar)), mod


async def arastirmaci_dugumu(durum: AjanDurumu) -> dict[str, Any]:
    """MCP araçları üzerinden patent ve akademik yayın kanıtlarını toplar, kaynak kimliklerini kaydeder."""
    plan = durum.get("plan") or {}
    sorgular = plan.get("arama_sorgulari") or [durum["soru"]]
    azami_sonuc = int(durum.get("azami_sonuc", 10))
    canli_kullan = bool(durum.get("canli_kaynak_kullan", True))

    ham_belgeler, yeni_kaynaklar, arac_hatalari, yeni_sinirlamalar, mod = await _mcp_ile_veri_topla(
        sorgular=sorgular, azami_sonuc=azami_sonuc, canli_kullan=canli_kullan
    )

    mevcut_kanitlar = list(durum.get("kanitlar", []))
    birlesik_kanitlar = mevcut_kanitlar + ham_belgeler

    mevcut_kaynaklar = {k["kimlik"]: k for k in durum.get("kaynaklar", [])}
    for k in yeni_kaynaklar:
        mevcut_kaynaklar[k["kimlik"]] = k

    hatalar = list(durum.get("hatalar", [])) + arac_hatalari
    sinirlamalar = list(dict.fromkeys(list(durum.get("sinirlamalar", [])) + yeni_sinirlamalar))

    gunluk = list(durum.get("calisma_gunlugu", []))
    gunluk.append(
        {
            "adim": "arastirmaci",
            "tekrar_sayisi": durum.get("tekrar_sayisi", 0),
            "zaman": datetime.now(timezone.utc).isoformat(),
            "alinan_belge_sayisi": len(ham_belgeler),
            "mod": mod,
            "arac_hatasi_sayisi": len(arac_hatalari),
        }
    )

    return {
        "kanitlar": birlesik_kanitlar,
        "kaynaklar": list(mevcut_kaynaklar.values()),
        "hatalar": hatalar,
        "sinirlamalar": sinirlamalar,
        "mod": mod,
        "calisma_gunlugu": gunluk,
    }
