from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any

from degerlendirme.olcutler import degerlendirme_ozeti_cikar, gorev_olcutlerini_hesapla
from uygulama.akis import arastirma_akisi

DEGERLENDIRME_DIZINI = Path(__file__).resolve().parent
ALTIN_GOREVLER_YOLU = DEGERLENDIRME_DIZINI / "altin_gorevler.json"
RAPOR_CIKTI_YOLU = DEGERLENDIRME_DIZINI / "son_degerlendirme_raporu.json"


async def degerlendirmeyi_calistir(canli_kaynak_kullan: bool = False) -> dict[str, Any]:
    """Tüm altın görevleri derlenmiş LangGraph akışından geçirip puanlar."""
    gorevler: list[dict[str, Any]] = json.loads(
        ALTIN_GOREVLER_YOLU.read_text(encoding="utf-8")
    )
    sonuclar: list[dict[str, Any]] = []

    for gorev in gorevler:
        baslangic = time.perf_counter()
        durum = await arastirma_akisi.ainvoke(
            {
                "soru": gorev["soru"],
                "ortam": gorev.get("ortam"),
                "performans_gereksinimleri": gorev.get("performans_gereksinimleri"),
                "azami_sonuc": 10,
                "canli_kaynak_kullan": canli_kaynak_kullan,
                "kanitlar": [],
                "bulgular": [],
                "hatalar": [],
                "kaynaklar": [],
                "belgeler": [],
                "kumeler": [],
                "olgunluk": [],
                "sinirlamalar": [],
                "calisma_gunlugu": [],
                "tekrar_sayisi": 0,
            }
        )
        gecikme_ms = (time.perf_counter() - baslangic) * 1000
        rapor = durum["nihai_rapor"]
        olcut = gorev_olcutlerini_hesapla(gorev, rapor, gecikme_ms)
        sonuclar.append(olcut)

    ozet = degerlendirme_ozeti_cikar(sonuclar)
    cikti = {"ozet": ozet, "sonuclar": sonuclar}
    RAPOR_CIKTI_YOLU.write_text(
        json.dumps(cikti, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return cikti


def ana() -> None:
    # Sabit havuz değerlendirmesi için deterministik modda çalıştırılır
    os.environ.setdefault("LLM_PROVIDER", "taklit")
    cikti = asyncio.run(degerlendirmeyi_calistir(canli_kaynak_kullan=False))
    ozet = cikti["ozet"]
    print("\n=== Patent ve Akademik Yayın Araştırma Ajanı — Değerlendirme Özeti ===")
    print(f"Geçen Görevler:          {ozet['gecen_gorev']}/{ozet['toplam_gorev']} (%{ozet['basari_orani']*100:.1f})")
    print(f"Ortalama Precision@10:   %{ozet['ortalama_kesinlik_10']*100:.1f}")
    print(f"Ortalama Recall:         %{ozet['ortalama_duyarlilik']*100:.1f}")
    print(f"Ortalama Tekilleştirme:  %{ozet['ortalama_tekillestirme_orani']*100:.1f}")
    print(f"Uydurma Belge:           {ozet['toplam_uydurma_belge']} (hedef: 0)")
    print(f"Kanıtsız TRL:            {ozet['toplam_kanitsiz_trl']} (hedef: 0)")
    print(f"Ortalama Gecikme:        {ozet['ortalama_gecikme_ms']} ms")
    print("\nGörev Bazlı Detay:")
    for s in cikti["sonuclar"]:
        etiket = "GECTI" if s["gecti"] else "KALDI"
        print(
            f"  [{etiket}] {s['gorev_kimligi']} | P@10={s['kesinlik_10']:.2f} "
            f"Recall={s['duyarlilik']:.2f} Tekil={s['tekillestirme_orani']:.2f} "
            f"Uydurma={s['uydurma_belge']} KanitsizTRL={s['kanitsiz_trl']} "
            f"({s['gecikme_ms']} ms)"
        )


if __name__ == "__main__":
    ana()
