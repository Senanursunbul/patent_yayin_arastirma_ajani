# LangSmith Çalışma İzleri (`izler/`)

Bu klasör, **LangSmith** gözlemlenebilirlik (observability) ekran görüntülerini ve çalışma izi kayıtlarını saklar.

## Canlı LangSmith İzlemesini Etkinleştirme

1. [https://smith.langchain.com](https://smith.langchain.com) üzerinden ücretsiz hesap açın.
2. **Settings -> API Keys -> Create API Key** yolundan bir Personal Access Token oluşturun.
3. `.env.example` dosyasını `.env` olarak kopyalayıp şu alanları doldurun:
   ```env
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
   LANGCHAIN_API_KEY=lsv2_pt_...
   LANGCHAIN_PROJECT=technology-scouting-agent
   ```
4. FastAPI sunucusunu başlatın (`uvicorn uygulama.ana:uygulama --reload`) ve `POST /research` isteği gönderin.
5. LangSmith panelinde `technology-scouting-agent` projesini açıp 5 düğümlü `StateGraph` akışının (`planlayici -> arastirmaci -> uzman -> denetci -> raporlayici`) ekran görüntüsünü `izler/langsmith_izi.png` olarak kaydedin.
