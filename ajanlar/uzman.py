from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from araclar.alan_araclari import (
    belgeleri_tekillestir,
    ilgililik_puanla,
    kanittan_trl_degerlendir,
    teknolojileri_kumele,
)
from uygulama.durum import AjanDurumu


def uzman_dugumu(durum: AjanDurumu) -> dict[str, Any]:
    """
    Alan uzmanı ajanı:
    - Yayınları DOI/kimlik, patentleri doğrulanmış aile_kimligi ile tekilleştirir (TS-03)
    - İlgililik puanı hesaplayıp ilgisiz belgeleri eler (TS-04)
    - Teknolojileri kümelere ayırır (TS-04)
    - Yalnızca somut deney/ortam kanıtı varsa TRL atar (TS-05)
    """
    plan = durum.get("plan") or {}
    dil = durum.get("dil", "tr")
    kanitlar = list(durum.get("kanitlar", []))
    azami_sonuc = int(durum.get("azami_sonuc", 10))

    tekil_belgeler, tekillestirme_istatistigi = belgeleri_tekillestir(kanitlar)
    puanli_belgeler = ilgililik_puanla(
        soru=durum["soru"],
        anahtar_kelimeler=plan.get("anahtar_kelimeler", []),
        es_anlamlilar=plan.get("es_anlamlilar", []),
        belgeler=tekil_belgeler,
        azami_sonuc=azami_sonuc,
        dil=dil,
    )
    kumeler = teknolojileri_kumele(puanli_belgeler, dil=dil)
    olgunluk = kanittan_trl_degerlendir(kumeler, puanli_belgeler, dil=dil)

    bulgular: list[dict[str, Any]] = []
    belge_sozlugu = {b["kimlik"]: b for b in puanli_belgeler}
    for o in olgunluk:
        kume = next((k for k in kumeler if k["kume_kimligi"] == o["kume_kimligi"]), None)
        belge_kimlikleri = kume["belge_kimlikleri"] if kume else []
        kaynak_kimlikleri = [
            belge_sozlugu[bk]["kaynak_kimligi"] for bk in belge_kimlikleri if bk in belge_sozlugu
        ]
        bulgular.append(
            {
                "kume_kimligi": o["kume_kimligi"],
                "teknoloji": o["teknoloji"],
                "patent_sayisi": kume["patent_sayisi"] if kume else 0,
                "makale_sayisi": kume["makale_sayisi"] if kume else 0,
                "trl_veya_belirsiz": o["trl_veya_belirsiz"],
                "trl_gerekcesi": o["gerekce"],
                "kanit_kimlikleri": o["kanit_kimlikleri"],
                "kaynak_kimlikleri": kaynak_kimlikleri,
            }
        )

    sinirlamalar = list(durum.get("sinirlamalar", []))
    if tekillestirme_istatistigi.get("tahmini_aile_sayisi", 0) > 0:
        adet = tekillestirme_istatistigi["tahmini_aile_sayisi"]
        not_metni = (
            f"{adet} patent(s) lacked verified family_id and were flagged as estimated groups."
            if dil == "en"
            else f"{adet} patentte doğrulanmış aile kimliği bulunmadığından tahmini grup olarak işaretlendi."
        )
        if not_metni not in sinirlamalar:
            sinirlamalar.append(not_metni)

    gunluk = list(durum.get("calisma_gunlugu", []))
    gunluk.append(
        {
            "adim": "uzman",
            "tekrar_sayisi": durum.get("tekrar_sayisi", 0),
            "zaman": datetime.now(timezone.utc).isoformat(),
            "tekillestirme_istatistigi": tekillestirme_istatistigi,
            "ilgili_belge_sayisi": len(puanli_belgeler),
            "kume_sayisi": len(kumeler),
        }
    )

    return {
        "belgeler": puanli_belgeler,
        "kumeler": kumeler,
        "olgunluk": olgunluk,
        "bulgular": bulgular,
        "tekillestirme_istatistigi": tekillestirme_istatistigi,
        "sinirlamalar": sinirlamalar,
        "calisma_gunlugu": gunluk,
    }
