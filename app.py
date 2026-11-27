"""QuizForge AI — zero-dependency web app (Python standard library only).

Run:  python3 app.py            (serves http://localhost:8000)
      python3 app.py 8080       (custom port)

Endpoints:
  GET  /            -> the single-page web UI
  GET  /api/sample  -> built-in sample lecture notes (JSON)
  POST /api/analyze -> {"text": "..."} -> full analysis JSON
  GET  /api/health  -> {"status": "ok"}
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quizforge_ai import analyze  # noqa: E402

SAMPLE_NOTES = """Computer networks move data between devices using agreed rules called protocols. \
TCP is a reliable transport protocol that retransmits lost packets and orders segments correctly. \
UDP is connectionless and fast but does not guarantee delivery of datagrams. \
IP addresses route packets across networks and routers forward them hop by hop. \
DNS resolves domain names to IP addresses using name servers. \
A socket connects a client to a server over a TCP connection on a port. \
HTTP requests and responses travel over TCP and carry headers and status codes. \
A firewall filters network traffic and blocks unwanted ports and packets. \
The OSI model layers are physical, data link, network, transport, session, presentation, and application. \
Encryption transforms plaintext into ciphertext with a secret key so attackers cannot read messages. \
Phishing emails trick users into revealing passwords through fake login pages. \
A strong password and multi factor authentication protect accounts from attackers."""

HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QuizForge AI — Turn lecture notes into a quiz</title>
<style>
:root{--ink:#1c2b33;--mut:#5b6b73;--acc:#0b6fa4;--bg:#f4f8fa;--card:#fff;--line:#dbe6ea}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:#0b2a3a;color:#fff;padding:28px 20px}header h1{margin:0;font-size:28px}header p{margin:6px 0 0;color:#bcd6e2;max-width:640px}
main{max-width:900px;margin:0 auto;padding:20px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-bottom:16px}
textarea{width:100%;min-height:170px;border:1px solid var(--line);border-radius:8px;padding:12px;font:14px/1.5 system-ui,sans-serif;resize:vertical}
.row{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:11px 18px;font-size:15px;cursor:pointer}
button.ghost{background:#fff;color:var(--acc);border:1px solid var(--acc)}
button:disabled{opacity:.6;cursor:wait}
h2{font-size:18px;margin:0 0 10px}h3{font-size:15px;margin:16px 0 6px}
.pill{display:inline-block;background:#e3f1f8;color:#0b4d6b;border-radius:999px;padding:4px 12px;font-size:13px;margin:2px 4px 2px 0}
.kw{display:flex;justify-content:space-between;border-bottom:1px solid #eef3f5;padding:5px 0;font-size:14px}
.q{border:1px solid var(--line);border-radius:8px;padding:12px;margin:10px 0}
.q .opts label{display:block;padding:6px 8px;border-radius:6px;cursor:pointer}
.q .opts label:hover{background:#eef6fa}
.correct{background:#e2f5e6!important}.wrong{background:#fbe3e3!important}
details{margin:8px 0}summary{cursor:pointer;font-weight:600}
.muted{color:var(--mut);font-size:13px}.err{color:#a11;background:#fdecec;border:1px solid #f3c1c1;border-radius:8px;padding:10px}
footer{color:var(--mut);font-size:12px;text-align:center;padding:10px 0 30px}
</style></head><body>
<header><h1>QuizForge AI</h1><p>Paste your lecture notes. Get a summary, the topic, keywords, flashcards and a quiz — in seconds, offline, no account, no API key.</p></header>
<main>
<div class="card"><h2>1 · Your notes</h2>
<textarea id="notes" placeholder="Paste lecture notes here (at least 30 words)…"></textarea>
<div class="row"><button id="go">✨ Generate quiz</button>
<button class="ghost" id="sample">Load sample notes (Networking)</button>
<button class="ghost" id="clear">Clear</button></div>
<div id="err"></div></div>
<div id="out" hidden>
<div class="card"><h2>2 · What the AI found</h2>
<div id="meta"></div><h3>Topic</h3><div id="topic"></div>
<h3>Keywords</h3><div id="kw"></div>
<h3>Summary</h3><ul id="sum"></ul></div>
<div class="card"><h2>3 · Flashcards</h2><div id="cards"></div></div>
<div class="card"><h2>4 · Quiz — click an answer to check it</h2><div id="quiz"></div>
<p class="muted" id="score"></p></div>
</div></main>
<footer>QuizForge AI · Built for the Global AI Builder&rsquo;s Challenge · Classical ML/NLP, runs 100% locally.</footer>
<script>
const $=id=>document.getElementById(id);
let answered=0, right=0;
$('sample').onclick=async()=>{const r=await fetch('/api/sample');const j=await r.json();$('notes').value=j.text;};
$('clear').onclick=()=>{$('notes').value='';$('out').hidden=true;};
$('go').onclick=async()=>{
  $('err').innerHTML='';const b=$('go');b.disabled=true;b.textContent='Forging…';
  try{
    const r=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:$('notes').value})});
    const j=await r.json();
    if(!r.ok) throw new Error(j.error||'Analysis failed');
    render(j);
  }catch(e){$('err').innerHTML='<p class="err">'+e.message+'</p>';}
  b.disabled=false;b.textContent='✨ Generate quiz';
};
function render(j){
  answered=0;right=0;$('score').textContent='';
  $('out').hidden=false;
  $('meta').innerHTML='<span class="pill">'+j.stats.words+' words</span><span class="pill">'+j.stats.sentences+' sentences</span><span class="pill">Difficulty: '+j.difficulty.level+'</span><span class="pill">'+j.difficulty.reason+'</span>';
  $('topic').innerHTML='<b>'+j.topic.label+'</b> <span class="muted">'+Object.entries(j.topic.probabilities).map(([k,v])=>k+' '+Math.round(v*100)+'%').join(' · ')+'</span>';
  $('kw').innerHTML=j.keywords.map(k=>'<div class="kw"><span>'+k.word+'</span><span>'+k.score+'</span></div>').join('');
  $('sum').innerHTML=j.summary.map(s=>'<li>'+s+'</li>').join('');
  $('cards').innerHTML=j.flashcards.map(c=>'<details><summary>'+c.front+'</summary><p>'+c.back+'</p></details>').join('')||'<p class="muted">No flashcards yet.</p>';
  let h='';
  j.quiz.multiple_choice.forEach((q,i)=>{
    h+='<div class="q"><b>Q'+(i+1)+' (multiple choice)</b><p>'+q.sentence+'</p><div class="opts">'+
      q.options.map(o=>'<label><input type="radio" name="mc'+i+'" value="'+o+'"> '+o+'</label>').join('')+
      '</div><p class="muted" data-a="'+q.answer+'"></p></div>';
  });
  j.quiz.fill_in_the_blank.forEach((q,i)=>{
    h+='<div class="q"><b>Fill in the blank '+(i+1)+'</b><p>'+q.sentence+'</p><input data-blank="'+q.answer+'" placeholder="Your answer…" style="padding:8px;border:1px solid #dbe6ea;border-radius:6px;width:220px"> <button class="ghost" onclick="checkBlank(this)">Check</button> <span></span></div>';
  });
  j.quiz.true_false.forEach((q,i)=>{
    h+='<div class="q"><b>True or false '+(i+1)+'</b><p>'+q.statement+'</p><div class="opts"><label><input type="radio" name="tf'+i+'" value="true"> True</label><label><input type="radio" name="tf'+i+'" value="false"> False</label></div><p class="muted" data-tf="'+q.answer+'" data-ex="'+q.explanation+'"></p></div>';
  });
  $('quiz').innerHTML=h||'<p class="muted">Not enough material for questions — paste more notes.</p>';
  document.querySelectorAll('#quiz input[type=radio]').forEach(inp=>inp.onchange=()=>{
    const box=inp.closest('.q'); if(box.dataset.done) return; box.dataset.done='1';
    const note=box.querySelector('[data-a],[data-tf]');
    if(note){let ok=false;
      if(note.dataset.a!==undefined){ok=inp.value===note.dataset.a; note.textContent=ok?'✓ Correct!':'✗ The answer is “'+note.dataset.a+'”.';}
      else{ok=String(inp.value==='true')===note.dataset.tf; note.textContent=(ok?'✓ Correct! ':'✗ ')+note.dataset.ex;}
      box.querySelectorAll('label').forEach(l=>{const v=l.querySelector('input').value;
        if(note.dataset.a!==undefined&&v===note.dataset.a)l.classList.add('correct');
        if(note.dataset.tf!==undefined&&String(v==='true')===note.dataset.tf)l.classList.add('correct');});
      if(!ok) inp.closest('label').classList.add('wrong');
      answered++; if(ok)right++; $('score').textContent='Score so far: '+right+' / '+answered+' answered correctly.';}
  });
}
function checkBlank(btn){
  const inp=btn.previousElementSibling, span=btn.nextElementSibling;
  const ok=inp.value.trim().toLowerCase()===btn.parentElement.querySelector('[data-blank]').dataset.blank.toLowerCase();
  span.textContent=ok?'✓ Correct!':'✗ The answer is “'+btn.parentElement.querySelector('[data-blank]').dataset.blank+'”.';
  answered++; if(ok)right++; $('score').textContent='Score so far: '+right+' / '+answered+' answered correctly.';
}
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, status, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, HTML, "text/html; charset=utf-8")
        elif self.path == "/api/sample":
            self._send(200, json.dumps({"text": SAMPLE_NOTES}))
        elif self.path == "/api/health":
            self._send(200, json.dumps({"status": "ok"}))
        else:
            self._send(404, json.dumps({"error": "Not found"}))

    def do_POST(self):
        if self.path != "/api/analyze":
            self._send(404, json.dumps({"error": "Not found"}))
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
            result = analyze(payload.get("text", ""))
            self._send(200, json.dumps(result))
        except ValueError as e:
            self._send(400, json.dumps({"error": str(e)}))
        except Exception as e:  # noqa: BLE001 - never crash the demo server
            self._send(500, json.dumps({"error": f"Server error: {e}"}))


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"QuizForge AI running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
