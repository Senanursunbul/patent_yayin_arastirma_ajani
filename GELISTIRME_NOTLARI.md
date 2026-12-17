# Yapay Zeka Destekli Geliştirme Notları (`GELISTIRME_NOTLARI.md`)

*(Ortak Proje Standardı'ndaki `CLAUDE_CODE_NOTES.md` teslimatının Türkçe karşılığıdır.)*

## 1. Geliştirme Süreci
Proje, **Agentic AI Ortak Proje Standardı** ve **Technology Scouting Agent** alan şartnamesi birleştirilerek aşamalı biçimde geliştirildi:
1. **İskelet ve Sözleşmeler:** `pyproject.toml`, `requirements.txt`, `Dockerfile`, `.env.example` ve katı Pydantic v2 şemaları (`uygulama/semalar.py`) ilk adımda tanımlandı.
2. **Saf Alan Araçları:** Dil tespiti, sorgu genişletme, DOI/aile tekilleştirme, ilgililik puanlama, kümeleme ve katı TRL kanıt kuralları `araclar/alan_araclari.py` içinde LLM'den bağımsız ve test edilebilir biçimde yazıldı.
3. **Gerçek MCP Entegrasyonu:** `araclar/mcp_sunucu.py` (`FastMCP`) ile canlı OpenAlex API + patent araçları sunuldu; `araclar/mcp_istemci.py` üzerinden `stdio` ile bağlandı.
4. **LangGraph `StateGraph`:** 5 düğüm (`planlayici`, `arastirmaci`, `uzman`, `denetci`, `raporlayici`) ve eksik kanıtta `planlayici`'ya dönen koşullu kenar (`denetim_sonrasi_yonlendir`) kuruldu.
5. **FastAPI ve Doğrulama:** `/research`, `/jobs/{is_id}`, `/healthz` uç noktaları, 14 `pytest` testi, 6 altın görevli değerlendirme paketi ve canlı Gemini + OpenAlex + LangSmith doğrulaması tamamlandı.

## 2. İşe Yarayan Prompt Örneği
> "`kanittan_trl_degerlendir(kumeler, belgeler, dil)` fonksiyonunu öyle yaz ki TRL 1-9 puanı YALNIZCA özet metninde somut deney, laboratuvar düzeneği, pilot veya ticari saha kanıtı varsa verilsin. Patent verilmesi tek başına ASLA TRL kanıtı sayılmasın; kanıt yoksa `trl_veya_belirsiz=None` ve açık belirsizlik gerekçesi dönsün. Bunu doğrulayan birim testi ekle."

**Neden etkili oldu?** Net fonksiyon sözleşmesi, açık bir negatif kural (patent tek başına TRL kanıtı olamaz) ve doğrulanabilir bir test kriteri içerdiği için ilk denemede hatasız ve denetlenebilir kod üretti.

## 3. Yakalanan ve Düzeltilen Hatalar
1. **Boş Soruda HTTP 422 Yerine 400 ve Pydantic v2 Serileştirme Hatası:** FastAPI varsayılan olarak HTTP `422` döndürürken API sözleşmesi HTTP `400` istiyordu. Özel yakalayıcı eklendiğinde Pydantic v2'nin `ValueError` nesnesini doğrudan JSON'a çevirememesi (`TypeError`) yakalandı ve `fastapi.encoders.jsonable_encoder` ile çözüldü.
2. **Patent Ailesi Temsilci Seçimi (`AG-04`):** İlk değerlendirme koşusunda kısa başvuru özeti (`EP4155901A1`) arama sırasında önce geldiği için deneysel test kanıtı içeren tescilli patent (`US11689145B2`) tekrar olarak elenmişti. `belgeleri_tekillestir` fonksiyonu daha zengin özete sahip aile üyesini ana temsilci tutacak şekilde güncellenerek başarı oranı `%83.3`'ten `%100.0`'a çıkarıldı.
3. **Olumsuz İfadelerde Yanlış TRL Eşleşmesi:** *"without reporting experimental prototype or field test data"* gibi cümlelerin yanlışlıkla `"experimental"` anahtar kelimesini tetiklememesi için olumsuz ifade koruması eklendi ve birim testiyle doğrulandı.
4. **Canlı Gemini Model Güncellemesi:** Canlı testte Google API'nin yeni hesaplar için `gemini-2.5-flash` yerine `gemini-3.5-flash-lite` modelini zorunlu kıldığı görüldü; varsayılan model güncellenip canlı test `ERRORS: []` ile doğrulandı.
