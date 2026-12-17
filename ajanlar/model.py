from __future__ import annotations

import os
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

GECERSIZ_ANAHTARLAR = {
    "",
    "your_gemini_api_key_here",
    "your_deepseek_api_key_here",
    "your_anthropic_api_key_here",
    "changeme",
}


def sohbet_modelini_getir() -> tuple[BaseChatModel | None, str]:
    """
    (sohbet_modeli, aktif_saglayici_adi) ikilisini döndürür.
    Gemini (Google AI Studio), DeepSeek, Claude veya anahtar yoksa güvenli taklit (mock) modunu destekler.
    """
    saglayici = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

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
                timeout=30,
            )
            return model, f"anthropic:{model_adi}"
        return None, "taklit"

    return None, "taklit"


def guvenli_metin_uret(
    model: BaseChatModel | None, sistem_komutu: str, kullanici_komutu: str
) -> tuple[str | None, str | None]:
    """LLM çağrısını güvenli şekilde yapar; (metin, hata_mesaji) döndürür."""
    if model is None:
        return None, None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        yanit: Any = model.invoke(
            [SystemMessage(content=sistem_komutu), HumanMessage(content=kullanici_komutu)]
        )
        metin = getattr(yanit, "content", None)
        return (str(metin).strip() if metin else None), None
    except Exception as hata:  # noqa: BLE001
        return None, f"LLM çağrısı başarısız oldu (deterministik moda geçildi): {hata}"
