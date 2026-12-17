from __future__ import annotations

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from uygulama.ana import uygulama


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
