"""Tests for QuizForge AI — run:  python3 -m unittest test_quizforge -v"""

import json
import os
import sys
import unittest
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quizforge_ai as qf  # noqa: E402
from app import SAMPLE_NOTES  # noqa: E402

NETWORKING = SAMPLE_NOTES
SECURITY = ("Phishing emails trick users into revealing passwords through fake login pages. "
            "Malware encrypts files and demands ransom from the victim. "
            "A strong password and multi factor authentication protect accounts from attackers. "
            "Encryption transforms plaintext into ciphertext with a secret key. "
            "A vulnerability allows an attacker to gain unauthorized access to a system. "
            "Intrusion detection monitors network traffic for suspicious attack signatures. "
            "Social engineering manipulates people to disclose confidential information. "
            "Patching software fixes security flaws before attackers can exploit them.")
ML_TEXT = ("A neural network learns weights by gradient descent on training data. "
           "Random forest combines many decision trees to classify examples. "
           "Training data labels teach a supervised model to predict new inputs. "
           "Overfitting happens when a model memorizes training data and fails on new data. "
           "A dataset is split into training validation and test sets for evaluation. "
           "Features are numerical inputs that describe each example for the model. "
           "Clustering groups similar data points without using labels. "
           "Accuracy precision and recall measure how well a classifier performs.")


class TestTextUtils(unittest.TestCase):
    def test_split_sentences(self):
        s = qf.split_sentences("Hello world, this is a test. Second sentence here for real!")
        self.assertEqual(len(s), 2)

    def test_split_empty(self):
        self.assertEqual(qf.split_sentences(""), [])
        self.assertEqual(qf.split_sentences("   "), [])

    def test_tokenize_removes_stopwords(self):
        toks = qf.tokenize("The quick brown fox jumps over the lazy dog")
        self.assertIn("quick", toks)
        self.assertNotIn("the", toks)

    def test_word_count(self):
        self.assertEqual(qf.word_count("one two three"), 3)


class TestKeywordsAndSummary(unittest.TestCase):
    def test_keywords_nonempty_and_sorted(self):
        kws = qf.extract_keywords(NETWORKING, top_n=5)
        self.assertEqual(len(kws), 5)
        scores = [s for _, s in kws]
        self.assertEqual(scores, sorted(scores, reverse=True))
        words = [w for w, _ in kws]
        self.assertTrue(any(w in words for w in ("tcp", "packets", "network", "protocol")))

    def test_keywords_empty_text(self):
        self.assertEqual(qf.extract_keywords(""), [])

    def test_summary_returns_real_sentences(self):
        s = qf.summarize(NETWORKING, max_sentences=3)
        self.assertEqual(len(s), 3)
        for sent in s:
            self.assertIn(sent, NETWORKING)

    def test_summary_short_text(self):
        s = qf.summarize("Short text here for testing purposes only.", max_sentences=3)
        self.assertEqual(len(s), 1)


class TestClassifier(unittest.TestCase):
    def test_networking_text(self):
        label, probs = qf.CLASSIFIER.predict(NETWORKING)
        self.assertEqual(label, "Networking")

    def test_security_text(self):
        label, _ = qf.CLASSIFIER.predict(SECURITY)
        self.assertEqual(label, "Cybersecurity")

    def test_ml_text(self):
        label, _ = qf.CLASSIFIER.predict(ML_TEXT)
        self.assertEqual(label, "Machine Learning")

    def test_probabilities_sum_to_one(self):
        _, probs = qf.CLASSIFIER.predict(NETWORKING)
        self.assertAlmostEqual(sum(probs.values()), 1.0, places=2)

    def test_empty_text_falls_back(self):
        label, _ = qf.CLASSIFIER.predict("")
        self.assertEqual(label, "General")


class TestDifficulty(unittest.TestCase):
    def test_easy_short_text(self):
        d = qf.estimate_difficulty("Cats are cute pets. Dogs are fun too. Birds can sing songs.")
        self.assertEqual(d["level"], "Easy")

    def test_hard_technical_text(self):
        long_words = ("Cryptographic authentication mechanisms systematically validate "
                      "interoperability specifications across heterogeneous infrastructures.")
        d = qf.estimate_difficulty(long_words + " " + long_words)
        self.assertEqual(d["level"], "Hard")

    def test_empty(self):
        self.assertEqual(qf.estimate_difficulty("")["level"], "Unknown")


