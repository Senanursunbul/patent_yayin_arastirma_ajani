from __future__ import annotations

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from ajanlar.model import GUNLUK_TOKEN_KULLANIMI, token_kullanimini_kaydet
from uygulama.ana import GUNLUK_KOTA_KAYDI, IP_ISTEK_ZAMANLARI, uygulama


@pytest.mark.asyncio
async def test_ana_sayfa_arayuzu_200_doner():
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.get("/")
    assert yanit.status_code == 200
    assert "Patent ve Akademik Yayın Araştırma Ajanı" in yanit.text


@pytest.mark.asyncio
async def test_saglik_kontrolu_200_doner():
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.get("/healthz")
    assert yanit.status_code == 200
    assert yanit.json() == {"durum": "tamam"}


@pytest.mark.asyncio
async def test_bos_soru_400_doner():
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post("/research", json={"soru": "   "})
    assert yanit.status_code == 400


@pytest.mark.asyncio
async def test_bilinmeyen_is_id_404_doner():
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.get("/jobs/olmayan-is-id")
    assert yanit.status_code == 404


@pytest.mark.asyncio
async def test_senkron_arastirma_ve_is_sorgulama(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post(
            "/research",
            json={
                "soru": "Endüstriyel motorlarda enerji verimliliği kontrol yöntemleri",
                "asenkron_mod": False,
                "canli_kaynak_kullan": False,
                "azami_sonuc": 8,
            },
        )
        assert yanit.status_code == 200
        veri = yanit.json()
        assert veri["durum"] == "tamamlandi"
        assert veri["rapor"] is not None
        is_id = veri["is_id"]

        is_yaniti = await istemci.get(f"/jobs/{is_id}")
        assert is_yaniti.status_code == 200
        assert is_yaniti.json()["durum"] == "tamamlandi"


@pytest.mark.asyncio
async def test_asenkron_arastirma_202_doner_ve_tamamlanir(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post(
            "/research",
            json={
                "question": "SiC inverter PWM modulation for PMSM drives",
                "async_mode": True,
                "use_live_sources": False,
                "max_results": 6,
            },
        )
        assert yanit.status_code == 202
        is_id = yanit.json()["is_id"]

        son_durum = None
        for _ in range(40):
            is_yaniti = await istemci.get(f"/jobs/{is_id}")
            assert is_yaniti.status_code == 200
            son_durum = is_yaniti.json()["durum"]
            if son_durum in ("tamamlandi", "hatali"):
                break
            await asyncio.sleep(0.2)

        assert son_durum == "tamamlandi"


@pytest.mark.asyncio
async def test_kota_asildiginda_429_doner(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")
    monkeypatch.setenv("DAKIKALIK_ISTEK_LIMITI", "1")
    monkeypatch.setenv("GUNLUK_ISTEK_KOTASI", "10")
    IP_ISTEK_ZAMANLARI.clear()
    GUNLUK_KOTA_KAYDI["gun"] = ""
    GUNLUK_KOTA_KAYDI["sayac"] = 0

    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        ilk = await istemci.post(
            "/research",
            json={"soru": "Endüstriyel motor verimliliği", "canli_kaynak_kullan": False},
        )
        assert ilk.status_code == 200

        ikinci = await istemci.post(
            "/research",
            json={"soru": "Endüstriyel motor verimliliği", "canli_kaynak_kullan": False},
        )
        assert ikinci.status_code == 429

        kota_yaniti = await istemci.get("/kota")
        assert kota_yaniti.status_code == 200
        assert kota_yaniti.json()["kullanilan_istek"] == 1


@pytest.mark.asyncio
async def test_cok_uzun_soru_400_doner(monkeypatch):
    monkeypatch.setenv("AZAMI_SORU_KARAKTERI", "50")
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post("/research", json={"soru": "a" * 80})
    assert yanit.status_code == 400


@pytest.mark.asyncio
async def test_gunluk_token_kotasi_asildiginda_429_doner(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "taklit")
    monkeypatch.setenv("DAKIKALIK_ISTEK_LIMITI", "10")
    monkeypatch.setenv("GUNLUK_ISTEK_KOTASI", "30")
    monkeypatch.setenv("GUNLUK_TOKEN_KOTASI", "1000")
    IP_ISTEK_ZAMANLARI.clear()
    GUNLUK_KOTA_KAYDI["gun"] = ""
    GUNLUK_KOTA_KAYDI["sayac"] = 0
    GUNLUK_TOKEN_KULLANIMI["gun"] = ""
    token_kullanimini_kaydet(700, 400)  # 1100 token >= 1000 kota

    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.post(
            "/research",
            json={"soru": "Endüstriyel motor verimliliği", "canli_kaynak_kullan": False},
        )
    assert yanit.status_code == 429
    # Temizlik
    GUNLUK_TOKEN_KULLANIMI["gun"] = ""
    GUNLUK_TOKEN_KULLANIMI["girdi_token"] = 0
    GUNLUK_TOKEN_KULLANIMI["cikti_token"] = 0
    GUNLUK_TOKEN_KULLANIMI["toplam_token"] = 0


@pytest.mark.asyncio
async def test_cors_izinli_adres_basligi_doner():
    tasima = ASGITransport(app=uygulama)
    async with AsyncClient(transport=tasima, base_url="http://test") as istemci:
        yanit = await istemci.options(
            "/research",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
    assert yanit.status_code == 200
    assert yanit.headers.get("access-control-allow-origin") == "http://localhost:3000"


@pytest.mark.asyncio
async def test_rapor_md_ve_csv_olarak_indirilebilir(monkeypatch):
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

        md_yanit = await istemci.get(f"/jobs/{is_id}/indir?format=md")
        assert md_yanit.status_code == 200
        assert "text/markdown" in md_yanit.headers.get("content-type", "")
        assert "attachment" in md_yanit.headers.get("content-disposition", "")
        assert "Teknoloji Karşılaştırma Matrisi" in md_yanit.text

        csv_yanit = await istemci.get(f"/jobs/{is_id}/indir?format=csv")
        assert csv_yanit.status_code == 200
        assert "text/csv" in csv_yanit.headers.get("content-type", "")
        assert "Kimlik,Baslik,Tarih" in csv_yanit.text

        gecersiz = await istemci.get(f"/jobs/{is_id}/indir?format=pdf")
        assert gecersiz.status_code == 400

