# Patent ve Akademik Yayın Araştırma Ajanı

**Agentic AI Ortak Proje Standardı** temel alınarak **LangGraph (`StateGraph`)**, **LangChain**, **MCP (Model Context Protocol)**, **FastAPI / Pydantic**, **LangSmith** ve **Docker** ile geliştirilmiş, **çok dilli** otonom teknoloji, patent ve akademik yayın araştırma sistemidir.

## Amaç ve Kapsam

Kullanıcı bir teknik problem veya proje fikri sorduğunda (Türkçe veya İngilizce), sistem:
1. Sorunun dilini algılar; teknik anahtar kelimelere, uluslararası eş anlamlılara ve IPC/CPC patent sınıflarına ayırır.
2. Gerçek bir **MCP sunucusu ve istemcisi** üzerinden canlı [OpenAlex API](https://openalex.org/) ile uluslararası akademik yayınları ve patent kayıtlarını tarar.
3. Akademik yayınları **DOI**, patentleri doğrulanmış **aile kimliği (`aile_kimligi`)** ile tekilleştirir; aile kimliği olmayan patentleri *tahmini grup* olarak işaretler.
4. İlgililik puanı hesaplayıp ilgisiz belgeleri eler, teknolojileri kümelere ayırır ve **yalnızca somut deney/test/pilot kanıtı varsa** TRL (1–9) değerlendirmesi yapar (patent verilmesi tek başına TRL kanıtı sayılmaz).
5. Kullanıcının sorduğu dilde (Türkçe soruya Türkçe, İngilizce soruya İngilizce) kaynaklı **JSON + Markdown** karşılaştırma matrisi üretir.

> **Kapsam Dışı:** Hukuki patentlenebilirlik / Freedom-to-Operate (FTO) görüşü, RAG, embedding, vektör veritabanı ve model ince ayarı (fine-tuning).

---

## Mimari Akış

```mermaid
flowchart LR
    BASLA((BAŞLA)) --> Planlayici[Planlayıcı]
    Planlayici --> Arastirmaci[Araştırmacı]
    Arastirmaci -->|MCP stdio| MCP[(MCP Sunucu\nOpenAlex + Patentler)]
    MCP --> Arastirmaci
    Arastirmaci --> Uzman[Alan Uzmanı]
    Uzman --> Denetci[Denetçi]
    Denetci -->|Eksik kanıt ve tekrar < 2| Planlayici
    Denetci -->|Başarılı veya sınır doldu| Raporlayici[Raporlayıcı]
    Raporlayici --> BITIS((BİTİŞ))
```

| Ajan Rolü | Dosya | Ortak Standart Karşılığı | Sorumluluk |
|---|---|---|---|
| **Planlayıcı** | `ajanlar/planlayici.py` | `agents/planner.py` | Soruyu alt görevlere, eş anlamlılara, IPC/CPC kodlarına ve sorgulara böler. |
| **Araştırmacı** | `ajanlar/arastirmaci.py` | `agents/researcher.py` | MCP istemcisi ile veri toplar, kaynak kimliklerini ve hataları kaydeder. |
| **Alan Uzmanı** | `ajanlar/uzman.py` | `agents/specialist.py` | DOI/aile tekilleştirme, ilgililik puanı, teknoloji kümeleme ve TRL analizi yapar. |
| **Denetçi** | `ajanlar/denetci.py` | `agents/evaluator.py` | 0 uydurma belge ve 0 kanıtsız TRL kuralını denetler; eksikse yeniden planlama ister. |
| **Raporlayıcı** | `ajanlar/raporlayici.py` | `agents/synthesizer.py` | Soru dilinde kaynaklı JSON ve Markdown karşılaştırma matrisi üretir. |

---

## Depo Yapısı ve Ortak Standart Eşlemesi

Kod tabanı baştan sona Türkçe adlandırma ile düzenlenmiştir:

| Türkçe Klasör / Dosya | Ortak Standart Karşılığı | İçerik |
|---|---|---|
| `uygulama/ana.py` | `app/main.py` | FastAPI uç noktaları (`/research`, `/jobs/{is_id}`, `/healthz`), iş yönetimi ve loglama |
| `uygulama/akis.py` + `durum.py` | `app/graph.py` + `state.py` | LangGraph `StateGraph`, koşullu kenar ve `AjanDurumu` tanımı |
| `uygulama/semalar.py` | `app/schemas.py` | Pydantic istek/yanıt ve rapor şemaları |
| `ajanlar/` | `agents/` | 5 ajan düğümü ve çoklu LLM seçici (`model.py`) |
| `araclar/` | `tools/` | MCP sunucusu (`mcp_sunucu.py`), MCP istemcisi (`mcp_istemci.py`), alan araçları (`alan_araclari.py`) |
| `degerlendirme/` | `eval/` | 6 altın görev (`altin_gorevler.json`), ölçütler (`olcutler.py`), çalıştırıcı (`calistirici.py`) |
| `izler/` + `testler/` | `traces/` + `tests/` | LangSmith iz rehberi/ekran görüntüsü; 14 birim ve entegrasyon testi |
| `GELISTIRME_NOTLARI.md` | `CLAUDE_CODE_NOTES.md` | Yapay zeka destekli geliştirme süreci, örnek prompt ve çözülen hatalar |

---

## Kurulum ve Yerel Çalıştırma

### 1. Repoyu Klonlayın ve Sanal Ortam Oluşturun
```bash
git clone https://github.com/Senanursunbul/patent_yayin_arastirma_ajani.git
cd patent_yayin_arastirma_ajani
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Ortam Değişkenlerini Ayarlayın
```bash
cp .env.example .env
```
`.env` içinde:
- **Google Gemini API (varsayılan, ücretsiz katman):** `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=<anahtarınız>`, `GEMINI_MODEL=gemini-3.5-flash-lite`
- **DeepSeek API (isteğe bağlı):** `LLM_PROVIDER=deepseek`, `DEEPSEEK_API_KEY=<anahtarınız>`
- **Claude API (isteğe bağlı):** `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=<anahtarınız>`
- **Anahtarsız / Çevrimdışı Mod:** `LLM_PROVIDER=taklit`
- **LangSmith İzleme:** `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY=<anahtarınız>`
- **API Kota ve Maliyet Koruması:** `AZAMI_SORU_KARAKTERI=600`, `AZAMI_CIKTI_TOKENI=512`, `DAKIKALIK_ISTEK_LIMITI=5`, `GUNLUK_ISTEK_KOTASI=30`, `GUNLUK_TOKEN_KOTASI=100000`. Sınır aşılınca `HTTP 429` döner; kalan kota ve harcanan tokenlar `GET /kota` ile izlenir.

### 3. FastAPI Sunucusunu Başlatın
```bash
uvicorn uygulama.ana:uygulama --reload --port 8000
```
Tarayıcıda **`http://localhost:8000/`** adresinden Türkçe web arayüzünü, **`http://localhost:8000/docs`** adresinden ise etkileşimli Swagger API arayüzünü kullanabilirsiniz.

### 4. API Kullanım Örnekleri
```bash
# Canlılık kontrolü (200)
curl http://localhost:8000/healthz

# Türkçe senkron araştırma (200)
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d "{\"soru\": \"Endüstriyel motorlarda enerji verimliliği için kontrol yöntemleri nelerdir?\", \"asenkron_mod\": false}"

# İngilizce asenkron araştırma (202 -> is_id döner, İngilizce rapor üretir)
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"SiC inverter PWM modulation for PMSM drives\", \"async_mode\": true}"

# İş durumu sorgulama
curl http://localhost:8000/jobs/<is_id>
```

---

## Docker ile Çalıştırma

```bash
docker build -t patent-yayin-arastirma-ajani .
docker run --rm -p 8000:8000 --env-file .env patent-yayin-arastirma-ajani
```

---

## MCP Seçimi

Resmi `mcp` Python SDK (`FastMCP`) kullanılarak `araclar/mcp_sunucu.py` içinde özel bir yerel MCP sunucusu geliştirildi ve `araclar/mcp_istemci.py` üzerinden `stdio` aktarımıyla bağlandı:
- `akademik_makale_ara`: Ücretsiz ve anahtarsız **OpenAlex API**'yi zaman aşımı ve sınırlı yeniden deneme ile canlı sorgular; çevrimdışı durumda yerel örnek yayınlara geçer.
- `arxiv_makale_ara`: Ücretsiz ve anahtarsız **arXiv API** üzerinden en güncel ön-baskı makalelerini canlı sorgular (`ARXIV_ENABLED=true`).
- `patent_ara`: Aile tekrarları ve eksik aile kimliği örnekleri içeren yerel patent havuzunu sorgular (ücretli/hesap gerektiren patent API zorunluluğu olmadan çalışır).
- `patent_ailesi_getir`: Patent kimliğine göre bilinen aile üyelerini döndürür.

---

## Test ve Değerlendirme Sonuçları

Birim ve entegrasyon testlerini çalıştırın:
```bash
pytest -v
```

6 altın görevli değerlendirme çalıştırıcısını başlatın:
```bash
python -m degerlendirme.calistirici
```

| Ölçüt | Hedef | Gerçekleşen (Altın Set) |
|---|---|---|
| Geçen Görevler | >= %80 | **6/6 (%100.0)** |
| Ortalama Precision@10 | >= %70 | **%98.3** |
| Ortalama Recall | >= %70 | **%100.0** |
| Aile/DOI Tekilleştirme | >= %80 | **%100.0** |
| Uydurma Belge | 0 | **0** |
| Kanıtsız TRL | 0 | **0** |

---

## Mimari Ödünleşimler (Tradeoffs)

1. **Deterministik Alan Analizi + LLM Planlama/Özetleme:** Tekilleştirme, kaynak karması (hash) ve TRL kanıt kapısı Python içinde deterministik çalışırken, Gemini/DeepSeek/Claude planlama ve özetlemeyi güçlendirir. Böylece **0 uydurma kaynak** ve **0 kanıtsız TRL** garanti edilir.
2. **Türkçe Kod Tabanı + Çok Dilli Kullanım:** Kod içi tüm isimlendirmeler ve dokümantasyon tamamen Türkçe tutulurken, kullanıcı İngilizce sorduğunda İngilizce, Türkçe sorduğunda Türkçe rapor üretir ve uluslararası OpenAlex/patent kaynaklarını tarar.
3. **Bellek İçi İş Deposu:** MVP sadeliği için `ISLER` sözlüğü bellek içi tutulmuştur; çoklu işçi (multi-worker) üretim ortamında SQLite veya Redis ile kolayca değiştirilebilir.
