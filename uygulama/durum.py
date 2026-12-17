from __future__ import annotations

from typing import Any, TypedDict


class AjanDurumu(TypedDict, total=False):
    """LangGraph StateGraph düğümleri arasında paylaşılan ortak durum yapısı."""

    # Temel ortak standart alanları (Türkçe karşılıklarıyla)
    soru: str
    dil: str
    plan: dict[str, Any]
    kanitlar: list[dict[str, Any]]
    bulgular: list[dict[str, Any]]
    hatalar: list[str]
    denetim: dict[str, Any]
    tekrar_sayisi: int
    nihai_rapor: dict[str, Any]

    # Alan ve çalışma zamanı üst verileri
    ortam: str | None
    performans_gereksinimleri: str | None
    tarih_araligi: str | None
    azami_sonuc: int
    canli_kaynak_kullan: bool
    kaynaklar: list[dict[str, Any]]
    belgeler: list[dict[str, Any]]
    kumeler: list[dict[str, Any]]
    olgunluk: list[dict[str, Any]]
    tekillestirme_istatistigi: dict[str, Any]
    sinirlamalar: list[str]
    calisma_gunlugu: list[dict[str, Any]]
    mod: str
    model_saglayici: str
