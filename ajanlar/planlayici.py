from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from ajanlar.model import guvenli_metin_uret, sohbet_modelini_getir
from araclar.alan_araclari import soru_dilini_tespit_et, teknik_sorgulari_genislet
from uygulama.durum import AjanDurumu

PLANLAYICI_SISTEM_KOMUTU = (
    "Sen bir Patent ve Akademik Yayın Araştırma sisteminde Planlayıcı ajansın. "
    "SADECE geçerli JSON döndür. Anahtarlar: alt_gorevler (list[str]), ek_sorgular (list[str]). "
    "ek_sorgular uluslararası akademik makale ve patent veritabanları için İngilizce teknik sorgular olsun. "
    "alt_gorevler kullanıcının soru dilinde (Türkçe veya İngilizce) olsun."
)


def planlayici_dugumu(durum: AjanDurumu) -> dict[str, Any]:
    """Teknik soruyu yapılandırılmış alt görevlere, anahtar kelimelere ve arama sorgularına böler."""
    soru = durum["soru"]
    dil = durum.get("dil") or soru_dilini_tespit_et(soru)
    tekrar_sayisi = durum.get("tekrar_sayisi", 0)
    onceki_denetim = durum.get("denetim") or {}
    revizyon_talimati = onceki_denetim.get("revizyon_talimati")

    genisletilmis = teknik_sorgulari_genislet(
        soru=soru,
        ortam=durum.get("ortam"),
        performans_gereksinimleri=durum.get("performans_gereksinimleri"),
        tekrar_sayisi=tekrar_sayisi,
        revizyon_talimati=revizyon_talimati,
    )

    if dil == "en":
        alt_gorevler = [
            "Decompose technical problem into keywords, synonyms, and IPC/CPC classes.",
            "Retrieve international academic papers via MCP (OpenAlex).",
            "Retrieve patent metadata and family records via MCP.",
            "Deduplicate records by DOI and verified patent family_id.",
            "Score relevance, cluster technologies, and assess evidence-backed TRL.",
        ]
    else:
        alt_gorevler = [
            "Teknik problemi anahtar kelimelere, eş anlamlılara ve IPC/CPC sınıflarına ayır.",
            "MCP üzerinden uluslararası akademik yayınları (OpenAlex) topla.",
            "MCP üzerinden patent üst verilerini ve aile kayıtlarını topla.",
            "DOI ve doğrulanmış patent aile kimliğine göre tekrarları ele.",
            "İlgililik puanı üret, teknolojileri kümele ve kanıta dayalı TRL değerlendir.",
        ]

    model, saglayici = sohbet_modelini_getir()
    hatalar = list(durum.get("hatalar", []))
    sorgular = list(genisletilmis["arama_sorgulari"])

    if model is not None:
        kullanici_komutu = (
            f"Soru: {soru}\n"
            f"Dil: {dil}\n"
            f"Ortam: {durum.get('ortam') or 'belirtilmedi'}\n"
            f"Performans gereksinimleri: {durum.get('performans_gereksinimleri') or 'belirtilmedi'}\n"
            f"Tekrar sayısı: {tekrar_sayisi}\n"
            f"Revizyon notu: {revizyon_talimati or 'yok'}"
        )
        icerik, hata = guvenli_metin_uret(model, PLANLAYICI_SISTEM_KOMUTU, kullanici_komutu)
        if hata:
            hatalar.append(hata)
        elif icerik:
            try:
                temiz = icerik.strip().strip("`")
                if temiz.startswith("json"):
                    temiz = temiz[4:].strip()
                ayristirilmis = json.loads(temiz)
                if isinstance(ayristirilmis.get("alt_gorevler"), list) and ayristirilmis["alt_gorevler"]:
                    alt_gorevler = [str(g) for g in ayristirilmis["alt_gorevler"][:6]]
                if isinstance(ayristirilmis.get("ek_sorgular"), list):
                    # LLM'in ürettiği İngilizce teknik sorguyu uluslararası arama için öne al
                    eklenenler = [
                        str(s).strip() for s in ayristirilmis["ek_sorgular"][:2] if str(s).strip()
                    ]
                    if eklenenler and not genisletilmis["es_anlamlilar"]:
                        sorgular = eklenenler + [s for s in sorgular if s not in eklenenler]
                        genisletilmis["es_anlamlilar"] = eklenenler
                    else:
                        for s_metin in eklenenler:
                            if s_metin not in sorgular:
                                sorgular.append(s_metin)
            except Exception:  # noqa: BLE001
                pass  # JSON dışı LLM çıktısında deterministik plan korunur

    plan = {
        "alt_gorevler": alt_gorevler,
        "anahtar_kelimeler": genisletilmis["anahtar_kelimeler"],
        "es_anlamlilar": genisletilmis["es_anlamlilar"],
        "ipc_cpc_kodlari": genisletilmis["ipc_cpc_kodlari"],
        "arama_sorgulari": sorgular[:5],
        "gerekli_araclar": ["akademik_makale_ara", "arxiv_makale_ara", "patent_ara"],
        "revizyon_notu": revizyon_talimati,
    }

    gunluk = list(durum.get("calisma_gunlugu", []))
    gunluk.append(
        {
            "adim": "planlayici",
            "tekrar_sayisi": tekrar_sayisi,
            "zaman": datetime.now(timezone.utc).isoformat(),
            "uretilen_sorgu_sayisi": len(plan["arama_sorgulari"]),
            "dil": dil,
            "model_saglayici": saglayici,
        }
    )

    return {
        "dil": dil,
        "plan": plan,
        "hatalar": hatalar,
        "calisma_gunlugu": gunluk,
        "model_saglayici": saglayici,
    }
