from __future__ import annotations

import pytest

from araclar.mcp_istemci import ArastirmaMCPIstemcisi
from araclar.mcp_sunucu import _arxiv_xml_ayristir
from uygulama.akis import arastirma_akisi, denetim_sonrasi_yonlendir


@pytest.mark.asyncio
async def test_mcp_istemcisi_gercek_sunucu_araclarini_listeler_ve_cagirir():
    istemci = ArastirmaMCPIstemcisi(zaman_asimi_saniye=20)
    araclar = await istemci.araclari_listele()
    assert "akademik_makale_ara" in araclar
    assert "arxiv_makale_ara" in araclar
    assert "patent_ara" in araclar
    assert "patent_ailesi_getir" in araclar

    patent_sonucu = await istemci.arac_cagir(
        "patent_ara", {"sorgu": "field-oriented control induction motor", "azami_sonuc": 5}
    )
    assert patent_sonucu["arac"] == "patent_ara"
    assert len(patent_sonucu["belgeler"]) > 0

    makale_sonucu = await istemci.arac_cagir(
        "akademik_makale_ara",
        {"sorgu": "field-oriented control induction motor", "azami_sonuc": 5, "canli_kullan": False},
    )
    assert makale_sonucu["arac"] == "akademik_makale_ara"
    assert len(makale_sonucu["belgeler"]) > 0


def test_arxiv_xml_ayristirici_dogru_belge_uretir():
    ornek_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2501.01234v1</id>
        <published>2025-01-05T12:00:00Z</published>
        <title>  Energy-Efficient Control of PMSM Drives  </title>
        <summary>  Validated on a 15 kW laboratory dynamometer testbench.  </summary>
        <arxiv:doi>10.1109/TEST.2025.0001</arxiv:doi>
      </entry>
    </feed>
    """
    belgeler = _arxiv_xml_ayristir(ornek_xml)
    assert len(belgeler) == 1
    assert belgeler[0]["kimlik"] == "arXiv:2501.01234v1"
    assert belgeler[0]["tarih"] == "2025-01-05"
    assert belgeler[0]["doi"] == "10.1109/TEST.2025.0001"
    assert belgeler[0]["koken"] == "canli"


def test_kosullu_kenar_tekrar_ve_raporlama_yonlendirmesi():
    assert denetim_sonrasi_yonlendir({"denetim": {"tekrar_dene": True}}) == "planlayici"
    assert denetim_sonrasi_yonlendir({"denetim": {"tekrar_dene": False}}) == "raporlayici"


@pytest.mark.asyncio
async def test_tam_akis_turkce_ve_ingilizce_cok_dilli_rapor_uretir(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")

    # Türkçe soru -> Türkçe rapor
    tr_sonuc = await arastirma_akisi.ainvoke(
        {
            "soru": "Endüstriyel motorlarda enerji verimliliği için kontrol yöntemleri nelerdir?",
            "azami_sonuc": 10,
            "canli_kaynak_kullan": False,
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
    tr_rapor = tr_sonuc["nihai_rapor"]
    assert tr_rapor["dil"] == "tr"
    assert "Teknoloji Karşılaştırma Matrisi" in tr_rapor["markdown_raporu"]

    # İngilizce soru -> İngilizce rapor
    en_sonuc = await arastirma_akisi.ainvoke(
        {
            "soru": "What are the energy efficiency control methods for industrial electric motors?",
            "azami_sonuc": 10,
            "canli_kaynak_kullan": False,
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
    en_rapor = en_sonuc["nihai_rapor"]
    assert en_rapor["dil"] == "en"
    assert "Technology Comparison Matrix" in en_rapor["markdown_raporu"]

    # Sıfır uydurma belge ve sıfır kanıtsız TRL doğrulaması
    kaynak_kimlikleri = {k["kimlik"] for k in tr_rapor["kaynaklar"]}
    for belge in tr_rapor["belgeler"]:
        assert belge["kaynak_kimligi"] in kaynak_kimlikleri
    for o in tr_rapor["olgunluk"]:
        if o["trl_veya_belirsiz"] is not None:
            assert len(o["kanit_kimlikleri"]) > 0


@pytest.mark.asyncio
async def test_mcp_hatasinda_kontrollu_devam_eder(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")

    async def bozuk_arac_cagir(self, arac_adi, argumanlar):
        raise TimeoutError("Yapay MCP zaman aşımı testi")

    monkeypatch.setattr(ArastirmaMCPIstemcisi, "arac_cagir", bozuk_arac_cagir)

    sonuc = await arastirma_akisi.ainvoke(
        {
            "soru": "Endüstriyel motor enerji verimliliği FOC MPC",
            "azami_sonuc": 6,
            "canli_kaynak_kullan": False,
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

    assert len(sonuc["hatalar"]) >= 1
    assert sonuc["nihai_rapor"]["durum"] == "kismi"
    assert len(sonuc["nihai_rapor"]["belgeler"]) > 0
