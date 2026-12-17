from __future__ import annotations

from typing import Any


def gorev_olcutlerini_hesapla(
    gorev: dict[str, Any],
    rapor: dict[str, Any],
    gecikme_ms: float,
) -> dict[str, Any]:
    """Tek bir altın görev için doğruluk, kapsama, tekilleştirme ve kanıt ölçütlerini hesaplar."""
    belgeler = rapor.get("belgeler", [])
    kaynak_sozlugu = {k["kimlik"]: k for k in rapor.get("kaynaklar", [])}
    olgunluk = rapor.get("olgunluk", [])

    donen_kimlikler = [b["kimlik"] for b in belgeler]
    donen_kume = set(donen_kimlikler)

    beklenen_ilgili = set(gorev.get("beklenen_ilgili_kimlikler", []))
    beklenen_ilgisiz = set(gorev.get("beklenen_ilgisiz_kimlikler", []))
    beklenen_elenen = set(gorev.get("beklenen_elenen_tekrarlar", []))

    ilk10 = donen_kimlikler[:10]
    ilgisiz_eslesme = [bk for bk in ilk10 if bk in beklenen_ilgisiz]
    ilgili_eslesme = [bk for bk in ilk10 if bk in beklenen_ilgili]

    kesinlik_10 = round((len(ilk10) - len(ilgisiz_eslesme)) / len(ilk10), 3) if ilk10 else 0.0
    duyarlilik = (
        round(len(set(ilgili_eslesme)) / len(beklenen_ilgili), 3)
        if beklenen_ilgili
        else 1.0
    )

    if beklenen_elenen:
        elenenler = [k for k in beklenen_elenen if k not in donen_kume]
        tekillestirme_orani = round(len(elenenler) / len(beklenen_elenen), 3)
    else:
        tekillestirme_orani = 1.0

    uydurma_belge = sum(1 for b in belgeler if b.get("kaynak_kimligi") not in kaynak_sozlugu)
    kanitsiz_trl = sum(
        1
        for o in olgunluk
        if o.get("trl_veya_belirsiz") is not None and not o.get("kanit_kimlikleri")
    )

    patent_var = any(b.get("tur") == "patent" for b in belgeler)
    makale_var = any(b.get("tur") == "makale" for b in belgeler)
    tur_kapsami_tamam = (patent_var and makale_var) if gorev.get("iki_tur_zorunlu") else True
    dil_uyumlu = rapor.get("dil") == gorev.get("beklenen_dil", rapor.get("dil"))

    gecti = (
        kesinlik_10 >= 0.70
        and duyarlilik >= 0.70
        and tekillestirme_orani >= 0.80
        and uydurma_belge == 0
        and kanitsiz_trl == 0
        and tur_kapsami_tamam
        and dil_uyumlu
    )

    return {
        "gorev_kimligi": gorev["kimlik"],
        "ad": gorev["ad"],
        "gecti": gecti,
        "dil_uyumlu": dil_uyumlu,
        "kesinlik_10": kesinlik_10,
        "duyarlilik": duyarlilik,
        "tekillestirme_orani": tekillestirme_orani,
        "uydurma_belge": uydurma_belge,
        "kanitsiz_trl": kanitsiz_trl,
        "tur_kapsami_tamam": tur_kapsami_tamam,
        "donen_belge_sayisi": len(belgeler),
        "gecikme_ms": round(gecikme_ms, 2),
    }


def degerlendirme_ozeti_cikar(sonuclar: list[dict[str, Any]]) -> dict[str, Any]:
    toplam = len(sonuclar)
    if toplam == 0:
        return {"toplam_gorev": 0, "gecen_gorev": 0, "basari_orani": 0.0}

    gecen = sum(1 for s in sonuclar if s["gecti"])
    return {
        "toplam_gorev": toplam,
        "gecen_gorev": gecen,
        "basari_orani": round(gecen / toplam, 3),
        "ortalama_kesinlik_10": round(sum(s["kesinlik_10"] for s in sonuclar) / toplam, 3),
        "ortalama_duyarlilik": round(sum(s["duyarlilik"] for s in sonuclar) / toplam, 3),
        "ortalama_tekillestirme_orani": round(
            sum(s["tekillestirme_orani"] for s in sonuclar) / toplam, 3
        ),
        "toplam_uydurma_belge": sum(s["uydurma_belge"] for s in sonuclar),
        "toplam_kanitsiz_trl": sum(s["kanitsiz_trl"] for s in sonuclar),
        "ortalama_gecikme_ms": round(sum(s["gecikme_ms"] for s in sonuclar) / toplam, 2),
    }
