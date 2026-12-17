from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ajanlar.model import guvenli_metin_uret, sohbet_modelini_getir
from uygulama.durum import AjanDurumu

RAPORLAYICI_SISTEM_KOMUTU_TR = (
    "Sen bir Patent ve Akademik Yayın Araştırma sisteminde Raporlayıcı ajansın. "
    "YALNIZCA sana verilen doğrulanmış belgeler ve TRL değerlendirmelerini kullanarak "
    "3-5 maddelik kısa, net ve kaynaklı bir Türkçe yönetici özeti yaz. "
    "Asla yeni belge kimliği, DOI veya kanıtsız TRL sayısı uydurma."
)

RAPORLAYICI_SISTEM_KOMUTU_EN = (
    "You are the Synthesizer agent in a Technology Scouting system. "
    "Write a concise, grounded English executive summary (3-5 bullet points) using ONLY "
    "the provided verified documents and TRL assessments. "
    "Never invent document IDs, DOIs, or unsupported TRL numbers."
)


def _markdown_raporu_olustur(
    soru: str,
    dil: str,
    durum: str,
    mod: str,
    belgeler: list[dict[str, Any]],
    kumeler: list[dict[str, Any]],
    olgunluk: list[dict[str, Any]],
    sinirlamalar: list[str],
    yonetici_ozeti: str,
) -> str:
    """Kullanıcının soru diline göre (Türkçe veya İngilizce) kaynaklı Markdown raporu oluşturur."""
    patentler = [b for b in belgeler if b.get("tur") == "patent"]
    makaleler = [b for b in belgeler if b.get("tur") == "makale"]
    olgunluk_sozlugu = {o["kume_kimligi"]: o for o in olgunluk}

    if dil == "en":
        satirlar: list[str] = [
            "# Technology Scouting Report",
            "",
            f"- **Question:** {soru}",
            f"- **Status:** `{durum}` | **Data Mode:** `{mod}`",
            f"- **Documents Analyzed:** {len(belgeler)} ({len(patentler)} patents, {len(makaleler)} academic papers)",
            "",
            "## Executive Summary",
            yonetici_ozeti,
            "",
            "## Technology Comparison Matrix & TRL Evidence",
            "| Cluster | Technology | Patents | Papers | TRL | Evidence IDs | Rationale |",
            "|---|---|---:|---:|---|---|---|",
        ]
        for k in kumeler:
            o = olgunluk_sozlugu.get(k["kume_kimligi"], {})
            trl_metni = f"TRL {o['trl_veya_belirsiz']}" if o.get("trl_veya_belirsiz") is not None else "Uncertain (N/A)"
            kanitlar_metni = ", ".join(o.get("kanit_kimlikleri", [])) or "None"
            gerekce = str(o.get("gerekce", "")).replace("|", "/")
            satirlar.append(
                f"| {k['kume_kimligi']} | {k['teknoloji']} | {k['patent_sayisi']} | {k['makale_sayisi']} | "
                f"{trl_metni} | {kanitlar_metni} | {gerekce} |"
            )

        satirlar.extend(["", "## Patents (Deduplicated by Family)"])
        if patentler:
            for p in patentler:
                aile = p.get("aile_kimligi") or "Estimated (no verified family_id)"
                tekrar = (
                    f" | Merged duplicates: {', '.join(p['birlestirilen_tekrarlar'])}"
                    if p.get("birlestirilen_tekrarlar")
                    else ""
                )
                satirlar.append(
                    f"- **[{p['kimlik']}]** {p['baslik']} ({p['tarih']}) — Relevance: `{p['ilgililik']}` | "
                    f"Family: `{aile}`{tekrar} | Source: `{p['kaynak_kimligi']}`"
                )
        else:
            satirlar.append("- No relevant patents retrieved.")

        satirlar.extend(["", "## Academic Publications (Deduplicated by DOI)"])
        if makaleler:
            for m in makaleler:
                doi = m.get("doi") or "N/A"
                tekrar = (
                    f" | Merged duplicates: {', '.join(m['birlestirilen_tekrarlar'])}"
                    if m.get("birlestirilen_tekrarlar")
                    else ""
                )
                satirlar.append(
                    f"- **[{m['kimlik']}]** {m['baslik']} ({m['tarih']}) — Relevance: `{m['ilgililik']}` | "
                    f"DOI: `{doi}`{tekrar} | Source: `{m['kaynak_kimligi']}`"
                )
        else:
            satirlar.append("- No relevant academic publications retrieved.")

        satirlar.extend(["", "## Limitations & Scope Disclaimer"])
        for sinir in sinirlamalar:
            satirlar.append(f"- {sinir}")
        satirlar.append(
            "- Patent and TRL assessments rely solely on open metadata/abstracts and do not "
            "constitute legal Freedom-to-Operate (FTO) or patentability advice."
        )
        return "\n".join(satirlar)

    # Türkçe rapor
    satirlar = [
        "# Teknoloji Keşif ve Araştırma Raporu",
        "",
        f"- **Soru:** {soru}",
        f"- **Durum:** `{durum}` | **Veri Modu:** `{mod}`",
        f"- **İncelenen Belgeler:** {len(belgeler)} ({len(patentler)} patent, {len(makaleler)} akademik makale)",
        "",
        "## Yönetici Özeti",
        yonetici_ozeti,
        "",
        "## Teknoloji Karşılaştırma Matrisi ve TRL Kanıtları",
        "| Küme | Teknoloji | Patent | Makale | TRL | Kanıt Kimlikleri | Gerekçe |",
        "|---|---|---:|---:|---|---|---|",
    ]
    for k in kumeler:
        o = olgunluk_sozlugu.get(k["kume_kimligi"], {})
        trl_metni = f"TRL {o['trl_veya_belirsiz']}" if o.get("trl_veya_belirsiz") is not None else "Belirsiz"
        kanitlar_metni = ", ".join(o.get("kanit_kimlikleri", [])) or "Yok"
        gerekce = str(o.get("gerekce", "")).replace("|", "/")
        satirlar.append(
            f"| {k['kume_kimligi']} | {k['teknoloji']} | {k['patent_sayisi']} | {k['makale_sayisi']} | "
            f"{trl_metni} | {kanitlar_metni} | {gerekce} |"
        )

    satirlar.extend(["", "## Patentler (Aile Bazlı Tekilleştirilmiş)"])
    if patentler:
        for p in patentler:
            aile = p.get("aile_kimligi") or "Tahmini (doğrulanmış aile kimliği yok)"
            tekrar = (
                f" | Birleştirilen tekrarlar: {', '.join(p['birlestirilen_tekrarlar'])}"
                if p.get("birlestirilen_tekrarlar")
                else ""
            )
            satirlar.append(
                f"- **[{p['kimlik']}]** {p['baslik']} ({p['tarih']}) — İlgililik: `{p['ilgililik']}` | "
                f"Aile: `{aile}`{tekrar} | Kaynak: `{p['kaynak_kimligi']}`"
            )
    else:
        satirlar.append("- İlgili patent bulunamadı.")

    satirlar.extend(["", "## Akademik Yayınlar (DOI Bazlı Tekilleştirilmiş)"])
    if makaleler:
        for m in makaleler:
            doi = m.get("doi") or "Yok"
            tekrar = (
                f" | Birleştirilen tekrarlar: {', '.join(m['birlestirilen_tekrarlar'])}"
                if m.get("birlestirilen_tekrarlar")
                else ""
            )
            satirlar.append(
                f"- **[{m['kimlik']}]** {m['baslik']} ({m['tarih']}) — İlgililik: `{m['ilgililik']}` | "
                f"DOI: `{doi}`{tekrar} | Kaynak: `{m['kaynak_kimligi']}`"
            )
    else:
        satirlar.append("- İlgili akademik yayın bulunamadı.")

    satirlar.extend(["", "## Sınırlamalar ve Kapsam Notu"])
    for sinir in sinirlamalar:
        satirlar.append(f"- {sinir}")
    satirlar.append(
        "- Patent ve TRL değerlendirmeleri yalnızca açık üst veri/özetlere dayanır; "
        "hukuki patentlenebilirlik veya Freedom-to-Operate (FTO) görüşü yerine geçmez."
    )
    return "\n".join(satirlar)


