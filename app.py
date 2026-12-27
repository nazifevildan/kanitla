import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import core

load_dotenv()
HERE = Path(__file__).parent
st.set_page_config(page_title="KanıtLa", page_icon="🔎", layout="wide")

BADGE = {"doğrulandı": ":green[✔ Doğrulandı]", "kısmen": ":orange[◐ Kısmen]",
         "desteklenmiyor": ":red[✖ Desteklenmiyor]", "alıntı bulunamadı": ":red[✖ Alıntı bulunamadı]",
         "kontrol edilemedi": ":gray[? Kontrol edilemedi]"}


def show_claims(rows):
    if not rows:
        st.info("Bu bilgi yüklenen belgelerde bulunamadı.")
        return
    good = sum(r["status"] == "doğrulandı" for r in rows)
    st.caption(f"{good}/{len(rows)} ifade kanıtıyla doğrulandı")
    for r in rows:
        with st.container(border=True):
            st.markdown(BADGE[r["status"]])
            st.text(r["text"])  # belge/model metni HTML olarak çalıştırılmaz
            if r["page"]:
                with st.expander(f"Kanıtı gör — {core.label(r['page'])}"):
                    st.caption("Alıntı")
                    st.code(r["quote"], language=None, wrap_lines=True)
                    st.caption("Sayfanın tamamı")
                    st.text(r["page"]["text"])


def run(action):
    """Model hatalarını kırmızı hata dökümü yerine anlaşılır mesaja çevirir."""
    try:
        return action()
    except (core.QuotaError, core.BusyError) as exc:
        st.warning(str(exc))
    except Exception as exc:
        st.error(f"Beklenmeyen hata: {type(exc).__name__}. Anahtarını ve internetini kontrol et.")
    return None


st.title("🔎 KanıtLa")
st.write("Raporlarını hızlıca incele: cevapları, riskleri ve aksiyonları **kanıtıyla** gör.")

with st.sidebar:
    files = st.file_uploader("PDF raporlarını yükle", type="pdf", accept_multiple_files=True)
    api_key = os.getenv("GEMINI_API_KEY") or st.text_input("Gemini API anahtarı", type="password")
    model = st.selectbox("Model", core.MODELS)
    st.caption("Ücretsiz katmanda gizli şirket veya müşteri belgesi yükleme.")

if not files:
    st.info("Başlamak için soldan bir veya birkaç PDF yükle. Örnek: ornek_rapor.pdf")
    st.stop()

data = [(f.name, f.getvalue()) for f in files]
fingerprint = hashlib.sha256(b"".join(n.encode() + d for n, d in data)).hexdigest()
if st.session_state.get("fingerprint") != fingerprint:
    for key in ("chat", "summary", "review", "metrics"):
        st.session_state.pop(key, None)
    st.session_state.fingerprint = fingerprint

pages = run(lambda: core.load_pdfs(data))
if not pages:
    st.error("PDF'lerden metin okunamadı. Taranmış (resim) PDF'ler desteklenmiyor.")
    st.stop()
st.success(f"{len(files)} belge, {len(pages)} sayfa hazır.")

if not api_key:
    st.warning(".env dosyasına GEMINI_API_KEY ekle veya soldaki kutuya yaz.")
    st.stop()

ask, summary, review, numbers, quality = st.tabs(
    ["💬 Soru Sor", "📝 Yönetici Özeti", "⚠️ Riskler ve Aksiyonlar", "📊 Rakamlar", "🧪 Başarı Ölçümü"])

with ask:
    chat = st.session_state.setdefault("chat", [])
    with st.form("ask", clear_on_submit=True):
        question = st.text_input("Sorun", placeholder="Örn: Bütçe aşımı var mı, nedeni ne?")
        sent = st.form_submit_button("Araştır", type="primary")
    if sent and question.strip():
        def work():
            llm = core.Gemini(api_key, model)
            with st.status("Ajan çalışıyor...", expanded=True) as box:
                rows, trace = core.run_agent(llm, pages, question.strip(), on_step=box.write)
                box.update(label=f"Tamamlandı ({llm.requests} API isteği)", state="complete", expanded=False)
            chat.insert(0, {"q": question.strip(), "rows": rows, "trace": trace})
            return True

        if run(work) is None:
            hits = core.search(pages, question, top_k=3)
            st.caption("Cevap üretilemedi. Sorunla ilgili olabilecek sayfalar:" if hits else "")
            for p in hits:
                with st.expander(core.label(p)):
                    st.text(p["text"])
    for item in chat:
        st.subheader(item["q"])
        show_claims(item["rows"])
        st.caption("Ajan adımları: " + "  →  ".join(item["trace"]))

