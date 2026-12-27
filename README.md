# 🔎 KanıtLa

İş raporlarını incele, cevabını kanıtıyla al.

**Problem:** İşte uzun raporları incelerken rakamları, riskleri ve yapılacak işleri bulmak zaman alıyor; genel sohbet botları ise uydurabiliyor.

**Çözüm:** PDF raporlarını yükle; soru sor, yönetici özeti al veya riskleri ve aksiyonları çıkar. Her ifade kaynağıyla gösterilir.

## Nasıl çalışır?
1. **Ajan döngüsü:** Model `ara` → `oku` → `cevapla` araçlarını seçer (en fazla 4 adım). Araçları kod çalıştırır.
2. **Arama:** Türkçe eklere karşı basit kök alma ile BM25 sıralaması (ek API isteği yok).
3. **İki aşamalı kanıt kontrolü:** Kod, alıntının okunan sayfada gerçekten geçtiğine bakar; sonra model, alıntının ifadeyi destekleyip desteklemediğini denetler.
4. **Rapor incelemesi:** Riskler, kararlar ve aksiyonlar aynı kanıt kontrolünden geçer.

## Rakam analizi
Raporda planı ve gerçekleşeni verilen göstergeler tabloya dökülür. Model yalnızca rakamları bulur; kanıt kontrolü, fark ve sapma yüzdesi kodla yapılır. Grafik ve CSV çıktısı vardır.

## Başarı ölçümü
`tests/sorular.json` içindeki 10 soru (7 cevaplanabilir, 3 belgede olmayan) örnek raporda çalıştırılır. Cevap doğruluğu, uydurmama başarısı, kanıtlı ifade oranı ve ortalama süre raporlanır. Puanlama anahtar kelime ve kaynak sayfaya dayanır; küçük bir test setidir, genel doğruluk garantisi değildir.

## Kurulum (Windows)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env    # içine kendi Gemini anahtarını yaz
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Testler (anahtar gerekmez): `.\.venv\Scripts\python.exe -m unittest discover tests`

## Sınırlar
- Taranmış (resim) PDF'ler okunmaz.
- Doğrulama bir yardımcıdır, garanti değildir; destek kararını da bir model verir. Önemli kararlardan önce kaynağı kontrol edin.
- Kelime tabanlı arama eş anlamlıları kaçırabilir.
- Uzun belgelerde özet ve inceleme, her sayfanın yalnızca baş kısmını kullanır.
- Ücretsiz katmanda dakikalık istek sınırı vardır; bir soru en fazla yaklaşık 5 istek kullanır. Gizli şirket veya müşteri belgesi yüklemeyin.

## Elle test (örnek rapor ile)
| Soru | Beklenen | Sonuç |
|---|---|---|
| Bütçe aşımı var mı? | Lisans yüzde 12, toplam yüzde 3 (sayfa 1-2) | |
| Teslimat neden gecikti? | Tedarikçi, sayfa 3 | |
| Yeni sistem ne zaman devreye girecek? | 15 Mart, sayfa 5 | |
| Çalışan sayısı kaç? | Belgede bulunamadı | |
| Bütçenin altında mı kalındı? | Hayır, lisans giderleri aştı | |

_Kodun hazırlanmasında yapay zekâ araçlarından yararlanılmıştır._

## Demo
Video: https://www.youtube.com/watch?v=QDvxItJm23E

## Ölçüm sonucu (27 Aralık 2026, 10 soru, örnek rapor)
- Cevap doğruluğu: %100 (7/7)
- Uydurmama başarısı: %100 (3/3)
- Kanıtlı ifade oranı: %100
- Ortalama süre: 6,5 sn

İlk ölçümlerde doğruluk %67 ve %57 çıktı. Nedeni, ajanın arama sonucunda sayfaların yalnızca ilk 200 karakterini görmesiydi; düzeltildi. Düzeltme aynı test sorularındaki hatalara bakılarak yapıldığı için %100, yeni belgelerdeki başarıyı garanti etmez.
