from __future__ import annotations

from typing import Literal

from langgraph.graph import END, START, StateGraph

from ajanlar.arastirmaci import arastirmaci_dugumu
from ajanlar.denetci import denetci_dugumu
from ajanlar.planlayici import planlayici_dugumu
from ajanlar.raporlayici import raporlayici_dugumu
from ajanlar.uzman import uzman_dugumu
from uygulama.durum import AjanDurumu


def denetim_sonrasi_yonlendir(durum: AjanDurumu) -> Literal["planlayici", "raporlayici"]:
    """Koşullu kenar: Denetçi eksik kanıt bulursa ve tekrar hakkı varsa Planlayıcı'ya döner."""
    denetim = durum.get("denetim") or {}
    if denetim.get("tekrar_dene", False):
        return "planlayici"
    return "raporlayici"


def arastirma_akisini_kur():
    """5 ajanlı ve sınırlı geri besleme döngülü LangGraph StateGraph akışını derler."""
    akis = StateGraph(AjanDurumu)

    akis.add_node("planlayici", planlayici_dugumu)
    akis.add_node("arastirmaci", arastirmaci_dugumu)
    akis.add_node("uzman", uzman_dugumu)
    akis.add_node("denetci", denetci_dugumu)
    akis.add_node("raporlayici", raporlayici_dugumu)

    akis.add_edge(START, "planlayici")
    akis.add_edge("planlayici", "arastirmaci")
    akis.add_edge("arastirmaci", "uzman")
    akis.add_edge("uzman", "denetci")
    akis.add_conditional_edges(
        "denetci",
        denetim_sonrasi_yonlendir,
        {
            "planlayici": "planlayici",
            "raporlayici": "raporlayici",
        },
    )
    akis.add_edge("raporlayici", END)

    return akis.compile()


arastirma_akisi = arastirma_akisini_kur()
