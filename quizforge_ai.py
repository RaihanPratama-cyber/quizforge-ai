"""QuizForge AI — classical NLP/ML engine (pure Python standard library).

Turns lecture notes / textbook text into:
  * an extractive summary (TF-IDF sentence scoring),
  * keywords,
  * a topic prediction (multinomial Naive Bayes, trained in-code),
  * auto-generated quiz questions (multiple-choice, fill-in-the-blank,
    true/false) and flashcards,
  * a difficulty estimate.

No API key, no network, no third-party model is needed: every model here
is implemented in this file and runs locally and deterministically.
That is a deliberate, disclosed design choice — see README.md.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter, defaultdict

__version__ = "1.0.0"

STOPWORDS = frozenset(
    """a about above after again against all am an and any are as at be because been
    before being below between both but by can cannot could did do does doing down
    during each few for from further had has have having he her here hers herself
    him himself his how i if in into is it its itself let me more most my nor of
    on once only or other ought our ours out over own same shan't she should so
    some such than that the their theirs them themselves then there these they
    this those through to too under until up very was we were what when where
    which while who whom why will with would you your yours yourself yourselves
    also one two three can may might must shall using used use uses often
    """.split()
)

# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")
_WORD_RE = re.compile(r"[a-z][a-z0-9\-']*")


def split_sentences(text: str) -> list[str]:
    """Split text into sentences, keeping only substantial ones."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    parts = _SENTENCE_RE.split(text)
    out = []
    for p in parts:
        p = p.strip()
        if len(p.split()) >= 4:
            out.append(p)
    return out


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, stopwords removed."""
    return [w for w in _WORD_RE.findall((text or "").lower()) if w not in STOPWORDS]


def word_count(text: str) -> int:
    return len((text or "").split())


# ---------------------------------------------------------------------------
# TF-IDF keyword extraction + extractive summary
# ---------------------------------------------------------------------------

def _sentence_tfidf(sentences: list[str]) -> tuple[list[Counter], dict[str, float]]:
    """Return per-sentence term counts and the IDF table for the document."""
    docs = [tokenize(s) for s in sentences]
    n = max(len(docs), 1)
    df: Counter = Counter()
    for toks in docs:
        for w in set(toks):
            df[w] += 1
    idf = {w: math.log((n + 1) / (c + 1)) + 1.0 for w, c in df.items()}
    return [Counter(t) for t in docs], idf


def extract_keywords(text: str, top_n: int = 10) -> list[tuple[str, float]]:
    """Top keywords by summed TF-IDF across sentences, rounded to 3 dp."""
    sentences = split_sentences(text)
    if not sentences:
        return []
    counts, idf = _sentence_tfidf(sentences)
    scores: Counter = Counter()
    for c in counts:
        total = sum(c.values()) or 1
        for w, n in c.items():
            scores[w] += (n / total) * idf[w]
    return [(w, round(s, 3)) for w, s in scores.most_common(top_n)]


def summarize(text: str, max_sentences: int = 3) -> list[str]:
    """Extractive summary: the highest TF-IDF-scoring sentences, in order."""
    sentences = split_sentences(text)
    if not sentences:
        return []
    counts, idf = _sentence_tfidf(sentences)
    scored = []
    for i, c in enumerate(counts):
        total = sum(c.values()) or 1
        score = sum((n / total) * idf[w] for w, n in c.items())
        # Mild preference for mid-length sentences (avoids one-word picks).
        length_bonus = 1.0 if 8 <= len(sentences[i].split()) <= 30 else 0.85
        scored.append((score * length_bonus, i))
    scored.sort(reverse=True)
    chosen = sorted(i for _, i in scored[:max(1, max_sentences)])
    return [sentences[i] for i in chosen]


# ---------------------------------------------------------------------------
# Topic classification — multinomial Naive Bayes, trained in-code
# ---------------------------------------------------------------------------

_TRAINING: dict[str, list[str]] = {
    "Networking": [
        "TCP is a reliable transport protocol that retransmits lost packets and orders segments",
        "IP addresses route packets across networks and routers forward them hop by hop",
        "DNS resolves domain names to IP addresses using name servers",
        "The OSI model layers are physical data link network transport session presentation application",
        "A socket connects a client to a server over a TCP connection on a port",
        "UDP is connectionless and fast but does not guarantee delivery of datagrams",
        "HTTP requests and responses travel over TCP and carry headers and status codes",
        "A firewall filters network traffic and blocks unwanted ports and packets",
    ],
    "Cybersecurity": [
        "Phishing emails trick users into revealing passwords through fake login pages",
        "Malware encrypts files and demands ransom from the victim",
        "A strong password and multi factor authentication protect accounts from attackers",
        "Encryption transforms plaintext into ciphertext with a secret key",
        "A vulnerability allows an attacker to gain unauthorized access to a system",
        "Intrusion detection monitors network traffic for suspicious attack signatures",
        "Social engineering manipulates people to disclose confidential information",
        "Patching software fixes security flaws before attackers can exploit them",
    ],
    "Machine Learning": [
        "A neural network learns weights by gradient descent on training data",
        "Random forest combines many decision trees to classify examples",
        "Training data labels teach a supervised model to predict new inputs",
        "Overfitting happens when a model memorizes training data and fails on new data",
        "A dataset is split into training validation and test sets for evaluation",
        "Features are numerical inputs that describe each example for the model",
        "Clustering groups similar data points without using labels",
        "Accuracy precision and recall measure how well a classifier performs",
    ],
    "Programming": [
        "A function takes arguments returns a value and avoids repeating code",
        "Variables store values and loops repeat instructions until a condition ends",
        "An array holds ordered elements accessed by index in memory",
        "Recursion is a function calling itself with a smaller subproblem",
        "Classes define objects with attributes and methods in object oriented code",
        "Debugging finds and fixes bugs by tracing program execution step by step",
        "A compiler translates source code into machine code for the processor",
        "Git tracks changes commits branches and merges in source code history",
    ],
}


class TopicClassifier:
    """Small multinomial Naive Bayes classifier over the in-code corpus."""

    def __init__(self) -> None:
        self._vocab: set[str] = set()
        self._log_prior: dict[str, float] = {}
        self._log_likelihood: dict[str, dict[str, float]] = {}
        self._train()

    def _train(self) -> None:
        total_docs = sum(len(v) for v in _TRAINING.values())
        for label, docs in _TRAINING.items():
            for d in docs:
                self._vocab.update(tokenize(d))
        vocab_size = len(self._vocab)
        for label, docs in _TRAINING.items():
            self._log_prior[label] = math.log(len(docs) / total_docs)
            counts: Counter = Counter()
            for d in docs:
                counts.update(tokenize(d))
            total_tokens = sum(counts.values())
            self._log_likelihood[label] = {
                w: math.log((counts.get(w, 0) + 1) / (total_tokens + vocab_size))
                for w in self._vocab
            }

    def predict(self, text: str) -> tuple[str, dict[str, float]]:
        """Return (best label, {label: probability}) for the text."""
        toks = tokenize(text)
        if not toks:
            return "General", {label: round(1 / len(_TRAINING), 3) for label in _TRAINING}
        scores: dict[str, float] = {}
        for label in _TRAINING:
            s = self._log_prior[label]
            for w in toks:
                if w in self._vocab:
                    s += self._log_likelihood[label][w]
            scores[label] = s
        # Softmax for readable probabilities.
        top = max(scores.values())
        exps = {k: math.exp(v - top) for k, v in scores.items()}
        total = sum(exps.values())
        probs = {k: round(v / total, 3) for k, v in exps.items()}
        return max(scores, key=scores.get), probs


CLASSIFIER = TopicClassifier()


# ---------------------------------------------------------------------------
# Difficulty estimate
# ---------------------------------------------------------------------------

def estimate_difficulty(text: str) -> dict:
    """Readability-based difficulty: Easy / Medium / Hard + explanation."""
    sentences = split_sentences(text)
    words = (text or "").split()
    if not sentences or not words:
        return {"level": "Unknown", "avg_sentence_length": 0.0,
                "avg_word_length": 0.0, "reason": "Not enough text to judge."}
    avg_sent = len(words) / len(sentences)
    avg_word = sum(len(w.strip(".,;:!?")) for w in words) / len(words)
    score = avg_sent * 0.6 + avg_word * 2.0
    if score < 14:
        level, reason = "Easy", "Short sentences and short words — quick to read."
    elif score < 19:
        level, reason = "Medium", "Moderate sentence and word length."
    else:
        level, reason = "Hard", "Long sentences and long technical words — take it slowly."
    return {"level": level, "avg_sentence_length": round(avg_sent, 1),
            "avg_word_length": round(avg_word, 1), "reason": reason}


# ---------------------------------------------------------------------------
# Quiz + flashcard generation
# ---------------------------------------------------------------------------

def _keyword_sentences(text: str) -> list[tuple[str, str]]:
    """(sentence, keyword) pairs: each sentence matched to its top keyword."""
    sentences = split_sentences(text)
    keywords = [w for w, _ in extract_keywords(text, top_n=12)]
    pairs = []
    for s in sentences:
        toks = tokenize(s)
        hits = [k for k in keywords if k in toks]
        if hits:
            # Prefer the rarest (most specific) keyword in the sentence.
            pairs.append((s, hits[-1]))
    return pairs


def generate_quiz(text: str, seed: int = 42) -> dict:
    """Generate MCQ + fill-in-the-blank + true/false questions from the text."""
    rng = random.Random(seed)
    sentences = split_sentences(text)
    keywords = [w for w, _ in extract_keywords(text, top_n=12)]
    pairs = _keyword_sentences(text)
    mcq, cloze, true_false = [], [], []

    if len(pairs) >= 2 and len(keywords) >= 4:
        rng.shuffle(pairs)
        for sent, answer in pairs[:4]:
            distractors = [k for k in keywords if k != answer]
            rng.shuffle(distractors)
            options = sorted([answer] + distractors[:3])
            if len(options) < 4:
                continue
            blanked = re.sub(rf"\b{re.escape(answer)}\b", "______", sent,
                             count=1, flags=re.IGNORECASE)
            mcq.append({
                "type": "multiple_choice",
                "question": "Which word best completes this sentence from your notes?",
                "sentence": blanked,
                "options": options,
                "answer": answer,
            })
        for sent, answer in pairs[:3]:
            blanked = re.sub(rf"\b{re.escape(answer)}\b", "______", sent,
                             count=1, flags=re.IGNORECASE)
            cloze.append({"type": "fill_in_the_blank", "sentence": blanked,
                          "answer": answer})
        for sent, answer in pairs[:2]:
            wrong = next((k for k in keywords if k != answer), answer)
            swapped = re.sub(rf"\b{re.escape(answer)}\b", wrong, sent,
                             count=1, flags=re.IGNORECASE)
            true_false.append({"type": "true_false", "statement": swapped,
                               "answer": False,
                               "explanation": f"The correct word is '{answer}'."})
            true_false.append({"type": "true_false", "statement": sent,
                               "answer": True,
                               "explanation": "This sentence comes straight from your notes."})
    return {"multiple_choice": mcq, "fill_in_the_blank": cloze,
            "true_false": true_false,
            "total": len(mcq) + len(cloze) + len(true_false)}


def generate_flashcards(text: str, top_n: int = 6) -> list[dict]:
    """One flashcard per top keyword: term on the front, its sentence on the back."""
    cards = []
    for sent, keyword in _keyword_sentences(text)[:top_n]:
        cards.append({"front": keyword.capitalize(), "back": sent})
    # De-duplicate by term, keep first occurrence.
    seen, unique = set(), []
    for c in cards:
        if c["front"] not in seen:
            seen.add(c["front"])
            unique.append(c)
    return unique[:top_n]


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------

def analyze(text: str) -> dict:
    """Run the whole pipeline. Raises ValueError on empty / too-short input."""
    if not (text or "").strip():
        raise ValueError("Please paste some lecture notes first.")
    if word_count(text) < 30:
        raise ValueError("Please paste at least 30 words so the quiz has material to work with.")
    topic, probs = CLASSIFIER.predict(text)
    quiz = generate_quiz(text)
    return {
        "stats": {"words": word_count(text),
                  "sentences": len(split_sentences(text))},
        "topic": {"label": topic, "probabilities": probs},
        "difficulty": estimate_difficulty(text),
        "keywords": [{"word": w, "score": s} for w, s in extract_keywords(text)],
        "summary": summarize(text, max_sentences=3),
        "flashcards": generate_flashcards(text),
        "quiz": quiz,
    }
