from __future__ import annotations

import json
import os
import time
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

from araclar.alan_araclari import ORNEK_MAKALELER, ORNEK_PATENTLER, kelimelere_ayir

mcp_sunucu = FastMCP("patent-yayin-arastirma-mcp")


def _openalex_ozet_birlestir(ters_dizin: dict[str, list[int]] | None) -> str:
    """OpenAlex abstract_inverted_index alanından düz metin özeti geri oluşturur."""
    if not ters_dizin:
        return ""
    konumlar: dict[int, str] = {}
    for kelime, indeksler in ters_dizin.items():
        for indeks in indeksler:
            konumlar[indeks] = kelime
    return " ".join(konumlar[i] for i in sorted(konumlar))


def _openalex_canli_sorgula(sorgu: str, azami_sonuc: int = 6) -> list[dict[str, Any]]:
    """Ücretsiz ve anahtarsız OpenAlex API üzerinden canlı uluslararası akademik yayınları sorgular."""
    eposta = os.getenv("OPENALEX_EMAIL", "research@example.com")
    zaman_asimi = float(os.getenv("MCP_TIMEOUT_SECONDS", "20"))
    adres = "https://api.openalex.org/works"
    parametreler = {
        "search": sorgu,
        "per-page": min(azami_sonuc, 10),
        "mailto": eposta,
    }
    basliklar = {"User-Agent": f"patent-yayin-arastirma-ajani/0.1 (mailto:{eposta})"}

    son_hata: Exception | None = None
    for deneme in range(2):
        try:
            with httpx.Client(timeout=zaman_asimi, headers=basliklar) as istemci:
                yanit = istemci.get(adres, params=parametreler)
                if yanit.status_code in (429, 500, 502, 503, 504):
                    time.sleep(1.0 * (deneme + 1))
                    continue
                yanit.raise_for_status()
                veri = yanit.json()
                sonuclar: list[dict[str, Any]] = []
                for calisma in veri.get("results", []):
                    calisma_kimligi = str(calisma.get("id", "")).rsplit("/", 1)[-1]
                    ozet = _openalex_ozet_birlestir(calisma.get("abstract_inverted_index"))
                    if not ozet:
                        ozet = (
                            f"OpenAlex metadata record for '{calisma.get('title', 'Untitled')}'. "
                            "Abstract not available in open metadata."
                        )
                    doi = calisma.get("doi")
                    sonuclar.append(
                        {
                            "tur": "makale",
                            "kimlik": calisma_kimligi or "OA-BILINMIYOR",
                            "baslik": calisma.get("title") or "Başlıksız OpenAlex Yayını",
                            "tarih": calisma.get("publication_date")
                            or str(calisma.get("publication_year", "bilinmiyor")),
                            "aile_kimligi": None,
                            "doi": doi,
                            "ozet": ozet[:1200],
                            "baglanti": doi or calisma.get("id") or "https://openalex.org",
                            "ipc_cpc": [],
                            "koken": "canli",
                        }
                    )
                return sonuclar
        except Exception as hata:  # noqa: BLE001
            son_hata = hata
            time.sleep(0.5)

    raise RuntimeError(f"OpenAlex canlı sorgusu başarısız oldu: {son_hata}")


def _yerel_havuzda_ara(
    havuz: list[dict[str, Any]], sorgu: str, azami_sonuc: int
) -> list[dict[str, Any]]:
    """Yerel örnek havuzundaki belgeleri basit kelime örtüşmesine göre sıralar."""
    sorgu_kelimeleri = set(kelimelere_ayir(sorgu))
    puanli: list[tuple[int, dict[str, Any]]] = []
    for oge in havuz:
        metin = set(kelimelere_ayir(f"{oge.get('baslik', '')} {oge.get('ozet', '')}"))
        ortusme = len(sorgu_kelimeleri & metin)
        puanli.append((ortusme, dict(oge)))
    puanli.sort(key=lambda x: x[0], reverse=True)
    return [oge for _, oge in puanli[:azami_sonuc]]


@mcp_sunucu.tool()
def akademik_makale_ara(
    sorgu: str, azami_sonuc: int = 8, canli_kullan: bool = True
) -> str:
    """
    OpenAlex API üzerinden canlı uluslararası akademik yayınları arar.
    Canlı erişim kapalıysa veya hata oluşursa yerel örnek yayın setine güvenli geçiş yapar.
    """
    canli_aktif = canli_kullan and os.getenv("OPENALEX_ENABLED", "true").lower() == "true"
    uyari: str | None = None
    belgeler: list[dict[str, Any]] = []
    koken = "yerel_ornek"

    if canli_aktif:
        try:
            belgeler = _openalex_canli_sorgula(sorgu, azami_sonuc=azami_sonuc)
            if belgeler:
                koken = "canli"
            else:
                uyari = "OpenAlex 0 sonuç döndürdü; yerel örnek makalelere geçildi."
        except Exception as hata:  # noqa: BLE001
            uyari = f"OpenAlex erişilemedi ({hata}); yerel örnek makalelere geçildi."

    if not belgeler:
        belgeler = _yerel_havuzda_ara(ORNEK_MAKALELER, sorgu, azami_sonuc=azami_sonuc)
        koken = "yerel_ornek"

    return json.dumps(
        {
            "arac": "akademik_makale_ara",
            "sorgu": sorgu,
            "koken": koken,
            "uyari": uyari,
            "belgeler": belgeler,
        },
        ensure_ascii=False,
    )


@mcp_sunucu.tool()
def patent_ara(sorgu: str, azami_sonuc: int = 8) -> str:
    """Endüstriyel patent üst verilerini ve aile kayıtlarını yerel patent havuzunda arar."""
    belgeler = _yerel_havuzda_ara(ORNEK_PATENTLER, sorgu, azami_sonuc=azami_sonuc)
    return json.dumps(
        {
            "arac": "patent_ara",
            "sorgu": sorgu,
            "koken": "yerel_ornek",
            "uyari": (
                "Patent araması yerel örnek patent havuzunu kullanmaktadır "
                "(canlı EPO OPS kimlik bilgisi yapılandırılmadı)."
            ),
            "belgeler": belgeler,
        },
        ensure_ascii=False,
    )


@mcp_sunucu.tool()
def patent_ailesi_getir(patent_kimligi: str) -> str:
    """Verilen patent kimliği için bilinen patent ailesi üyelerini döndürür."""
    hedef = next((p for p in ORNEK_PATENTLER if p["kimlik"] == patent_kimligi), None)
    if not hedef:
        return json.dumps(
            {"patent_kimligi": patent_kimligi, "aile_kimligi": None, "uyeler": []},
            ensure_ascii=False,
        )
    aile_id = hedef.get("aile_kimligi")
    if not aile_id:
        return json.dumps(
            {
                "patent_kimligi": patent_kimligi,
                "aile_kimligi": None,
                "uyeler": [patent_kimligi],
                "not": "Doğrulanmış aile kimliği bulunamadı; tahmini tek üyeli grup olarak işaretlendi.",
            },
            ensure_ascii=False,
        )
    uyeler = [p["kimlik"] for p in ORNEK_PATENTLER if p.get("aile_kimligi") == aile_id]
    return json.dumps(
        {"patent_kimligi": patent_kimligi, "aile_kimligi": aile_id, "uyeler": uyeler},
        ensure_ascii=False,
    )


if __name__ == "__main__":
    mcp_sunucu.run(transport="stdio")