def raporlayici_dugumu(durum: AjanDurumu) -> dict[str, Any]:
    """Kaynaklı, yapılandırılmış nihai JSON ve çok dilli Markdown raporunu üretir."""
    dil = durum.get("dil", "tr")
    belgeler = list(durum.get("belgeler", []))
    kumeler = list(durum.get("kumeler", []))
    olgunluk = list(durum.get("olgunluk", []))
    kaynaklar = list(durum.get("kaynaklar", []))
    bulgular = list(durum.get("bulgular", []))
    denetim = durum.get("denetim") or {}
    hatalar = list(durum.get("hatalar", []))
    sinirlamalar = list(durum.get("sinirlamalar", []))
    mod = durum.get("mod", "cevrimdisi")

    if not belgeler:
        rapor_durumu = "engellendi"
    elif mod != "canli" or not denetim.get("gecti", False) or hatalar:
        rapor_durumu = "kismi"
    else:
        rapor_durumu = "tamamlandi"

    if mod != "canli":
        cevrimdisi_not = (
            "One or more sources used offline/fixture data; report status reflects this."
            if dil == "en"
            else "Bir veya daha fazla kaynak için çevrimdışı/örnek veri kullanıldı."
        )
        if cevrimdisi_not not in sinirlamalar:
            sinirlamalar.append(cevrimdisi_not)

    # Varsayılan deterministik yönetici özeti
    if dil == "en":
        ozet_maddeleri = [
            f"- Identified **{len(kumeler)} technology clusters** across **{len(belgeler)} unique documents**."
        ]
        for o in olgunluk[:4]:
            trl_str = f"TRL {o['trl_veya_belirsiz']}" if o.get("trl_veya_belirsiz") is not None else "Uncertain"
            ozet_maddeleri.append(f"- **{o['teknoloji']}**: {trl_str} ({o['gerekce']})")
    else:
        ozet_maddeleri = [
            f"- **{len(belgeler)} tekil belge** üzerinde **{len(kumeler)} teknoloji kümesi** belirlendi."
        ]
        for o in olgunluk[:4]:
            trl_str = f"TRL {o['trl_veya_belirsiz']}" if o.get("trl_veya_belirsiz") is not None else "Belirsiz"
            ozet_maddeleri.append(f"- **{o['teknoloji']}**: {trl_str} ({o['gerekce']})")
    yonetici_ozeti = "\n".join(ozet_maddeleri)

    model, saglayici = sohbet_modelini_getir()
    if model is not None and belgeler:
        baglam = {
            "soru": durum["soru"],
            "dil": dil,
            "kumeler": kumeler,
            "olgunluk": olgunluk,
            "one_cikan_belgeler": [
                {"kimlik": b["kimlik"], "tur": b["tur"], "baslik": b["baslik"], "ilgililik": b["ilgililik"]}
                for b in belgeler[:8]
            ],
        }
        sistem_komutu = RAPORLAYICI_SISTEM_KOMUTU_EN if dil == "en" else RAPORLAYICI_SISTEM_KOMUTU_TR
        llm_ozeti, hata = guvenli_metin_uret(
            model, sistem_komutu, f"Doğrulanmış araştırma çıktısını özetle:\n{baglam}"
        )
        if hata:
            hatalar.append(hata)
        elif llm_ozeti:
            yonetici_ozeti = llm_ozeti

    markdown_raporu = _markdown_raporu_olustur(
        soru=durum["soru"],
        dil=dil,
        durum=rapor_durumu,
        mod=mod,
        belgeler=belgeler,
        kumeler=kumeler,
        olgunluk=olgunluk,
        sinirlamalar=sinirlamalar,
        yonetici_ozeti=yonetici_ozeti,
    )

    gunluk = list(durum.get("calisma_gunlugu", []))
    gunluk.append(
        {
            "adim": "raporlayici",
            "tekrar_sayisi": durum.get("tekrar_sayisi", 0),
            "zaman": datetime.now(timezone.utc).isoformat(),
            "rapor_durumu": rapor_durumu,
            "dil": dil,
            "model_saglayici": saglayici,
        }
    )

    nihai_rapor = {
        "istek": {
            "soru": durum["soru"],
            "ortam": durum.get("ortam"),
            "performans_gereksinimleri": durum.get("performans_gereksinimleri"),
            "tarih_araligi": durum.get("tarih_araligi"),
            "azami_sonuc": durum.get("azami_sonuc", 10),
        },
        "dil": dil,
        "tarih_damgasi": datetime.now(timezone.utc).isoformat(),
        "durum": rapor_durumu,
        "mod": mod,
        "model_saglayici": saglayici,
        "kaynaklar": kaynaklar,
        "belgeler": belgeler,
        "kumeler": kumeler,
        "olgunluk": olgunluk,
        "bulgular": bulgular,
        "sinirlamalar": sinirlamalar,
        "calisma_gunlugu": gunluk,
        "markdown_raporu": markdown_raporu,
    }

    return {
        "nihai_rapor": nihai_rapor,
        "hatalar": hatalar,
        "sinirlamalar": sinirlamalar,
        "calisma_gunlugu": gunluk,
        "model_saglayici": saglayici,
    }
