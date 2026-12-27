"""API anahtarı ve internet gerektirmez: python -m unittest discover tests"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import core

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = core.load_pdfs([("ornek_rapor.pdf", (ROOT / "ornek_rapor.pdf").read_bytes())])
QUOTE = "Yazılım lisansı giderleri bütçeyi yüzde 12 aştı."


class FakeModel:
    def __init__(self, script, verdict="destekliyor"):
        self.script, self.verdict, self.finals = list(script), verdict, []

    def start(self, question):
        return []

    def step(self, history, final):
        self.finals.append(final)
        return self.script.pop(0)

    def reply(self, history, results):
        history.extend(results)

    def json(self, prompt):
        if self.verdict is None:
            raise core.QuotaError(10)
        return [{"no": 0, "karar": self.verdict}]


def script(quote=QUOTE, page=1, read=True):
    answer = {"bulunamadi": False, "iddialar": [{"metin": "Lisans giderleri bütçeyi aştı.", "sayfa_id": page, "alinti": quote}]}
    steps = [[("1", "ara", {"sorgu": "bütçe aşımı"})]]
    if read:
        steps.append([("2", "oku", {"idler": [page, 99]})])
    return steps + [[("3", "cevapla", answer)]]


def status(**kwargs):
    verdict = kwargs.pop("verdict", "destekliyor")
    rows, _ = core.run_agent(FakeModel(script(**kwargs), verdict), PAGES, "soru")
    return rows[0]["status"]


class CoreTest(unittest.TestCase):
    def test_pdf_and_search(self):
        self.assertEqual(len(PAGES), 6)
        self.assertEqual(core.search(PAGES, "lisans giderlerinde bütçe")[0]["page"], 1)
        self.assertEqual(core.search(PAGES, "tedarikçi teslimatı gecikmesi")[0]["page"], 3)
        self.assertEqual(core.search(PAGES, "fotosentez"), [])

    def test_verified(self):
        self.assertEqual(status(), "doğrulandı")

    def test_fake_quote_is_rejected(self):
        self.assertEqual(status(quote="Yazılım lisansı giderleri bütçenin altında kaldı."), "alıntı bulunamadı")

    def test_search_results_count_as_read(self):
        self.assertEqual(status(read=False), "doğrulandı")

    def test_unread_page_is_rejected(self):
        answer = {"bulunamadi": False, "iddialar": [{"metin": "x", "sayfa_id": 1, "alinti": QUOTE}]}
        rows, _ = core.run_agent(FakeModel([[("1", "cevapla", answer)]]), PAGES, "soru")
        self.assertEqual(rows[0]["status"], "alıntı bulunamadı")

    def test_judge_can_reject(self):
        self.assertEqual(status(verdict="desteklemiyor"), "desteklenmiyor")

    def test_quota_never_counts_as_verified(self):
        self.assertEqual(status(verdict=None), "kontrol edilemedi")

    def test_not_found(self):
        model = FakeModel([[("1", "cevapla", {"bulunamadi": True, "iddialar": []})]])
        self.assertEqual(core.run_agent(model, PAGES, "yeni ofis?")[0], [])

    def test_step_limit_forces_answer(self):
        model = FakeModel([[("1", "ara", {"sorgu": "x"})]] * 4)
        with self.assertRaises(core.BusyError):
            core.run_agent(model, PAGES, "soru", max_steps=4)
        self.assertEqual(model.finals, [False, False, False, True])

    def test_review_checks_quotes(self):
        good = {"metin": "Risk: lisans aşımı", "sayfa_id": 1, "alinti": QUOTE}
        bad = dict(good, alinti="Raporda hiç olmayan uydurma bir cümle.")

        class Review:
            def json(self, prompt):
                if "karar" in prompt and "alinti" in prompt and prompt.startswith("Her madde"):
                    return [{"no": 0, "karar": "destekliyor"}]
                return [good, bad]

        rows = core.review(Review(), PAGES)
        self.assertEqual([r["status"] for r in rows], ["doğrulandı", "alıntı bulunamadı"])

    def test_turkish_numbers(self):
        self.assertEqual(core.to_number("1.344.000"), 1344000)
        self.assertEqual(core.to_number("%99,5"), 99.5)

    def test_metrics_are_computed_and_checked(self):
        good = {"kalem": "Lisans", "plan": "1.200.000", "gerceklesen": "1.344.000", "birim": "TL",
                "sayfa_id": 2, "alinti": "Yazılım lisansı 1.200.000 1.344.000"}
        wrong = dict(good, gerceklesen="1.999.000")

        class Numbers:
            def json(self, prompt):
                return [good, wrong]

        rows = core.extract_metrics(Numbers(), PAGES)
        self.assertEqual((rows[0]["Fark"], rows[0]["Sapma %"], rows[0]["Kanıt"]), (144000, 12.0, "doğrulandı"))
        self.assertEqual(rows[1]["Kanıt"], "kontrol et")

    def test_evaluation_waits_for_quota_and_scores(self):
        class Flaky(FakeModel):
            failed = False

            def start(self, question):
                if not self.failed:
                    self.failed = True
                    raise core.QuotaError(5)
                return []

        model = Flaky([[("1", "cevapla", {"bulunamadi": True, "iddialar": []})]])
        waits = []
        results = core.evaluate(model, PAGES, [{"soru": "Ciro?", "kelimeler": [], "sayfalar": []}], sleep=waits.append)
        self.assertEqual(waits, [6])
        self.assertEqual(core.score(results)["Uydurmama başarısı"], "%100")


if __name__ == "__main__":
    unittest.main()
