from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class ArastirmaIstegi(BaseModel):
    """POST /research uç noktası için girdi şeması."""

    soru: str = Field(..., alias="question", description="Araştırılacak teknik problem veya proje fikri.")
    ortam: str | None = Field(
        default=None,
        alias="environment",
        description="Uygulama ortamı (ör. endüstriyel fabrika hattı, HVAC, elektrikli araç).",
    )
    performans_gereksinimleri: str | None = Field(
        default=None,
        alias="performance_requirements",
        description="Hedef performans kriterleri (ör. %95 üzeri verimlilik, düşük tork dalgalanması).",
    )
    tarih_araligi: str | None = Field(
        default=None,
        alias="date_range",
        description="İsteğe bağlı yayın/başvuru yıl aralığı (ör. 2018-2026).",
    )
    azami_sonuc: int = Field(
        default=10,
        ge=1,
        le=25,
        alias="max_results",
        description="Rapora alınacak en fazla belge sayısı.",
    )
    asenkron_mod: bool = Field(
        default=False,
        alias="async_mode",
        description="True ise arka planda çalışır ve 202 ile is_id döndürür.",
    )
    canli_kaynak_kullan: bool | None = Field(
        default=None,
        alias="use_live_sources",
        description="Canlı OpenAlex erişimini isteğe göre açıp kapatır.",
    )

    model_config = {"populate_by_name": True}

    @field_validator("soru")
    @classmethod
    def soru_bos_olamaz(cls, deger: str) -> str:
        temiz = deger.strip()
        if not temiz:
            raise ValueError("Soru alanı boş bırakılamaz.")
        azami_karakter = int(os.getenv("AZAMI_SORU_KARAKTERI", "600"))
        if len(temiz) > azami_karakter:
            raise ValueError(
                f"Soru en fazla {azami_karakter} karakter olabilir (girilen: {len(temiz)})."
            )
        return temiz


class KaynakKaydi(BaseModel):
    """Elde edilen her dış veya yerel kaynak için izlenebilirlik kaydı."""

    kimlik: str
    baslik: str
    baglanti: str
    alinma_zamani: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    konumlayici: str
    ozet_karmasi: str
    koken: Literal["canli", "yerel_ornek"] = "yerel_ornek"


class BelgeKaydi(BaseModel):
    """Normalize edilmiş patent veya akademik yayın kaydı."""

    tur: Literal["patent", "makale"]
    kimlik: str
    baslik: str
    tarih: str
    aile_kimligi: str | None = None
    aile_guven_duzeyi: Literal["dogrulanmis", "tahmini", "yok"] = "yok"
    doi: str | None = None
    ozet: str
    ilgililik: float = Field(default=0.0, ge=0.0, le=1.0)
    ilgililik_gerekcesi: str = ""
    kaynak_kimligi: str
    ipc_cpc: list[str] = Field(default_factory=list)
    birlestirilen_tekrarlar: list[str] = Field(default_factory=list)


class TeknolojiKumesi(BaseModel):
    """Benzer teknik yaklaşımları bir araya getiren patent ve makale kümesi."""

    kume_kimligi: str
    teknoloji: str
    belge_kimlikleri: list[str]
    patent_sayisi: int = 0
    makale_sayisi: int = 0
    ozet: str = ""


class OlgunlukDegerlendirmesi(BaseModel):
    """Kanıta dayalı TRL (1-9) değerlendirmesi veya açık belirsizlik kaydı."""

    kume_kimligi: str
    teknoloji: str
    trl_veya_belirsiz: int | None = Field(default=None, ge=1, le=9)
    kanit_kimlikleri: list[str] = Field(default_factory=list)
    gerekce: str


class PlanCiktisi(BaseModel):
    """Planlayıcı ajanın ürettiği yapılandırılmış araştırma planı."""

    alt_gorevler: list[str]
    anahtar_kelimeler: list[str]
    es_anlamlilar: list[str]
    ipc_cpc_kodlari: list[str]
    arama_sorgulari: list[str]
    gerekli_araclar: list[str]
    revizyon_notu: str | None = None


class DenetimCiktisi(BaseModel):
    """Denetçi ajanın kalite kapısı ve yeniden deneme kararı."""

    gecti: bool
    tekrar_dene: bool
    sorunlar: list[str] = Field(default_factory=list)
    revizyon_talimati: str | None = None
    uydurma_belge_sayisi: int = 0
    kanitsiz_trl_sayisi: int = 0
    kaynak_kapsam_orani: float = 0.0


class NihaiRapor(BaseModel):
    """Yapılandırılmış nihai teknoloji keşif raporu."""

    istek: dict[str, Any]
    dil: Literal["tr", "en"] = "tr"
    tarih_damgasi: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    durum: Literal["tamamlandi", "kismi", "engellendi"]
    mod: Literal["canli", "cevrimdisi", "taklit"]
    model_saglayici: str
    kaynaklar: list[KaynakKaydi]
    belgeler: list[BelgeKaydi]
    kumeler: list[TeknolojiKumesi]
    olgunluk: list[OlgunlukDegerlendirmesi]
    bulgular: list[dict[str, Any]]
    sinirlamalar: list[str]
    calisma_gunlugu: list[dict[str, Any]]
    markdown_raporu: str


class ArastirmaYaniti(BaseModel):
    """POST /research için senkron sonuç veya asenkron iş kabul yanıtı."""

    is_id: str
    durum: Literal["sirada", "calisiyor", "tamamlandi", "hatali"]
    rapor: NihaiRapor | None = None
    hata: str | None = None


class IsDurumYaniti(BaseModel):
    """GET /jobs/{is_id} yanıt şeması."""

    is_id: str
    durum: Literal["sirada", "calisiyor", "tamamlandi", "hatali"]
    olusturulma_zamani: str
    guncellenme_zamani: str
    rapor: NihaiRapor | None = None
    hata: str | None = None
