from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

PROJE_KOKU = Path(__file__).resolve().parent.parent


def _veritabani_yolunu_al() -> Path:
    """VERITABANI_YOLU ortam değişkenine göre SQLite dosya yolunu döndürür."""
    tanimli_yol = os.getenv("VERITABANI_YOLU", "").strip()
    if tanimli_yol:
        yol = Path(tanimli_yol)
    else:
        yol = PROJE_KOKU / "veri" / "arastirmalar.db"
    yol.parent.mkdir(parents=True, exist_ok=True)
    return yol


def _baglanti_ac() -> sqlite3.Connection:
    baglanti = sqlite3.connect(_veritabani_yolunu_al())
    baglanti.row_factory = sqlite3.Row
    return baglanti


def veritabanini_hazirla() -> None:
    """SQLite tablosunu yoksa oluşturur."""
    with _baglanti_ac() as baglanti:
        baglanti.execute(
            """
            CREATE TABLE IF NOT EXISTS arastirma_isleri (
                is_id TEXT PRIMARY KEY,
                soru TEXT NOT NULL,
                durum TEXT NOT NULL,
                olusturulma_zamani TEXT NOT NULL,
                guncellenme_zamani TEXT NOT NULL,
                rapor_json TEXT,
                hata TEXT,
                arac_hatalari_json TEXT
            )
            """
        )
        baglanti.commit()


def is_kaydet(kayit: dict[str, Any]) -> None:
    """Bir araştırma işini SQLite veritabanına ekler veya günceller."""
    veritabanini_hazirla()
    rapor_json = (
        json.dumps(kayit["rapor"], ensure_ascii=False)
        if kayit.get("rapor") is not None
        else None
    )
    arac_hatalari_json = json.dumps(kayit.get("arac_hatalari", []), ensure_ascii=False)

    with _baglanti_ac() as baglanti:
        baglanti.execute(
            """
            INSERT INTO arastirma_isleri (
                is_id, soru, durum, olusturulma_zamani, guncellenme_zamani,
                rapor_json, hata, arac_hatalari_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(is_id) DO UPDATE SET
                soru = excluded.soru,
                durum = excluded.durum,
                guncellenme_zamani = excluded.guncellenme_zamani,
                rapor_json = excluded.rapor_json,
                hata = excluded.hata,
                arac_hatalari_json = excluded.arac_hatalari_json
            """,
            (
                kayit["is_id"],
                kayit.get("soru", ""),
                kayit["durum"],
                kayit["olusturulma_zamani"],
                kayit["guncellenme_zamani"],
                rapor_json,
                kayit.get("hata"),
                arac_hatalari_json,
            ),
        )
        baglanti.commit()


def is_getir(is_id: str) -> dict[str, Any] | None:
    """Verilen is_id için veritabanından tek bir iş kaydı döndürür."""
    veritabanini_hazirla()
    with _baglanti_ac() as baglanti:
        satir = baglanti.execute(
            "SELECT * FROM arastirma_isleri WHERE is_id = ?", (is_id,)
        ).fetchone()

    if satir is None:
        return None

    return {
        "is_id": satir["is_id"],
        "soru": satir["soru"],
        "durum": satir["durum"],
        "olusturulma_zamani": satir["olusturulma_zamani"],
        "guncellenme_zamani": satir["guncellenme_zamani"],
        "rapor": json.loads(satir["rapor_json"]) if satir["rapor_json"] else None,
        "hata": satir["hata"],
        "arac_hatalari": (
            json.loads(satir["arac_hatalari_json"])
            if satir["arac_hatalari_json"]
            else []
        ),
    }


def gecmisi_listele(limit: int = 20) -> list[dict[str, Any]]:
    """Geçmiş araştırmaları en yeniden eskiye özet halinde listeler."""
    veritabanini_hazirla()
    guvenli_limit = max(1, min(int(limit), 100))
    with _baglanti_ac() as baglanti:
        satirlar = baglanti.execute(
            """
            SELECT is_id, soru, durum, olusturulma_zamani, guncellenme_zamani, rapor_json, hata
            FROM arastirma_isleri
            ORDER BY olusturulma_zamani DESC
            LIMIT ?
            """,
            (guvenli_limit,),
        ).fetchall()

    liste: list[dict[str, Any]] = []
    for satir in satirlar:
        rapor = json.loads(satir["rapor_json"]) if satir["rapor_json"] else None
        liste.append(
            {
                "is_id": satir["is_id"],
                "soru": satir["soru"],
                "durum": satir["durum"],
                "olusturulma_zamani": satir["olusturulma_zamani"],
                "guncellenme_zamani": satir["guncellenme_zamani"],
                "dil": rapor.get("dil") if rapor else None,
                "mod": rapor.get("mod") if rapor else None,
                "belge_sayisi": len(rapor.get("belgeler", [])) if rapor else 0,
                "hata": satir["hata"],
            }
        )
    return liste


def is_sil(is_id: str) -> bool:
    """Belirtilen araştırma kaydını veritabanından siler; silindiyse True döner."""
    veritabanini_hazirla()
    with _baglanti_ac() as baglanti:
        imlec = baglanti.execute(
            "DELETE FROM arastirma_isleri WHERE is_id = ?", (is_id,)
        )
        baglanti.commit()
        return imlec.rowcount > 0
