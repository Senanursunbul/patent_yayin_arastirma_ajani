from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import os
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from ajanlar.model import gunluk_token_ozeti
from uygulama.akis import arastirma_akisi
from uygulama.semalar import ArastirmaIstegi, ArastirmaYaniti, IsDurumYaniti, NihaiRapor
from uygulama.veritabani import (
    gecmisi_listele,
    is_getir,
    is_kaydet,
    is_sil,
    veritabanini_hazirla,
)

load_dotenv()
veritabanini_hazirla()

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

# Ayrı bir frontend (React, Vite, Next.js vb.) bağlayabilmek için CORS izinleri
_varsayilan_cors = (
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:8000,http://127.0.0.1:8000"
)
CORS_IZINLI_ADRESLER = [
    adres.strip()
    for adres in os.getenv("CORS_IZINLI_ADRESLER", _varsayilan_cors).split(",")
    if adres.strip()
]

uygulama.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_IZINLI_ADRESLER,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Bellek içi asenkron/senkron iş kayıt deposu
ISLER: dict[str, dict[str, Any]] = {}

# API anahtarı maliyet ve kötüye kullanım koruması için bellek içi kota deposu
IP_ISTEK_ZAMANLARI: dict[str, deque[float]] = defaultdict(deque)
GUNLUK_KOTA_KAYDI: dict[str, Any] = {"gun": "", "sayac": 0}


def _kota_kontrol_et(istemci_ip: str) -> dict[str, int]:
    """
    POST /research için dakikalık IP hız sınırını, günlük istek kotasını ve
    günlük toplam token kotasını denetler. Limit aşılırsa HTTP 429 döndürür.
    """
    dakikalik_limit = int(os.getenv("DAKIKALIK_ISTEK_LIMITI", "5"))
    gunluk_kota = int(os.getenv("GUNLUK_ISTEK_KOTASI", "30"))
    gunluk_token_kotasi = int(os.getenv("GUNLUK_TOKEN_KOTASI", "100000"))
    simdi_ts = time.time()
    bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if GUNLUK_KOTA_KAYDI["gun"] != bugun:
        GUNLUK_KOTA_KAYDI["gun"] = bugun
        GUNLUK_KOTA_KAYDI["sayac"] = 0

    token_ozeti = gunluk_token_ozeti()
    if token_ozeti["toplam_token"] >= gunluk_token_kotasi:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Günlük toplam token kotası ({gunluk_token_kotasi} token) doldu. "
                "Lütfen yarın tekrar deneyin."
            ),
            headers={"Retry-After": "3600"},
        )

    if GUNLUK_KOTA_KAYDI["sayac"] >= gunluk_kota:
        raise HTTPException(
            status_code=429,
            detail=f"Günlük araştırma kotası ({gunluk_kota} istek) doldu. Lütfen yarın tekrar deneyin.",
            headers={"Retry-After": "3600"},
        )

    kuyruk = IP_ISTEK_ZAMANLARI[istemci_ip]
    while kuyruk and (simdi_ts - kuyruk[0]) > 60.0:
        kuyruk.popleft()

    if len(kuyruk) >= dakikalik_limit:
        raise HTTPException(
            status_code=429,
            detail=f"Dakikalık istek sınırı ({dakikalik_limit} istek/dk) aşıldı. Lütfen biraz bekleyin.",
            headers={"Retry-After": "60"},
        )

    kuyruk.append(simdi_ts)
    GUNLUK_KOTA_KAYDI["sayac"] += 1
    return {
        "kalan_gunluk_kota": max(0, gunluk_kota - GUNLUK_KOTA_KAYDI["sayac"]),
        "gunluk_kota": gunluk_kota,
        "dakikalik_limit": dakikalik_limit,
        "kalan_token_kotasi": max(0, gunluk_token_kotasi - token_ozeti["toplam_token"]),
    }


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
    """LangGraph araştırma akışını yürütür ve durumu hem bellek hem SQLite'ta günceller."""
    kayit = ISLER.get(is_id) or is_getir(is_id)
    if not kayit:
        return
    kayit["durum"] = "calisiyor"
    kayit["guncellenme_zamani"] = _simdi_iso()
    ISLER[is_id] = kayit
    is_kaydet(kayit)
    baslangic = time.perf_counter()
    try:
        sonuc_durumu = await arastirma_akisi.ainvoke(_baslangic_durumu_olustur(istek))
        rapor_sozlugu = sonuc_durumu.get("nihai_rapor")
        if not rapor_sozlugu:
            raise RuntimeError("Akış nihai_rapor üretmeden sonlandı.")
        dogrulanmis_rapor = NihaiRapor.model_validate(rapor_sozlugu)
        arac_hatalari = sonuc_durumu.get("hatalar", [])
        kayit["durum"] = "tamamlandi"
        kayit["rapor"] = dogrulanmis_rapor.model_dump()
        kayit["arac_hatalari"] = arac_hatalari
        kayit["guncellenme_zamani"] = _simdi_iso()
        ISLER[is_id] = kayit
        is_kaydet(kayit)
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
        kayit["durum"] = "hatali"
        kayit["hata"] = str(hata)
        kayit["guncellenme_zamani"] = _simdi_iso()
        ISLER[is_id] = kayit
        is_kaydet(kayit)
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


