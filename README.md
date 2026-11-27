# QuizForge AI — Turn lecture notes into a quiz

Paste lecture notes. Get a summary, the topic, keywords, flashcards and an
auto-generated quiz — in seconds, offline, no account, no API key.

Built by **Raihan Pratama** (Politeknik Caltex Riau) for the
**Global AI Builder's Challenge** (Devpost, 21–28 Nov 2026). Solo entry.

## Run it

```bash
python3 app.py            # serves http://127.0.0.1:8000
python3 app.py 8080       # custom port
```

Requirements: **Python 3.10+ only. No third-party packages, no API key,
no internet needed.** Open the URL in any browser, paste notes
(at least 30 words), click **Generate quiz**.

## What it does

| Feature | How it works |
|---|---|
| Topic classification | Multinomial Naive Bayes, trained in-code on 32 labelled sentences across Networking, Cybersecurity, Machine Learning, Programming |
| Keywords | TF-IDF across the sentences of your notes |
| Summary | Extractive — the 3 highest TF-IDF-scoring sentences, in original order |
| Flashcards | One card per top keyword; the defining sentence is on the back |
| Quiz | 4 multiple-choice + 3 fill-in-the-blank + 4 true/false, generated from *your* notes (not a fixed bank); instant marking + running score |
| Difficulty | Readability estimate (sentence/word length) — Easy / Medium / Hard |

## Verified results (sample networking notes, 149 words)

- Topic: **Networking — 100%** (Cybersecurity / ML / Programming: 0%)
- Difficulty: Medium (avg sentence 12.4 words, avg word 5.5 chars)
- Quiz generated: **11 questions** (4 MCQ, 3 cloze, 4 true/false)
- Flashcards: 6 · Summary: 3 sentences · Top keywords: tcp, packets, attackers, hop, ip
- Full JSON output: `../evidence-analyze-sample.json`

## Tests

```bash
./run_tests.sh     # unit tests + live HTTP tests against the real server
```

**32/32 tests pass** (text utils, TF-IDF, classifier incl. all 3 held-out
topics, difficulty, quiz structure + determinism, flashcards, full pipeline,
and 5 live server tests: health, homepage, sample, analyze, empty-input 400).

## Project layout

```
quizforge_ai.py      classical NLP/ML engine (stdlib only)
app.py               web server + single-page UI (stdlib http.server)
test_quizforge.py    unittest suite (32 tests)
run.sh / run_tests.sh
record_demo.py       re-records the demo (Playwright + Chromium)
```

Demo assets live one level up: `../storyboard/` (8 real screenshots),
`../video/quizforge-ai-demo.mp4` (2:11), `../audio/` (Piper TTS narration),
`../narration-script.md`.

## AI disclosure (honest)

- **AI in the finished project:** classical ML/NLP only — TF-IDF, Naive Bayes,
  and a rule-based question generator implemented from scratch in
  `quizforge_ai.py`. No LLM, no cloud model, no API key. This is deliberate:
  it works offline anywhere, and it cannot invent facts beyond the user's notes.
- **AI during development:** an AI coding assistant drafted code that I
  (Raihan) reviewed, tested (32 tests, all passing), debugged (fixed a real
  classifier vocabulary bug found by the tests), and verified by running the
  app and recording the demo. AI-generated code was kept only where tests
  and live runs confirmed it works.
- **No sponsor tools used.** No third-party services at all.

## Limitations

- English text only; needs ≥ 30 words (fewer → clear error message).
- The classifier knows 4 topics; anything else lands on the closest one
  (probabilities are shown, so this is visible).
- Quiz questions are built from sentences in the notes — typos in the notes
  become typos in the questions.
- No persistence: closing the page clears the quiz (by design — no accounts,
  no data stored anywhere).
