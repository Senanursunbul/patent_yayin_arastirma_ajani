from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from uygulama.ana import GUNLUK_KOTA_KAYDI, IP_ISTEK_ZAMANLARI, ISLER, uygulama
from uygulama.veritabani import gecmisi_listele, is_getir, is_kaydet, is_sil


def test_sqlite_kaydet_getir_listele_sil(monkeypatch, tmp_path):
    db_yolu = tmp_path / "test_arastirmalar.db"
    monkeypatch.setenv("VERITABANI_YOLU", str(db_yolu))

    kayit = {
        "is_id": "test-is-1",
        "soru": "Endüstriyel motor verimliliği",
        "durum": "tamamlandi",
        "olusturulma_zamani": "2026-12-19T10:00:00+00:00",
        "guncellenme_zamani": "2026-12-19T10:00:05+00:00",
        "rapor": {"dil": "tr", "mod": "cevrimdisi", "belgeler": [{"kimlik": "EP1"}]},
        "hata": None,
        "arac_hatalari": [],
    }
    is_kaydet(kayit)

    okunan = is_getir("test-is-1")
    assert okunan is not None
    assert okunan["soru"] == "Endüstriyel motor verimliliği"
    assert okunan["rapor"]["belgeler"][0]["kimlik"] == "EP1"

    gecmis = gecmisi_listele(limit=10)
    assert len(gecmis) == 1
    assert gecmis[0]["belge_sayisi"] == 1

    assert is_sil("test-is-1") is True
    assert is_getir("test-is-1") is None
    assert is_sil("test-is-1") is False


@pytest.mark.asyncio
async def test_gecmis_uc_noktalari_ve_bellek_temizlenince_kalicilik(monkeypatch, tmp_path):
    db_yolu = tmp_path / "api_gecmis.db"
    monkeypatch.setenv("VERITABANI_YOLU", str(db_yolu))
    monkeypatch.setenv("LLM_PROVIDER", "taklit")
    IP_ISTEK_ZAMANLARI.clear()
    GUNLUK_KOTA_KAYDI["gun"] = ""
    GUNLUK_KOTA_KAYDI["sayac"] = 0

    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post(
            "/research",
            json={
                "soru": "Endüstriyel motorlarda enerji verimliliği kontrol yöntemleri",
                "canli_kaynak_kullan": False,
                "azami_sonuc": 6,
            },
        )
        assert yanit.status_code == 200
        is_id = yanit.json()["is_id"]

        # Bellek (RAM) temizlense bile SQLite üzerinden erişilebildiğini doğrula
        ISLER.clear()
        job_yaniti = await istemci.get(f"/jobs/{is_id}")
        assert job_yaniti.status_code == 200
        assert job_yaniti.json()["durum"] == "tamamlandi"

        gecmis_yaniti = await istemci.get("/gecmis")
        assert gecmis_yaniti.status_code == 200
        assert gecmis_yaniti.json()["toplam"] >= 1

        sil_yaniti = await istemci.delete(f"/gecmis/{is_id}")
        assert sil_yaniti.status_code == 200
        assert sil_yaniti.json()["durum"] == "silindi"

        tekrar_sil = await istemci.delete(f"/gecmis/{is_id}")
        assert tekrar_sil.status_code == 404
