from __future__ import annotations

from araclar.alan_araclari import (
    ORNEK_MAKALELER,
    ORNEK_PATENTLER,
    belgeleri_tekillestir,
    ilgililik_puanla,
    kanittan_trl_degerlendir,
    soru_dilini_tespit_et,
    teknik_sorgulari_genislet,
    teknolojileri_kumele,
)


def test_dil_tespiti_turkce_ve_ingilizce_ayirt_eder():
    assert soru_dilini_tespit_et("Endüstriyel motorlarda enerji verimliliği kontrol yöntemleri nelerdir?") == "tr"
    assert soru_dilini_tespit_et("What are the energy efficiency control methods for industrial motors?") == "en"


def test_sorgu_genisletme_es_anlamli_ve_ipc_kodlari_uretir():
    sonuc = teknik_sorgulari_genislet(
        "Endüstriyel motorlarda enerji verimliliği için kontrol yöntemleri"
    )
    assert len(sonuc["anahtar_kelimeler"]) >= 3
    assert any("field-oriented control" in e.lower() for e in sonuc["es_anlamlilar"])
    assert len(sonuc["ipc_cpc_kodlari"]) >= 2
    assert len(sonuc["arama_sorgulari"]) >= 2


def test_motor_disi_konu_motor_sorgusu_uretmez():
    sonuc = teknik_sorgulari_genislet("Tıbbi görüntülerde yapay zeka ile tümör tespiti")
    assert sonuc["arama_sorgulari"][0] == "Tıbbi görüntülerde yapay zeka ile tümör tespiti"
    assert all("electric motor" not in s.lower() for s in sonuc["arama_sorgulari"])
    assert sonuc["ipc_cpc_kodlari"] == []


def test_tekillestirme_aile_ve_doi_birlestirir_eksik_aileyi_isaretler():
    birlesik = ORNEK_PATENTLER + ORNEK_MAKALELER
    tekil, istatistik = belgeleri_tekillestir(birlesik)

    assert istatistik["elenen_aile_tekrari"] == 3
    assert istatistik["elenen_doi_tekrari"] == 1
    assert istatistik["tahmini_aile_sayisi"] == 1

    cn_belge = next(b for b in tekil if b["kimlik"] == "CN115987234A")
    assert cn_belge["aile_guven_duzeyi"] == "tahmini"


def test_deneysel_kanit_yoksa_trl_belirsiz_birakilir():
    sadece_patent = [
        {
            "tur": "patent",
            "kimlik": "EP4021988B1",
            "baslik": "Model Predictive Control with Switching Loss Penalty",
            "tarih": "2023-03-11",
            "aile_kimligi": "FAM-MPC-002",
            "doi": None,
            "ozet": (
                "A model predictive control controller for VFD drives. "
                "The specification discloses control equations and claims without reporting "
                "experimental prototype or field test data."
            ),
            "kaynak_kimligi": "KYN-EP4021988B1",
        }
    ]
    kumeler = teknolojileri_kumele(sadece_patent, dil="tr")
    olgunluk = kanittan_trl_degerlendir(kumeler, sadece_patent, dil="tr")

    assert len(olgunluk) == 1
    assert olgunluk[0]["trl_veya_belirsiz"] is None
    assert olgunluk[0]["kanit_kimlikleri"] == []
    assert "tek başına TRL kanıtı değildir" in olgunluk[0]["gerekce"]


def test_ilgililik_puanlama_ilgisiz_belgeleri_eler():
    birlesik = ORNEK_PATENTLER + ORNEK_MAKALELER
    tekil, _ = belgeleri_tekillestir(birlesik)
    genis = teknik_sorgulari_genislet(
        "Industrial electric motor energy efficiency control FOC MPC SiC inverter"
    )
    puanli = ilgililik_puanla(
        soru="Industrial electric motor energy efficiency control FOC MPC SiC inverter",
        anahtar_kelimeler=genis["anahtar_kelimeler"],
        es_anlamlilar=genis["es_anlamlilar"],
        belgeler=tekil,
        azami_sonuc=10,
        dil="en",
    )
    donen_kimlikler = {b["kimlik"] for b in puanli}
    assert "US11402991B1" not in donen_kimlikler
    assert "W4311009999" not in donen_kimlikler
    assert "EP3910421A1" in donen_kimlikler
    assert "W4385120001" in donen_kimlikler