@uygulama.get("/kota")
async def kota_durumu() -> dict[str, Any]:
    """Günlük kalan istek ve token kotasını, girdi/çıktı limitleriyle birlikte döndürür."""
    gunluk_kota = int(os.getenv("GUNLUK_ISTEK_KOTASI", "30"))
    dakikalik_limit = int(os.getenv("DAKIKALIK_ISTEK_LIMITI", "5"))
    gunluk_token_kotasi = int(os.getenv("GUNLUK_TOKEN_KOTASI", "100000"))
    azami_soru_karakteri = int(os.getenv("AZAMI_SORU_KARAKTERI", "600"))
    azami_cikti_tokeni = int(os.getenv("AZAMI_CIKTI_TOKENI", "512"))
    bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    kullanilan_istek = GUNLUK_KOTA_KAYDI["sayac"] if GUNLUK_KOTA_KAYDI["gun"] == bugun else 0
    token_ozeti = gunluk_token_ozeti()
    return {
        "gun": bugun,
        "kullanilan_istek": kullanilan_istek,
        "kalan_gunluk_kota": max(0, gunluk_kota - kullanilan_istek),
        "gunluk_kota": gunluk_kota,
        "dakikalik_limit": dakikalik_limit,
        "harcanan_girdi_token": token_ozeti["girdi_token"],
        "harcanan_cikti_token": token_ozeti["cikti_token"],
        "harcanan_toplam_token": token_ozeti["toplam_token"],
        "gunluk_token_kotasi": gunluk_token_kotasi,
        "kalan_token_kotasi": max(0, gunluk_token_kotasi - token_ozeti["toplam_token"]),
        "azami_soru_karakteri": azami_soru_karakteri,
        "azami_cikti_tokeni": azami_cikti_tokeni,
    }


@uygulama.post("/research", response_model=ArastirmaYaniti)
async def arastirma_baslat(
    govde: ArastirmaIstegi, istek: Request, yanit: Response
) -> ArastirmaYaniti:
    """
    Teknik soruyu doğrular ve LangGraph araştırma akışını başlatır.
    - asenkron_mod=true: hemen HTTP 202 ile is_id döndürür.
    - asenkron_mod=false: akışı bekler ve HTTP 200 ile raporu döndürür.
    """
    istemci_ip = istek.client.host if istek.client else "bilinmiyor"
    _kota_kontrol_et(istemci_ip)

    is_id = str(uuid.uuid4())
    simdi = _simdi_iso()
    yeni_kayit = {
        "is_id": is_id,
        "soru": govde.soru,
        "durum": "sirada",
        "olusturulma_zamani": simdi,
        "guncellenme_zamani": simdi,
        "rapor": None,
        "hata": None,
        "arac_hatalari": [],
    }
    ISLER[is_id] = yeni_kayit
    is_kaydet(yeni_kayit)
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
    kayit = ISLER.get(is_id) or is_getir(is_id)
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