class TestQuiz(unittest.TestCase):
    def test_mcq_structure(self):
        quiz = qf.generate_quiz(NETWORKING)
        self.assertGreater(len(quiz["multiple_choice"]), 0)
        for q in quiz["multiple_choice"]:
            self.assertEqual(len(q["options"]), 4)
            self.assertIn(q["answer"], q["options"])
            self.assertIn("______", q["sentence"])

    def test_cloze_answer_in_original(self):
        quiz = qf.generate_quiz(NETWORKING)
        self.assertGreater(len(quiz["fill_in_the_blank"]), 0)
        for q in quiz["fill_in_the_blank"]:
            self.assertIn(q["answer"].lower(), NETWORKING.lower())

    def test_true_false_balanced(self):
        quiz = qf.generate_quiz(NETWORKING)
        answers = [q["answer"] for q in quiz["true_false"]]
        self.assertIn(True, answers)
        self.assertIn(False, answers)

    def test_total_matches_parts(self):
        quiz = qf.generate_quiz(NETWORKING)
        self.assertEqual(quiz["total"], len(quiz["multiple_choice"])
                         + len(quiz["fill_in_the_blank"]) + len(quiz["true_false"]))

    def test_deterministic_same_seed(self):
        self.assertEqual(qf.generate_quiz(NETWORKING, seed=7),
                         qf.generate_quiz(NETWORKING, seed=7))

    def test_short_text_no_crash(self):
        quiz = qf.generate_quiz("Too short.")
        self.assertEqual(quiz["total"], 0)


class TestFlashcards(unittest.TestCase):
    def test_flashcards_have_front_back(self):
        cards = qf.generate_flashcards(NETWORKING)
        self.assertGreater(len(cards), 0)
        for c in cards:
            self.assertTrue(c["front"] and c["back"])
            self.assertIn(c["front"].lower(), NETWORKING.lower())

    def test_flashcards_unique_terms(self):
        fronts = [c["front"] for c in qf.generate_flashcards(NETWORKING)]
        self.assertEqual(len(fronts), len(set(fronts)))


class TestAnalyzePipeline(unittest.TestCase):
    def test_full_pipeline(self):
        r = qf.analyze(NETWORKING)
        self.assertEqual(r["topic"]["label"], "Networking")
        self.assertGreater(r["quiz"]["total"], 0)
        self.assertEqual(len(r["summary"]), 3)
        self.assertEqual(len(r["keywords"]), 10)
        self.assertGreater(len(r["flashcards"]), 0)
        self.assertIn(r["difficulty"]["level"], ("Easy", "Medium", "Hard"))

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            qf.analyze("")

    def test_too_short_raises(self):
        with self.assertRaises(ValueError):
            qf.analyze("Only a few words here.")


class TestServer(unittest.TestCase):
    """Live HTTP checks against the real server (started by run_tests.sh)."""

    BASE = "http://127.0.0.1:8123"

    def _get(self, path):
        with urllib.request.urlopen(self.BASE + path, timeout=5) as r:
            return r.status, r.read()

    def test_health(self):
        status, body = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

    def test_homepage_serves_ui(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"QuizForge AI", body)
        self.assertIn(b"Generate quiz", body)

    def test_sample_endpoint(self):
        status, body = self._get("/api/sample")
        self.assertEqual(status, 200)
        self.assertGreater(len(json.loads(body)["text"].split()), 30)

    def test_analyze_endpoint(self):
        req = urllib.request.Request(
            self.BASE + "/api/analyze",
            data=json.dumps({"text": NETWORKING}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            result = json.loads(r.read())
        self.assertEqual(r.status, 200)
        self.assertEqual(result["topic"]["label"], "Networking")
        self.assertGreater(result["quiz"]["total"], 0)

    def test_analyze_rejects_empty(self):
        req = urllib.request.Request(
            self.BASE + "/api/analyze",
            data=json.dumps({"text": ""}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("expected HTTP 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)


if __name__ == "__main__":
    unittest.main()
