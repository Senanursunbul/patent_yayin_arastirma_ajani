from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from uygulama.durum import AjanDurumu


def denetci_dugumu(durum: AjanDurumu) -> dict[str, Any]:
    """
    Kalite kapısı ve öz-denetim ajanı:
    - Her belgenin gerçek bir kaynak_kimligi taşıdığını doğrular (uydurma belge = 0)
    - Sayısal TRL verilen her kümenin somut kanit_kimlikleri taşıdığını doğrular (kanıtsız TRL = 0)
    - Patent ve akademik yayın kapsamını kontrol eder; eksikse sınırlı yeniden planlama ister
    """
    azami_tekrar = int(os.getenv("MAX_RETRY_COUNT", "2"))
    tekrar_sayisi = int(durum.get("tekrar_sayisi", 0))

    kaynak_sozlugu = {k["kimlik"]: k for k in durum.get("kaynaklar", [])}
    belgeler = list(durum.get("belgeler", []))
    olgunluk = list(durum.get("olgunluk", []))

    sorunlar: list[str] = []

    # 1. Kaynak doğrulama: 0 uydurma belge
    uydurma_belge_sayisi = sum(
        1 for b in belgeler if b.get("kaynak_kimligi") not in kaynak_sozlugu
    )
    if uydurma_belge_sayisi > 0:
        sorunlar.append(f"{uydurma_belge_sayisi} belgede doğrulanmış kaynak kimliği eksik.")

    # 2. Katı TRL doğrulama: 0 kanıtsız TRL
    kanitsiz_trl_sayisi = sum(
        1
        for o in olgunluk
        if o.get("trl_veya_belirsiz") is not None and not o.get("kanit_kimlikleri")
    )
    if kanitsiz_trl_sayisi > 0:
        sorunlar.append(f"{kanitsiz_trl_sayisi} TRL değerlendirmesi kanıt kimliği olmadan atanmış.")

    # 3. Kapsam kontrolü
    patent_sayisi = sum(1 for b in belgeler if b.get("tur") == "patent")
    makale_sayisi = sum(1 for b in belgeler if b.get("tur") == "makale")
    plan = durum.get("plan") or {}
    motor_alani_mi = bool(plan.get("ipc_cpc_kodlari"))

    if len(belgeler) < 2:
        sorunlar.append(f"Yetersiz ilgili belge bulundu ({len(belgeler)} adet); sorgu genişletilmeli.")
    if motor_alani_mi and patent_sayisi == 0:
        sorunlar.append("Mevcut kanıt setinde ilgili patent bulunamadı.")
    if makale_sayisi == 0:
        sorunlar.append("Mevcut kanıt setinde ilgili akademik makale bulunamadı.")

    kaynak_kapsam_orani = (
        round((len(belgeler) - uydurma_belge_sayisi) / len(belgeler), 3)
        if belgeler
        else 0.0
    )

    gecti = len(sorunlar) == 0
    tekrar_dene = (not gecti) and (tekrar_sayisi < azami_tekrar)
    revizyon_talimati = (
        f"Sorguyu konuya uygun İngilizce teknik eş anlamlılarla genişlet. Giderilecek eksikler: {'; '.join(sorunlar)}"
        if tekrar_dene
        else None
    )

    denetim = {
        "gecti": gecti,
        "tekrar_dene": tekrar_dene,
        "sorunlar": sorunlar,
        "revizyon_talimati": revizyon_talimati,
        "uydurma_belge_sayisi": uydurma_belge_sayisi,
        "kanitsiz_trl_sayisi": kanitsiz_trl_sayisi,
        "kaynak_kapsam_orani": kaynak_kapsam_orani,
    }

    gunluk = list(durum.get("calisma_gunlugu", []))
    gunluk.append(
        {
            "adim": "denetci",
            "tekrar_sayisi": tekrar_sayisi,
            "zaman": datetime.now(timezone.utc).isoformat(),
            "gecti": gecti,
            "tekrar_dene": tekrar_dene,
            "sorun_sayisi": len(sorunlar),
        }
    )

    sonraki_tekrar = tekrar_sayisi + 1 if tekrar_dene else tekrar_sayisi

    return {
        "denetim": denetim,
        "tekrar_sayisi": sonraki_tekrar,
        "calisma_gunlugu": gunluk,
    }
