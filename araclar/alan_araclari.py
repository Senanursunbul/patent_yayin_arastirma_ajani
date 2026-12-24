from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

# Endüstriyel elektrik/enerji ve motor kontrolü için Türkçe + İngilizce eş anlamlı sözlüğü
ES_ANLAMLI_SOZLUK: dict[str, list[str]] = {
    "motor": ["electric motor", "induction motor", "PMSM", "synchronous motor", "electric drive"],
    "enerji": ["energy efficiency", "power loss reduction", "loss minimization", "efficiency optimization"],
    "energy": ["energy efficiency", "power loss reduction", "loss minimization", "efficiency optimization"],
    "verimlilik": ["efficiency", "energy saving", "loss minimization", "high efficiency"],
    "efficiency": ["energy saving", "loss minimization", "power factor improvement"],
    "kontrol": ["control", "field-oriented control", "FOC", "model predictive control", "MPC", "VFD"],
    "control": ["field-oriented control", "FOC", "model predictive control", "MPC", "vector control"],
    "invertör": ["inverter", "variable frequency drive", "VFD", "SiC inverter", "PWM"],
    "inverter": ["variable frequency drive", "VFD", "SiC inverter", "PWM modulation"],
    "bakım": ["predictive maintenance", "fault diagnosis", "condition monitoring", "vibration analysis"],
    "maintenance": ["predictive maintenance", "fault diagnosis", "condition monitoring"],
    "tork": ["torque ripple", "direct torque control", "DTC", "flux weakening"],
    "torque": ["torque ripple", "direct torque control", "DTC", "flux weakening"],
    "ısı": ["thermal management", "cooling", "stator temperature", "loss estimation"],
    "thermal": ["thermal management", "cooling", "stator temperature"],
    "pompa": ["pump drive", "centrifugal pump", "HVAC", "variable speed drive"],
    "hvac": ["variable speed drive", "pump drive", "fan control", "energy recovery"],
}

IPC_CPC_IPUCLARI: list[tuple[str, str]] = [
    ("H02P 21/00", "Elektrik motorlarının vektör / alan yönlendirmeli kontrolü (FOC)"),
    ("H02P 27/06", "AC motorların değişken frekanslı / PWM invertör kontrolü"),
    ("H02P 23/00", "AC motor sürücülerinde verimlilik optimizasyonu ve kayıp azaltma"),
    ("H02K 1/00", "Kalıcı mıknatıslı ve yüksek verimli motor stator/rotor tasarımları"),
    ("G01R 31/34", "Elektrik makinelerinin testi ve durum izlemesi"),
]