def _rapordan_csv_uret(rapor: dict[str, Any]) -> str:
    """Rapor belgelerini Türkçe karakter uyumlu (UTF-8 BOM) Excel CSV metnine dönüştürür."""
    tampon = io.StringIO()
    tampon.write("\ufeff")  # Microsoft Excel'de Türkçe karakterlerin doğru açılması için UTF-8 BOM
    yazici = csv.writer(tampon)
    yazici.writerow(
        [
            "Tur",
            "Kimlik",
            "Baslik",
            "Tarih",
            "Ilgililik",
            "Aile_Kimligi",
            "DOI",
            "Kaynak_Kimligi",
            "Ilgililik_Gerekcesi",
        ]
    )
    for b in rapor.get("belgeler", []):
        yazici.writerow(
            [
                b.get("tur", ""),
                b.get("kimlik", ""),
                b.get("baslik", ""),
                b.get("tarih", ""),
                b.get("ilgililik", ""),
                b.get("aile_kimligi") or "",
                b.get("doi") or "",
                b.get("kaynak_kimligi", ""),
                b.get("ilgililik_gerekcesi", ""),
            ]
        )
    return tampon.getvalue()


@uygulama.get("/jobs/{is_id}/indir")
async def raporu_indir(is_id: str, format: str = "md") -> Response:
    """Tamamlanmış bir araştırma raporunu Markdown (.md) veya Excel uyumlu CSV (.csv) olarak indirir."""
    secilen_format = format.strip().lower()
    if secilen_format not in ("md", "csv"):
        raise HTTPException(
            status_code=400,
            detail="Desteklenmeyen format. Yalnızca 'md' veya 'csv' kullanılabilir.",
        )

    kayit = ISLER.get(is_id) or is_getir(is_id)
    if not kayit:
        raise HTTPException(status_code=404, detail=f"'{is_id}' kimlikli iş bulunamadı.")
    if kayit.get("durum") != "tamamlandi" or not kayit.get("rapor"):
        raise HTTPException(
            status_code=409,
            detail="Rapor henüz tamamlanmadığı için indirilemez.",
        )

    kisa_id = is_id[:8]
    rapor = kayit["rapor"]
    if secilen_format == "csv":
        icerik = _rapordan_csv_uret(rapor)
        return Response(
            content=icerik.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="arastirma_{kisa_id}.csv"'
            },
        )

    md_icerik = rapor.get("markdown_raporu", "")
    return Response(
        content=md_icerik.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="arastirma_{kisa_id}.md"'
        },
    )


@uygulama.get("/gecmis")
async def arastirma_gecmisi(limit: int = 20) -> dict[str, Any]:
    """SQLite veritabanında saklanan geçmiş araştırmaları en yeniden eskiye listeler."""
    kayitlar = gecmisi_listele(limit=limit)
    return {"toplam": len(kayitlar), "kayitlar": kayitlar}


@uygulama.delete("/gecmis/{is_id}")
async def arastirma_kaydi_sil(is_id: str) -> dict[str, str]:
    """Belirtilen araştırma kaydını hem bellekten hem SQLite'tan siler; yoksa 404 döner."""
    ISLER.pop(is_id, None)
    silindi = is_sil(is_id)
    if not silindi:
        raise HTTPException(status_code=404, detail=f"'{is_id}' kimlikli kayıt bulunamadı.")
    return {"durum": "silindi", "is_id": is_id}
