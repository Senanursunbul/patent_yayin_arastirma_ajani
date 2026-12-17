from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from uygulama.akis import arastirma_akisi
from uygulama.semalar import ArastirmaIstegi, ArastirmaYaniti, IsDurumYaniti, NihaiRapor

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
gunlukcu = logging.getLogger("patent_yayin_arastirma_api")

uygulama = FastAPI(
    title="Patent ve Akademik Yayın Araştırma Ajanı API",
    version="0.1.0",
    description=(
        "LangGraph StateGraph, LangChain, MCP ve FastAPI ile geliştirilmiş "
        "çok dilli otonom patent ve akademik yayın araştırma servisi."
    ),
)

# Bellek içi asenkron/senkron iş kayıt deposu
ISLER: dict[str, dict[str, Any]] = {}


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _baslangic_durumu_olustur(istek: ArastirmaIstegi) -> dict[str, Any]:
    canli_kullan = (
        istek.canli_kaynak_kullan
        if istek.canli_kaynak_kullan is not None
        else os.getenv("OPENALEX_ENABLED", "true").lower() == "true"
    )
    return {
        "soru": istek.soru,
        "ortam": istek.ortam,
        "performans_gereksinimleri": istek.performans_gereksinimleri,
        "tarih_araligi": istek.tarih_araligi,
        "azami_sonuc": istek.azami_sonuc,
        "canli_kaynak_kullan": canli_kullan,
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


async def _isi_calistir(is_id: str, istek: ArastirmaIstegi) -> None:
    """LangGraph araştırma akışını yürütür ve durumu ISLER sözlüğünde günceller."""
    ISLER[is_id]["durum"] = "calisiyor"
    ISLER[is_id]["guncellenme_zamani"] = _simdi_iso()
    baslangic = time.perf_counter()
    try:
        sonuc_durumu = await arastirma_akisi.ainvoke(_baslangic_durumu_olustur(istek))
        rapor_sozlugu = sonuc_durumu.get("nihai_rapor")
        if not rapor_sozlugu:
            raise RuntimeError("Akış nihai_rapor üretmeden sonlandı.")
        dogrulanmis_rapor = NihaiRapor.model_validate(rapor_sozlugu)
        arac_hatalari = sonuc_durumu.get("hatalar", [])
        ISLER[is_id]["durum"] = "tamamlandi"
        ISLER[is_id]["rapor"] = dogrulanmis_rapor.model_dump()
        ISLER[is_id]["arac_hatalari"] = arac_hatalari
        ISLER[is_id]["guncellenme_zamani"] = _simdi_iso()
        gunlukcu.info(
            json.dumps(
                {
                    "olay": "is_tamamlandi",
                    "is_id": is_id,
                    "durum": "tamamlandi",
                    "sure_ms": round((time.perf_counter() - baslangic) * 1000, 2),
                    "arac_hatalari": arac_hatalari,
                },
                ensure_ascii=False,
            )
        )
    except Exception as hata:  # noqa: BLE001
        ISLER[is_id]["durum"] = "hatali"
        ISLER[is_id]["hata"] = str(hata)
        ISLER[is_id]["guncellenme_zamani"] = _simdi_iso()
        gunlukcu.exception(
            json.dumps(
                {
                    "olay": "is_hatali",
                    "is_id": is_id,
                    "durum": "hatali",
                    "sure_ms": round((time.perf_counter() - baslangic) * 1000, 2),
                    "hata": str(hata),
                },
                ensure_ascii=False,
            )
        )


@uygulama.middleware("http")
async def yapilandirilmis_istek_gunlugu(istek: Request, sonraki_cagri):
    baslangic = time.perf_counter()
    durum_kodu = 500
    try:
        yanit: Response = await sonraki_cagri(istek)
        durum_kodu = yanit.status_code
        return yanit
    finally:
        sure_ms = round((time.perf_counter() - baslangic) * 1000, 2)
        is_id = istek.path_params.get("is_id") or getattr(istek.state, "is_id", None)
        arac_hatalari = getattr(istek.state, "arac_hatalari", [])
        gunlukcu.info(
            json.dumps(
                {
                    "rota": istek.url.path,
                    "yontem": istek.method,
                    "durum": durum_kodu,
                    "sure_ms": sure_ms,
                    "is_id": is_id,
                    "arac_hatalari": arac_hatalari,
                },
                ensure_ascii=False,
            )
        )


@uygulama.exception_handler(RequestValidationError)
async def dogrulama_hatasi_yakalayici(istek: Request, hata: RequestValidationError):
    """Boş soru veya geçersiz istek gövdesinde HTTP 400 döndürür."""
    return JSONResponse(
        status_code=400,
        content={
            "detay": "Geçersiz istek gövdesi.",
            "hatalar": jsonable_encoder(hata.errors()),
        },
    )


@uygulama.exception_handler(Exception)
async def beklenmeyen_hata_yakalayici(istek: Request, hata: Exception):
    """Beklenmeyen sunucu hatalarında HTTP 500 döndürür."""
    gunlukcu.exception("Beklenmeyen sunucu hatası (%s): %s", istek.url.path, hata)
    return JSONResponse(
        status_code=500,
        content={"detay": "Sunucu içi beklenmeyen hata oluştu."},
    )


ARAYUZ_DOSYASI = Path(__file__).resolve().parent.parent / "arayuz" / "index.html"


@uygulama.get("/", include_in_schema=False)
async def ana_sayfa():
    """Etkileşimli Türkçe web arayüzünü sunar."""
    return FileResponse(ARAYUZ_DOSYASI)


@uygulama.get("/healthz")
async def saglik_kontrolu() -> dict[str, str]:
    """Canlılık (liveness) kontrol uç noktası."""
    return {"durum": "tamam"}


@uygulama.post("/research", response_model=ArastirmaYaniti)
async def arastirma_baslat(
    govde: ArastirmaIstegi, istek: Request, yanit: Response
) -> ArastirmaYaniti:
    """
    Teknik soruyu doğrular ve LangGraph araştırma akışını başlatır.
    - asenkron_mod=true: hemen HTTP 202 ile is_id döndürür.
    - asenkron_mod=false: akışı bekler ve HTTP 200 ile raporu döndürür.
    """
    is_id = str(uuid.uuid4())
    simdi = _simdi_iso()
    ISLER[is_id] = {
        "is_id": is_id,
        "durum": "sirada",
        "olusturulma_zamani": simdi,
        "guncellenme_zamani": simdi,
        "rapor": None,
        "hata": None,
        "arac_hatalari": [],
    }
    istek.state.is_id = is_id

    if govde.asenkron_mod:
        asyncio.create_task(_isi_calistir(is_id, govde))
        yanit.status_code = 202
        return ArastirmaYaniti(is_id=is_id, durum="sirada")

    await _isi_calistir(is_id, govde)
    kayit = ISLER[is_id]
    istek.state.arac_hatalari = kayit.get("arac_hatalari", [])

    if kayit["durum"] == "hatali":
        raise HTTPException(
            status_code=500,
            detail=kayit["hata"] or "Araştırma akışı başarısız oldu.",
        )

    return ArastirmaYaniti(
        is_id=is_id,
        durum="tamamlandi",
        rapor=NihaiRapor.model_validate(kayit["rapor"]),
    )


@uygulama.get("/jobs/{is_id}", response_model=IsDurumYaniti)
async def is_durumu_sorgula(is_id: str) -> IsDurumYaniti:
    """İş durumunu (sirada / calisiyor / tamamlandi / hatali) ve varsa raporu döndürür; bilinmeyen ID için 404."""
    kayit = ISLER.get(is_id)
    if not kayit:
        raise HTTPException(status_code=404, detail=f"'{is_id}' kimlikli iş bulunamadı.")

    return IsDurumYaniti(
        is_id=kayit["is_id"],
        durum=kayit["durum"],
        olusturulma_zamani=kayit["olusturulma_zamani"],
        guncellenme_zamani=kayit["guncellenme_zamani"],
        rapor=NihaiRapor.model_validate(kayit["rapor"]) if kayit["rapor"] else None,
        hata=kayit["hata"],
    )
