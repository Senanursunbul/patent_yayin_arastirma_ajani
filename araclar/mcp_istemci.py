from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJE_KOKU = Path(__file__).resolve().parent.parent


class ArastirmaMCPIstemcisi:
    """
    araclar/mcp_sunucu.py sunucusuna gerçek MCP stdio aktarımı ile bağlanan istemci.
    Zaman aşımı uygular ve MCP hatasında kontrollü şekilde devam etmeyi destekler.
    """

    def __init__(self, zaman_asimi_saniye: float | None = None) -> None:
        self.zaman_asimi_saniye = zaman_asimi_saniye or float(
            os.getenv("MCP_TIMEOUT_SECONDS", "20")
        )

    async def arac_cagir(
        self, arac_adi: str, argumanlar: dict[str, Any]
    ) -> dict[str, Any]:
        """Yerel MCP sunucusundaki bir aracı stdio üzerinden zaman aşımı korumasıyla çağırır."""
        sunucu_parametreleri = StdioServerParameters(
            command=sys.executable,
            args=["-m", "araclar.mcp_sunucu"],
            cwd=str(PROJE_KOKU),
            env=os.environ.copy(),
        )

        async def _calistir() -> dict[str, Any]:
            async with stdio_client(sunucu_parametreleri) as (okuma_akisi, yazma_akisi):
                async with ClientSession(okuma_akisi, yazma_akisi) as oturum:
                    await oturum.initialize()
                    sonuc = await oturum.call_tool(arac_adi, argumanlar)
                    metin_parcalari = [
                        getattr(blok, "text", "")
                        for blok in getattr(sonuc, "content", [])
                        if getattr(blok, "text", None)
                    ]
                    ham_metin = "\n".join(metin_parcalari).strip()
                    if not ham_metin:
                        return {"arac": arac_adi, "belgeler": [], "uyari": "Boş MCP yanıtı"}
                    return json.loads(ham_metin)

        return await asyncio.wait_for(_calistir(), timeout=self.zaman_asimi_saniye)

    async def araclari_listele(self) -> list[str]:
        """MCP sunucusundaki kullanılabilir araç adlarını listeler."""
        sunucu_parametreleri = StdioServerParameters(
            command=sys.executable,
            args=["-m", "araclar.mcp_sunucu"],
            cwd=str(PROJE_KOKU),
            env=os.environ.copy(),
        )

        async def _listele() -> list[str]:
            async with stdio_client(sunucu_parametreleri) as (okuma_akisi, yazma_akisi):
                async with ClientSession(okuma_akisi, yazma_akisi) as oturum:
                    await oturum.initialize()
                    arac_yaniti = await oturum.list_tools()
                    return [arac.name for arac in arac_yaniti.tools]

        return await asyncio.wait_for(_listele(), timeout=self.zaman_asimi_saniye)
