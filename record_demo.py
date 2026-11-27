"""Record a real screen demo of QuizForge AI with Playwright (video + stills).

Run from the quizforge/ folder after starting the server, or standalone:
  python3 record_demo.py
It starts its own server on port 8124, drives the real app in Chromium,
saves screenshots to ../storyboard/ and a raw screen recording to ../demo_raw.webm.
"""
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "storyboard")
RAW_VIDEO_DIR = os.path.join(os.path.dirname(HERE), "video_tmp")
os.makedirs(OUT, exist_ok=True)
os.makedirs(RAW_VIDEO_DIR, exist_ok=True)

PORT = 8124


def wait_server():
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("server did not start")


def main():
    server = subprocess.Popen([sys.executable, os.path.join(HERE, "app.py"), str(PORT)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_server()
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 800},
                record_video_dir=RAW_VIDEO_DIR,
                record_video_size={"width": 1280, "height": 800},
            )
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(OUT, "01-home-empty.png"))
            # Load the sample notes.
            page.click("#sample")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(OUT, "02-sample-notes-loaded.png"))
            # Generate.
            page.click("#go")
            page.wait_for_selector("#out:not([hidden])", timeout=10000)
            time.sleep(1.0)
            page.evaluate("window.scrollTo(0, 500)")
            time.sleep(1.2)
            page.screenshot(path=os.path.join(OUT, "03-results-topic-keywords.png"))
            page.evaluate("window.scrollTo(0, 1100)")
            time.sleep(1.2)
            page.screenshot(path=os.path.join(OUT, "04-summary-flashcards.png"))
            # Open the first flashcard.
            page.evaluate("document.querySelector('#cards details').open = true")
            time.sleep(1.0)
            page.screenshot(path=os.path.join(OUT, "05-flashcard-open.png"))
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1.2)
            page.screenshot(path=os.path.join(OUT, "06-quiz.png"))
            # Answer the first MCQ correctly (value == data-a answer).
            page.evaluate("""() => {
              const q = document.querySelector('#quiz .q');
              const ans = q.querySelector('[data-a]').dataset.a;
              q.querySelector(`input[value="${ans}"]`).click();
            }""")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(OUT, "07-quiz-answered-correct.png"))
            # Answer a true/false correctly too.
            page.evaluate("""() => {
              const boxes = document.querySelectorAll('#quiz .q');
              for (const q of boxes) {
                const note = q.querySelector('[data-tf]');
                if (note && !q.dataset.done) {
                  q.querySelector(`input[value="${note.dataset.tf}"]`).click();
                  break;
                }
              }
            }""")
            time.sleep(1.5)
            page.screenshot(path=os.path.join(OUT, "08-quiz-score.png"))
            page.evaluate("window.scrollTo(0, 0)")
            time.sleep(1.0)
            ctx.close()
            browser.close()
        print("screenshots + raw video saved")
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