# Çevrimdışı / yedek çalışma ve altın set doğrulaması için küratörlü yerel patent veri seti.
# Uluslararası patent kayıtları içerir; aile tekrarları, eksik aile kimliği ve deneysel kanıtlı/kanıtsız örnekler barındırır.
ORNEK_PATENTLER: list[dict[str, Any]] = [
    {
        "tur": "patent",
        "kimlik": "EP3910421A1",
        "baslik": "Loss-Minimizing Field-Oriented Control for Industrial Induction Motors",
        "tarih": "2022-05-18",
        "aile_kimligi": "FAM-FOC-001",
        "doi": None,
        "ozet": (
            "A loss-minimizing field-oriented control (FOC) method for three-phase induction motors "
            "adjusts d-axis magnetizing flux dynamically under partial load. Validated on a 15 kW "
            "factory conveyor pilot line over 1,200 operating hours, achieving 8.4% energy reduction."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=EP3910421A1",
        "ipc_cpc": ["H02P 21/00", "H02P 23/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "US20220140752A1",
        "baslik": "Loss-Minimizing Field-Oriented Control Method for Induction Motors",
        "tarih": "2022-05-05",
        "aile_kimligi": "FAM-FOC-001",
        "doi": None,
        "ozet": (
            "US family member of EP3910421A1 describing dynamic d-axis flux optimization in "
            "field-oriented control for industrial induction motors to reduce core and copper losses."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=US20220140752A1",
        "ipc_cpc": ["H02P 21/00", "H02P 23/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "EP4021988B1",
        "baslik": "Finite-Control-Set Model Predictive Control with Switching Loss Penalty for Motor Drives",
        "tarih": "2023-03-11",
        "aile_kimligi": "FAM-MPC-002",
        "doi": None,
        "ozet": (
            "A model predictive control (MPC) controller for variable frequency drives (VFD) "
            "incorporating inverter switching loss terms in the cost function. The specification "
            "discloses control equations and claims without reporting experimental prototype or field test data."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=EP4021988B1",
        "ipc_cpc": ["H02P 27/06", "H02P 23/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "WO2023041120A1",
        "baslik": "Switching-Loss-Aware Model Predictive Control for Industrial VFD Systems",
        "tarih": "2023-03-23",
        "aile_kimligi": "FAM-MPC-002",
        "doi": None,
        "ozet": (
            "PCT publication in the same patent family as EP4021988B1 for switching-loss-aware "
            "model predictive control in industrial motor drives."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=WO2023041120A1",
        "ipc_cpc": ["H02P 27/06"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "US11689145B2",
        "baslik": "Silicon Carbide (SiC) Inverter Adaptive PWM Modulation for High-Efficiency PMSM Drives",
        "tarih": "2023-06-27",
        "aile_kimligi": "FAM-SIC-003",
        "doi": None,
        "ozet": (
            "Adaptive space-vector PWM modulation tailored for SiC MOSFET inverters driving "
            "permanent magnet synchronous motors (PMSM). Tested on a 50 kW laboratory dynamometer "
            "testbench showing 2.3% inverter efficiency gain at partial loads."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=US11689145B2",
        "ipc_cpc": ["H02P 27/06", "H02K 1/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "EP4155901A1",
        "baslik": "Adaptive PWM Modulation for SiC Inverter Fed Permanent Magnet Motors",
        "tarih": "2023-03-29",
        "aile_kimligi": "FAM-SIC-003",
        "doi": None,
        "ozet": (
            "European counterpart of US11689145B2 covering adaptive PWM switching frequency "
            "selection for SiC inverters in industrial PMSM drives."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=EP4155901A1",
        "ipc_cpc": ["H02P 27/06"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "CN115987234A",
        "baslik": "Sensorless Direct Torque Control for Switched Reluctance Industrial Motors",
        "tarih": "2023-04-14",
        "aile_kimligi": None,  # Eksik aile kimliği testi için kasıtlı None
        "doi": None,
        "ozet": (
            "A sensorless direct torque control (DTC) scheme for switched reluctance motors (SRM) "
            "aimed at reducing torque ripple and improving energy efficiency in industrial pump drives. "
            "Only conceptual control architecture is summarized; no testbench or field evidence is provided."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=CN115987234A",
        "ipc_cpc": ["H02P 21/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "EP4191302A1",
        "baslik": "Motor Current Signature Analysis for Predictive Bearing Fault Diagnosis in VFD Drives",
        "tarih": "2023-06-07",
        "aile_kimligi": "FAM-PM-004",
        "doi": None,
        "ozet": (
            "Non-invasive motor current signature analysis (MCSA) embedded in an industrial variable "
            "frequency drive to detect bearing wear and rotor bar faults before efficiency degradation. "
            "Deployed in commercial factory installations across 40+ pumping stations."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=EP4191302A1",
        "ipc_cpc": ["G01R 31/34", "H02P 27/06"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "patent",
        "kimlik": "US11402991B1",
        "baslik": "Automated Packaging Conveyor Label Printer Alignment Mechanism",
        "tarih": "2022-08-02",
        "aile_kimligi": "FAM-IRR-999",
        "doi": None,
        "ozet": (
            "A mechanical roller alignment assembly for thermal barcode label printers on retail "
            "packaging lines. Unrelated to motor energy efficiency or power electronics."
        ),
        "baglanti": "https://worldwide.espacenet.com/patent/search?q=US11402991B1",
        "ipc_cpc": ["B65C 9/00"],
        "koken": "yerel_ornek",
    },
]

ORNEK_MAKALELER: list[dict[str, Any]] = [
    {
        "tur": "makale",
        "kimlik": "W4385120001",
        "baslik": "Online Loss-Minimizing Field-Oriented Control of Industrial Induction Motors Under Variable Load",
        "tarih": "2023-09-12",
        "aile_kimligi": None,
        "doi": "10.1109/TIE.2023.3291001",
        "ozet": (
            "This paper presents an online loss-minimization algorithm integrated with field-oriented "
            "control (FOC) for IE3/IE4 industrial induction motors. Experimental validation on a 22 kW "
            "laboratory dynamometer testbench demonstrates up to 7.8% power loss reduction at 25-60% load."
        ),
        "baglanti": "https://doi.org/10.1109/TIE.2023.3291001",
        "ipc_cpc": ["H02P 21/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4385120001-DUP",
        "baslik": "Online Loss-Minimizing Field-Oriented Control of Industrial Induction Motors (Preprint)",
        "tarih": "2023-08-01",
        "aile_kimligi": None,
        "doi": "https://doi.org/10.1109/TIE.2023.3291001",
        "ozet": "Duplicate preprint record with identical DOI for testing DOI deduplication.",
        "baglanti": "https://doi.org/10.1109/TIE.2023.3291001",
        "ipc_cpc": ["H02P 21/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4391044512",
        "baslik": "Model Predictive Control Strategies for Energy-Efficient Industrial Motor Drives: A Review and Benchmark",
        "tarih": "2024-02-15",
        "aile_kimligi": None,
        "doi": "10.1109/TPEL.2024.3358120",
        "ozet": (
            "Comparative benchmark of finite-control-set model predictive control (MPC) versus classical "
            "FOC and DTC on a 10 kW hardware-in-the-loop laboratory testbench. MPC reduced inverter "
            "switching losses by 14% while maintaining low torque ripple."
        ),
        "baglanti": "https://doi.org/10.1109/TPEL.2024.3358120",
        "ipc_cpc": ["H02P 27/06"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4398211094",
        "baslik": "Wide-Bandgap SiC Inverter Modulation Techniques for High-Efficiency PMSM Industrial Drives",
        "tarih": "2024-05-20",
        "aile_kimligi": None,
        "doi": "10.1109/JESTPE.2024.3390112",
        "ozet": (
            "Evaluates discontinuous PWM and adaptive switching frequency control in SiC-based "
            "variable frequency drives for PMSM compressors. Field pilot in an industrial HVAC plant "
            "confirmed 4.1% system-level energy savings over 6 months."
        ),
        "baglanti": "https://doi.org/10.1109/JESTPE.2024.3390112",
        "ipc_cpc": ["H02P 27/06", "H02K 1/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4399007721",
        "baslik": "Direct Torque Control with Flux Optimization for Switched Reluctance Motors in Pump Applications",
        "tarih": "2023-11-04",
        "aile_kimligi": None,
        "doi": "10.1109/TEC.2023.3318842",
        "ozet": (
            "Proposes an analytical torque-sharing and direct torque control (DTC) framework for "
            "switched reluctance motors. Evaluated strictly via MATLAB/Simulink computer simulation; "
            "physical prototype testing is left for future work."
        ),
        "baglanti": "https://doi.org/10.1109/TEC.2023.3318842",
        "ipc_cpc": ["H02P 21/00"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4401203344",
        "baslik": "Inverter-Integrated Motor Current Signature Analysis for Condition Monitoring of Industrial Drives",
        "tarih": "2024-07-10",
        "aile_kimligi": None,
        "doi": "10.1016/j.ymssp.2024.111420",
        "ozet": (
            "Demonstrates real-time bearing fault diagnosis and efficiency drift detection using "
            "VFD phase current sensors. Validated in a 12-month industrial pilot across 18 motors "
            "in a water treatment plant."
        ),
        "baglanti": "https://doi.org/10.1016/j.ymssp.2024.111420",
        "ipc_cpc": ["G01R 31/34"],
        "koken": "yerel_ornek",
    },
    {
        "tur": "makale",
        "kimlik": "W4311009999",
        "baslik": "Nutritional Composition of Mediterranean Olive Cultivars Under Drip Irrigation",
        "tarih": "2022-04-11",
        "aile_kimligi": None,
        "doi": "10.1016/j.agwat.2022.107601",
        "ozet": (
            "Agronomic study of irrigation schedules and polyphenol content in olive orchards. "
            "Unrelated to electric motors or industrial energy control."
        ),
        "baglanti": "https://doi.org/10.1016/j.agwat.2022.107601",
        "ipc_cpc": [],
        "koken": "yerel_ornek",
    },
]


def ozet_karmasi_hesapla(icerik: str) -> str:
    """Kaynak izlenebilirliği için kısa deterministik SHA-256 karması döndürür."""
    return hashlib.sha256(icerik.encode("utf-8")).hexdigest()[:16]


def doi_normalize_et(doi: str | None) -> str | None:
    if not doi:
        return None
    temiz = doi.strip().lower()
    temiz = re.sub(r"^https?://(dx\.)?doi\.org/", "", temiz)
    return temiz or None


def kelimelere_ayir(metin: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9çğıöşüÇĞIÖŞÜ\-]+", metin.lower())


def soru_dilini_tespit_et(soru: str) -> str:
    """
    Kullanıcının sorduğu sorunun dilini tespit eder ('tr' veya 'en').
    Çok dilli kullanım: İngilizce soruya İngilizce, Türkçe soruya Türkçe rapor üretilir.
    """
    if re.search(r"[çğıöşüÇĞİÖŞÜ]", soru):
        return "tr"
    kelimeler = set(kelimelere_ayir(soru))
    turkce_ipuclari = {
        "icin", "ve", "ile", "bir", "nelerdir", "nasil", "motorlarda",
        "enerji", "verimlilik", "kontrol", "yontemleri", "yontem", "nedir",
        "hakkinda", "arastir", "patent", "yayin", "hangi", "olan",
    }
    ingilizce_ipuclari = {
        "what", "how", "which", "for", "with", "and", "the", "are", "is",
        "methods", "control", "efficiency", "industrial", "drives", "motors",
        "inverter", "bearing", "fault", "diagnosis", "modulation", "torque",
    }
    tr_skor = len(kelimeler & turkce_ipuclari)
    en_skor = len(kelimeler & ingilizce_ipuclari)
    if en_skor > tr_skor:
        return "en"
    return "tr"


def teknik_sorgulari_genislet(
    soru: str,
    ortam: str | None = None,
    performans_gereksinimleri: str | None = None,
    tekrar_sayisi: int = 0,
    revizyon_talimati: str | None = None,
) -> dict[str, Any]:
    """TS-01: Teknik problemi anahtar kelimelere, eş anlamlılara, IPC/CPC kodlarına ve sorgulara ayırır."""
    kelimeler = kelimelere_ayir(soru)
    durak_kelimeler = {
        "için", "ve", "ile", "bir", "bu", "nelerdir", "nasıl", "en", "the", "for", "and",
        "in", "of", "to", "a", "an", "what", "are", "is", "how", "on", "with", "da", "de",
    }
    anahtar_kelimeler = [k for k in dict.fromkeys(kelimeler) if len(k) > 2 and k not in durak_kelimeler]

    es_anlamlilar: list[str] = []
    for ak in anahtar_kelimeler:
        for kok, degerler in ES_ANLAMLI_SOZLUK.items():
            if kok in ak or ak in kok:
                for d in degerler:
                    if d not in es_anlamlilar:
                        es_anlamlilar.append(d)

    # Motor/enerji alanı eşleştiyse alan sorgularını zenginleştir;
    # farklı bir teknik konu sorulduysa kullanıcının kendi sorusunu koru!
    if es_anlamlilar:
        ipc_kodlari = [kod for kod, _ in IPC_CPC_IPUCLARI[:4]]
        temel_sorgu = " ".join(es_anlamlilar[:4])
        sorgular = [
            temel_sorgu,
            "industrial electric motor energy efficiency control FOC MPC",
        ]
        if ortam:
            sorgular.append(f"{temel_sorgu} {ortam}")
        if performans_gereksinimleri:
            sorgular.append(f"{temel_sorgu} {performans_gereksinimleri}")
        if tekrar_sayisi > 0:
            sorgular.append("SiC inverter PWM PMSM induction motor loss minimization predictive maintenance")
    else:
        ipc_kodlari = []
        temel_sorgu = soru.strip()
        sorgular = [temel_sorgu]
        if ortam:
            sorgular.append(f"{temel_sorgu} {ortam}")
        if performans_gereksinimleri:
            sorgular.append(f"{temel_sorgu} {performans_gereksinimleri}")

    if tekrar_sayisi > 0 and revizyon_talimati:
        sorgular.append(revizyon_talimati[:120])

    tekil_sorgular = list(dict.fromkeys(s.strip() for s in sorgular if s.strip()))

    return {
        "anahtar_kelimeler": anahtar_kelimeler[:10],
        "es_anlamlilar": es_anlamlilar[:12],
        "ipc_cpc_kodlari": ipc_kodlari,
        "arama_sorgulari": tekil_sorgular[:5],
    }


def kaynak_kaydi_olustur(belge: dict[str, Any], konumlayici: str) -> dict[str, Any]:
    """Normalize edilmiş KaynakKaydi sözlüğü üretir."""
    belge_kimlik = str(belge.get("kimlik", "bilinmiyor"))
    baslik = str(belge.get("baslik", "Başlıksız"))
    ozet = str(belge.get("ozet", ""))
    baglanti = str(belge.get("baglanti", ""))
    koken = belge.get("koken", "yerel_ornek")
    if koken not in ("canli", "yerel_ornek"):
        koken = "yerel_ornek"
    kaynak_kimligi = f"KYN-{belge_kimlik}"
    return {
        "kimlik": kaynak_kimligi,
        "baslik": baslik,
        "baglanti": baglanti,
        "alinma_zamani": datetime.now(timezone.utc).isoformat(),
        "konumlayici": konumlayici,
        "ozet_karmasi": ozet_karmasi_hesapla(f"{belge_kimlik}|{baslik}|{ozet}"),
        "koken": koken,
    }


def belgeleri_tekillestir(
    belgeler: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    TS-03: Akademik yayınları DOI/kimlik ile, patentleri doğrulanmış aile_kimligi ile tekilleştirir.
    Aynı ailede daha zengin özete sahip (ör. deneysel kanıtlı tescilli patent) belgeyi ana temsilci seçer.
    Aile kimliği olmayan patentleri tahmini grup olarak işaretler.
    """
    gorulen_doiler: dict[str, int] = {}
    gorulen_aileler: dict[str, int] = {}
    gorulen_kimlikler: dict[str, int] = {}
    tekil_liste: list[dict[str, Any]] = []

    elenen_aile_tekrari = 0
    elenen_doi_tekrari = 0
    elenen_kimlik_tekrari = 0
    tahmini_aile_sayisi = 0

    for ham in belgeler:
        belge = dict(ham)
        belge_turu = belge.get("tur", "makale")
        belge_kimligi = str(belge.get("kimlik", "")).strip()
        norm_doi = doi_normalize_et(belge.get("doi"))
        belge["doi"] = norm_doi
        belge.setdefault("birlestirilen_tekrarlar", [])

        if belge_kimligi in gorulen_kimlikler:
            elenen_kimlik_tekrari += 1
            continue

        if belge_turu == "patent":
            aile_kimligi = belge.get("aile_kimligi")
            if aile_kimligi:
                belge["aile_guven_duzeyi"] = "dogrulanmis"
                if aile_kimligi in gorulen_aileler:
                    ana_indeks = gorulen_aileler[aile_kimligi]
                    ana_belge = tekil_liste[ana_indeks]
                    if len(belge.get("ozet", "")) > len(ana_belge.get("ozet", "")):
                        eski_kimlik = ana_belge["kimlik"]
                        belge["birlestirilen_tekrarlar"] = list(
                            dict.fromkeys(ana_belge.get("birlestirilen_tekrarlar", []) + [eski_kimlik])
                        )
                        tekil_liste[ana_indeks] = belge
                    else:
                        ana_belge["birlestirilen_tekrarlar"] = list(
                            dict.fromkeys(ana_belge.get("birlestirilen_tekrarlar", []) + [belge_kimligi])
                        )
                    elenen_aile_tekrari += 1
                    continue
                gorulen_aileler[aile_kimligi] = len(tekil_liste)
            else:
                belge["aile_guven_duzeyi"] = "tahmini"
                tahmini_aile_sayisi += 1
        else:
            belge["aile_guven_duzeyi"] = "yok"
            if norm_doi and norm_doi in gorulen_doiler:
                ana_belge = tekil_liste[gorulen_doiler[norm_doi]]
                ana_belge["birlestirilen_tekrarlar"] = list(
                    dict.fromkeys(ana_belge.get("birlestirilen_tekrarlar", []) + [belge_kimligi])
                )
                elenen_doi_tekrari += 1
                continue
            if norm_doi:
                gorulen_doiler[norm_doi] = len(tekil_liste)

        gorulen_kimlikler[belge_kimligi] = len(tekil_liste)
        tekil_liste.append(belge)

    istatistik = {
        "girdi_sayisi": len(belgeler),
        "cikti_sayisi": len(tekil_liste),
        "elenen_aile_tekrari": elenen_aile_tekrari,
        "elenen_doi_tekrari": elenen_doi_tekrari,
        "elenen_kimlik_tekrari": elenen_kimlik_tekrari,
        "tahmini_aile_sayisi": tahmini_aile_sayisi,
    }
    return tekil_liste, istatistik


def ilgililik_puanla(
    soru: str,
    anahtar_kelimeler: list[str],
    es_anlamlilar: list[str],
    belgeler: list[dict[str, Any]],
    azami_sonuc: int = 10,
    asgari_esik: float = 0.25,
    dil: str = "tr",
) -> list[dict[str, Any]]:
    """TS-04: Şeffaf ilgililik puanı [0, 1] hesaplar ve ilgisiz belgeleri eler."""
    sorgu_terimleri = set(kelimelere_ayir(soru))
    genis_terimler: set[str] = set()
    for terim in anahtar_kelimeler + es_anlamlilar:
        genis_terimler.update(kelimelere_ayir(terim))
    tum_terimler = {t for t in (sorgu_terimleri | genis_terimler) if len(t) > 2}

    puanli: list[dict[str, Any]] = []
    for ham in belgeler:
        belge = dict(ham)
        baslik_kelimeleri = set(kelimelere_ayir(belge.get("baslik", "")))
        ozet_kelimeleri = set(kelimelere_ayir(belge.get("ozet", "")))

        baslik_eslesme = sorted(tum_terimler & baslik_kelimeleri)
        ozet_eslesme = sorted(tum_terimler & ozet_kelimeleri)

        ham_puan = min(1.0, (len(baslik_eslesme) * 0.18) + (len(ozet_eslesme) * 0.08))
        puan = round(ham_puan, 3)

        belge["ilgililik"] = puan
        eslesen_onizleme = ", ".join(list(dict.fromkeys(baslik_eslesme + ozet_eslesme))[:6])
        if dil == "en":
            belge["ilgililik_gerekcesi"] = (
                f"Matched technical terms ({len(baslik_eslesme)} title, {len(ozet_eslesme)} abstract): {eslesen_onizleme}"
                if eslesen_onizleme
                else "No significant technical term overlap with the query."
            )
        else:
            belge["ilgililik_gerekcesi"] = (
                f"Eşleşen teknik terimler ({len(baslik_eslesme)} başlık, {len(ozet_eslesme)} özet): {eslesen_onizleme}"
                if eslesen_onizleme
                else "Sorgu ile anlamlı teknik terim örtüşmesi bulunamadı."
            )

        if puan >= asgari_esik:
            puanli.append(belge)

    puanli.sort(key=lambda b: (b["ilgililik"], b.get("tarih", "")), reverse=True)
    return puanli[:azami_sonuc]


KUME_KURALLARI: list[tuple[str, str, str, list[str]]] = [
    (
        "KM-FOC",
        "Alan Yönlendirmeli Kontrol (FOC) ve Kayıp Azaltma",
        "Field-Oriented Control (FOC) & Loss Minimization",
        ["field-oriented", "foc", "d-axis", "flux", "induction motor", "loss-minimiz"],
    ),
    (
        "KM-MPC",
        "Motor Sürücüleri için Model Öngörülü Kontrol (MPC)",
        "Model Predictive Control (MPC) for Motor Drives",
        ["model predictive", "mpc", "finite-control-set", "switching loss"],
    ),
    (
        "KM-SIC",
        "Geniş Bant Aralıklı (SiC) İnvertör ve Uyarlanabilir PWM",
        "Wide-Bandgap (SiC) Inverter & Adaptive PWM",
        ["sic", "silicon carbide", "pwm", "pmsm", "wide-bandgap", "inverter"],
    ),
    (
        "KM-DTC",
        "Doğrudan Tork Kontrolü (DTC) ve Anahtarlamalı Relüktans Motorlar",
        "Direct Torque Control (DTC) & Switched Reluctance Drives",
        ["direct torque", "dtc", "switched reluctance", "srm", "torque ripple"],
    ),
    (
        "KM-BM",
        "İnvertör Entegre Kestirimci Bakım ve Arıza Tanısı",
        "Inverter-Integrated Predictive Maintenance & Diagnostics",
        ["predictive maintenance", "current signature", "mcsa", "bearing", "fault diagnosis", "condition monitoring"],
    ),
]


def teknolojileri_kumele(belgeler: list[dict[str, Any]], dil: str = "tr") -> list[dict[str, Any]]:
    """TS-04: İlgili belgeleri teknik teknoloji kümelerine ayırır."""
    kovalar: dict[str, dict[str, Any]] = {}

    for belge in belgeler:
        metin = f"{belge.get('baslik', '')} {belge.get('ozet', '')}".lower()
        atanan_kimlik = "KM-GENEL"
        atanan_ad = (
            "General Electric Drive & Energy Control"
            if dil == "en"
            else "Genel Elektrik Sürücü ve Enerji Kontrolü"
        )

        en_yuksek_eslesme = 0
        for kid, tr_ad, en_ad, ipuclari in KUME_KURALLARI:
            eslesme = sum(1 for ipucu in ipuclari if ipucu in metin)
            if eslesme > en_yuksek_eslesme:
                en_yuksek_eslesme = eslesme
                atanan_kimlik = kid
                atanan_ad = en_ad if dil == "en" else tr_ad

        if atanan_kimlik not in kovalar:
            kovalar[atanan_kimlik] = {
                "kume_kimligi": atanan_kimlik,
                "teknoloji": atanan_ad,
                "belge_kimlikleri": [],
                "patent_sayisi": 0,
                "makale_sayisi": 0,
                "ozet": "",
            }
        kova = kovalar[atanan_kimlik]
        kova["belge_kimlikleri"].append(belge["kimlik"])
        if belge.get("tur") == "patent":
            kova["patent_sayisi"] += 1
        else:
            kova["makale_sayisi"] += 1

    kumeler = list(kovalar.values())
    for k in kumeler:
        if dil == "en":
            k["ozet"] = (
                f"{k['patent_sayisi']} patent(s) and {k['makale_sayisi']} academic paper(s) "
                f"covering {k['teknoloji']}."
            )
        else:
            k["ozet"] = (
                f"{k['teknoloji']} alanında {k['patent_sayisi']} patent ve "
                f"{k['makale_sayisi']} akademik makale."
            )
    kumeler.sort(key=lambda k: len(k["belge_kimlikleri"]), reverse=True)
    return kumeler


# Katı TRL kanıt seviyeleri — patent verilmesi tek başına ASLA TRL kanıtı sayılmaz (TS-05).
TRL_KANIT_SEVIYELERI: list[tuple[int, list[str], str, str]] = [
    (
        9,
        ["commercial factory installations", "mass production", "commercial deployment", "proven in commercial"],
        "Kaynak özetinde ticari saha kurulumu ve operasyonel kullanım belgelenmiştir.",
        "Commercial operational deployment reported in source abstract.",
    ),
    (
        7,
        ["factory conveyor pilot", "industrial pilot", "field pilot", "plant confirmed", "operating hours"],
        "Sistem prototipi gerçek endüstriyel işletme ortamında pilot olarak doğrulanmıştır.",
        "System prototype demonstrated in an operational industrial environment.",
    ),
    (
        4,
        ["laboratory dynamometer", "laboratory testbench", "hardware-in-the-loop", "experimental validation on a"],
        "Bileşen/kontrolcü laboratuvar test düzeneğinde deneysel olarak doğrulanmıştır.",
        "Component/controller validated on a laboratory testbench.",
    ),
    (
        3,
        ["matlab/simulink", "computer simulation", "numerical simulation"],
        "Yalnızca analitik ve bilgisayar simülasyonu kanıtı mevcuttur (fiziksel prototip yok).",
        "Analytical and simulation proof-of-concept only (no physical prototype evidence).",
    ),
]


def kanittan_trl_degerlendir(
    kumeler: list[dict[str, Any]],
    belgeler: list[dict[str, Any]],
    dil: str = "tr",
) -> list[dict[str, Any]]:
    """
    TS-05: YALNIZCA özetlerde somut deney/ortam kanıtı varsa TRL 1-9 atar.
    Patent belgesi tek başına TRL kanıtı değildir; kanıt yoksa trl_veya_belirsiz=None döner.
    """
    belge_sozlugu = {b["kimlik"]: b for b in belgeler}
    degerlendirmeler: list[dict[str, Any]] = []

    for kume in kumeler:
        en_yuksek_trl: int | None = None
        kanit_kimlikleri: list[str] = []
        en_iyi_gerekce = ""

        for b_kimlik in kume["belge_kimlikleri"]:
            belge = belge_sozlugu.get(b_kimlik)
            if not belge:
                continue
            ozet_kucuk = belge.get("ozet", "").lower()

            # Olumsuz ifade koruması: deney/test verisi olmadığını açıkça söyleyen özetleri atla
            if any(
                ifade in ozet_kucuk
                for ifade in (
                    "without reporting experimental",
                    "no testbench or field evidence",
                    "no experimental data",
                )
            ):
                continue

            for trl_duzeyi, ipuclari, tr_gerekce, en_gerekce in TRL_KANIT_SEVIYELERI:
                if any(ipucu in ozet_kucuk for ipucu in ipuclari):
                    kanit_kimlikleri.append(b_kimlik)
                    if en_yuksek_trl is None or trl_duzeyi > en_yuksek_trl:
                        en_yuksek_trl = trl_duzeyi
                        en_iyi_gerekce = en_gerekce if dil == "en" else tr_gerekce
                    break

        if en_yuksek_trl is None:
            gerekce = (
                "Uncertain (TRL not assigned): Retrieved abstracts contain no verified "
                "experimental, testbench, or operational environment evidence. "
                "Patent publication/grant alone is not sufficient TRL evidence."
                if dil == "en"
                else (
                    "Belirsiz (TRL atanmadı): İncelenen özetlerde doğrulanmış deney, test düzeneği "
                    "veya saha ortamı kanıtı bulunmamaktadır. Patent verilmesi tek başına TRL kanıtı değildir."
                )
            )
            degerlendirmeler.append(
                {
                    "kume_kimligi": kume["kume_kimligi"],
                    "teknoloji": kume["teknoloji"],
                    "trl_veya_belirsiz": None,
                    "kanit_kimlikleri": [],
                    "gerekce": gerekce,
                }
            )
        else:
            tekil_kanitlar = list(dict.fromkeys(kanit_kimlikleri))
            gerekce = (
                f"TRL {en_yuksek_trl} supported by {', '.join(tekil_kanitlar)}: {en_iyi_gerekce}"
                if dil == "en"
                else f"TRL {en_yuksek_trl} ({', '.join(tekil_kanitlar)} kanıtıyla): {en_iyi_gerekce}"
            )
            degerlendirmeler.append(
                {
                    "kume_kimligi": kume["kume_kimligi"],
                    "teknoloji": kume["teknoloji"],
                    "trl_veya_belirsiz": en_yuksek_trl,
                    "kanit_kimlikleri": tekil_kanitlar,
                    "gerekce": gerekce,
                }
            )

    return degerlendirmeler