with summary:
    if st.button("Özet çıkar", type="primary"):
        with st.spinner("Özetleniyor..."):
            result = run(lambda: core.summarize(core.Gemini(api_key, model), pages))
        if result is not None:
            st.session_state.summary = result
    if "summary" in st.session_state:
        show_claims(st.session_state.summary)

with review:
    if st.button("Raporu incele", type="primary"):
        with st.spinner("Rapor inceleniyor..."):
            result = run(lambda: core.review(core.Gemini(api_key, model), pages))
        if result is not None:
            st.session_state.review = result
    if "review" in st.session_state:
        show_claims(st.session_state.review)

with numbers:
    st.caption("Model rakamları bulur; fark ve sapmayı kod hesaplar.")
    if st.button("Rakamları çıkar", type="primary"):
        with st.spinner("Rakamlar aranıyor..."):
            result = run(lambda: core.extract_metrics(core.Gemini(api_key, model), pages))
        if result is not None:
            st.session_state.metrics = result
    if st.session_state.get("metrics") == []:
        st.info("Plan ve gerçekleşen değeri birlikte verilen gösterge bulunamadı.")
    elif st.session_state.get("metrics"):
        table = pd.DataFrame(st.session_state.metrics)
        st.dataframe(table, hide_index=True)
        st.download_button("CSV indir", table.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           "rakamlar.csv", "text/csv")
        proven = table[table["Kanıt"] == "doğrulandı"]
        for unit, group in proven.groupby("Birim"):  # farklı birimler aynı grafiğe konmaz
            st.markdown(f"**Plan ve gerçekleşen ({unit})**")
            st.bar_chart(group.set_index("Kalem")[["Plan", "Gerçekleşen"]], stack=False)
        if len(proven) < len(table):
            st.caption("“Kontrol et” yazan satırlar grafiğe alınmadı; kaynak sayfadan bak.")

with quality:
    st.caption("Hazır sorular her zaman ornek_rapor.pdf üzerinde çalışır. "
               "Ücretsiz kotada birkaç dakika sürebilir.")
    cases = json.loads((HERE / "tests" / "sorular.json").read_text(encoding="utf-8"))
    count = st.slider("Soru sayısı", 3, len(cases), len(cases))
    if st.button("Ölçümü başlat", type="primary"):
        def measure():
            sample = core.load_pdfs([("ornek_rapor.pdf", (HERE / "ornek_rapor.pdf").read_bytes())])
            # az soru seçilse de iki türden örnek olsun
            missing = [c for c in cases if not c["kelimeler"]]
            answerable = [c for c in cases if c["kelimeler"]]
            k = max(1, round(count * len(missing) / len(cases)))
            chosen = answerable[:count - k] + missing[:k]
            with st.status("Ölçülüyor...", expanded=True) as box:
                results = core.evaluate(core.Gemini(api_key, model), sample, chosen, on_progress=box.write)
                box.update(label="Ölçüm bitti", state="complete", expanded=False)
            return results

        result = run(measure)
        if result is not None:
            st.session_state.results = result
    if "results" in st.session_state:
        results = st.session_state.results
        for column, (name, value) in zip(st.columns(5), core.score(results).items()):
            column.metric(name, value)
        table = pd.DataFrame(results)
        st.dataframe(table, hide_index=True)
        st.download_button("Sonuçları indir", table.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           "basari_olcumu.csv", "text/csv")
        st.caption("Puanlama anahtar kelime ve kaynak sayfaya bakar; cevapları gözle de kontrol et.")
