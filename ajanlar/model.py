from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

GECERSIZ_ANAHTARLAR = {
    "",
    "your_gemini_api_key_here",
    "your_deepseek_api_key_here",
    "your_anthropic_api_key_here",
    "changeme",
}

# Günlük toplam harcanan token sayacı (girdi + çıktı)
GUNLUK_TOKEN_KULLANIMI: dict[str, Any] = {
    "gun": "",
    "girdi_token": 0,
    "cikti_token": 0,
    "toplam_token": 0,
}


def _gunluk_token_sifirla_gerekirse() -> None:
    bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if GUNLUK_TOKEN_KULLANIMI["gun"] != bugun:
        GUNLUK_TOKEN_KULLANIMI["gun"] = bugun
        GUNLUK_TOKEN_KULLANIMI["girdi_token"] = 0
        GUNLUK_TOKEN_KULLANIMI["cikti_token"] = 0
        GUNLUK_TOKEN_KULLANIMI["toplam_token"] = 0


def gunluk_token_ozeti() -> dict[str, Any]:
    """Günlük harcanan girdi/çıktı/toplam token bilgisini döndürür."""
    _gunluk_token_sifirla_gerekirse()
    return dict(GUNLUK_TOKEN_KULLANIMI)


def token_kullanimini_kaydet(girdi_token: int, cikti_token: int) -> None:
    """Her LLM çağrısından sonra harcanan token sayısını günlük sayaca ekler."""
    _gunluk_token_sifirla_gerekirse()
    GUNLUK_TOKEN_KULLANIMI["girdi_token"] += max(0, int(girdi_token))
    GUNLUK_TOKEN_KULLANIMI["cikti_token"] += max(0, int(cikti_token))
    GUNLUK_TOKEN_KULLANIMI["toplam_token"] = (
        GUNLUK_TOKEN_KULLANIMI["girdi_token"] + GUNLUK_TOKEN_KULLANIMI["cikti_token"]
    )


def sohbet_modelini_getir() -> tuple[BaseChatModel | None, str]:
    """
    (sohbet_modeli, aktif_saglayici_adi) ikilisini döndürür.
    Tüm sağlayıcılarda çıktı token limiti (AZAMI_CIKTI_TOKENI) uygulanır.
    """
    saglayici = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    azami_cikti = int(os.getenv("AZAMI_CIKTI_TOKENI", "512"))

    if saglayici in ("mock", "taklit"):
        return None, "taklit"

    if saglayici == "gemini":
        anahtar = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
        if anahtar and anahtar not in GECERSIZ_ANAHTARLAR:
            from langchain_google_genai import ChatGoogleGenerativeAI

            model_adi = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            model = ChatGoogleGenerativeAI(
                model=model_adi,
                google_api_key=anahtar,
                temperature=0.0,
                max_output_tokens=azami_cikti,
            )
            return model, f"gemini:{model_adi}"
        return None, "taklit"

    if saglayici == "deepseek":
        anahtar = os.getenv("DEEPSEEK_API_KEY", "").strip()
        if anahtar and anahtar not in GECERSIZ_ANAHTARLAR:
            from langchain_openai import ChatOpenAI

            model_adi = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
            temel_adres = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
            model = ChatOpenAI(
                model=model_adi,
                api_key=anahtar,
                base_url=temel_adres,
                temperature=0.0,
                max_tokens=azami_cikti,
                timeout=30,
            )
            return model, f"deepseek:{model_adi}"
        return None, "taklit"

    if saglayici == "anthropic":
        anahtar = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if anahtar and anahtar not in GECERSIZ_ANAHTARLAR:
            from langchain_anthropic import ChatAnthropic

            model_adi = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
            model = ChatAnthropic(
                model=model_adi,
                api_key=anahtar,
                temperature=0.0,
                max_tokens=azami_cikti,
                timeout=30,
            )
            return model, f"anthropic:{model_adi}"
        return None, "taklit"

    return None, "taklit"


def guvenli_metin_uret(
    model: BaseChatModel | None, sistem_komutu: str, kullanici_komutu: str
) -> tuple[str | None, str | None]:
    """LLM çağrısını güvenli şekilde yapar ve harcanan token sayısını kaydeder."""
    if model is None:
        return None, None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        yanit: Any = model.invoke(
            [SystemMessage(content=sistem_komutu), HumanMessage(content=kullanici_komutu)]
        )
        metin = getattr(yanit, "content", None)
        metin_str = str(metin).strip() if metin else ""

        # Sağlayıcının döndürdüğü gerçek token bilgisini oku; yoksa karakter tahmini kullan
        kullanim = getattr(yanit, "usage_metadata", None) or {}
        girdi_t = kullanim.get("input_tokens") or max(
            1, (len(sistem_komutu) + len(kullanici_komutu)) // 4
        )
        cikti_t = kullanim.get("output_tokens") or max(1, len(metin_str) // 4)
        token_kullanimini_kaydet(girdi_t, cikti_t)

        return (metin_str or None), None
    except Exception as hata:  # noqa: BLE001
        return None, f"LLM çağrısı başarısız oldu (deterministik moda geçildi): {hata}"
