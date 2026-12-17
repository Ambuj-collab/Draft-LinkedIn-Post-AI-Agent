"""Local web UI: python web.py  ->  http://127.0.0.1:5000"""
import secrets
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)
CSRF = secrets.token_urlsafe(24)  # per-run token so other sites can't hit /publish
DRAFTS = Path(__file__).parent / "drafts"

PAGE = """<!doctype html><meta charset=utf-8><title>LinkedIn Draft Agent</title>
<style>
body{font:15px system-ui;max-width:760px;margin:30px auto;padding:0 16px;color:#222}
input,textarea,button{font:inherit;width:100%;box-sizing:border-box;margin:4px 0 10px;padding:8px}
button{width:auto;padding:8px 16px;cursor:pointer}textarea{min-height:320px}
.row{display:flex;gap:10px}.row>div{flex:1}small,#status{color:#666}
</style>
<h2>LinkedIn Draft Agent</h2>
<label>Topic</label><input id=topic placeholder="e.g. Flaky tests in Playwright">
<div class=row><div><label>Tone</label><input id=tone value="practical and conversational"></div>
<div><label>Audience</label><input id=aud value="professionals on LinkedIn interested in this topic"></div></div>
<label>Your angle / experience (optional)</label><input id=notes>
<button id=go onclick=draft()>Research &amp; draft</button> <span id=status></span>
<div id=out hidden>
<label>Draft (editable) <small id=count></small></label><textarea id=post oninput=cnt()></textarea>
<label>Sources</label><pre id=src></pre>
<button onclick=copyOpen()>Copy &amp; open LinkedIn</button>
<button onclick=pub() title="Needs one-time LinkedIn developer app setup">Publish via API (optional)</button>
</div>
<script>
const T="__CSRF__",$=i=>document.getElementById(i);
const cnt=()=>$('count').textContent=$('post').value.length+" chars";
async function call(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF':T},body:JSON.stringify(body)});
 const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
async function draft(){
 if(!$('topic').value.trim())return;
 $('go').disabled=true;$('status').textContent='Researching the web and drafting... (up to a minute)';
 try{const d=await call('/draft',{topic:$('topic').value,tone:$('tone').value,audience:$('aud').value,notes:$('notes').value});
  $('post').value=d.post;$('src').textContent=d.sources.join('\\n');$('out').hidden=false;cnt();$('status').textContent='Saved to '+d.saved}
 catch(e){$('status').textContent='Error: '+e.message}
 $('go').disabled=false}
async function copyOpen(){
 try{await navigator.clipboard.writeText($('post').value)}catch(e){$('post').select();document.execCommand('copy')}
 window.open('https://www.linkedin.com/feed/?shareActive=true','_blank');
 $('status').textContent='Copied! Paste (Cmd+V) into the LinkedIn post box and click Post.'}
async function pub(){
 if(!confirm('Publish this PUBLICLY to your LinkedIn feed?'))return;
 try{const r=await call('/publish',{text:$('post').value});$('status').textContent='Published: '+r.id}
 catch(e){$('status').textContent='Error: '+e.message}}
</script>"""


@app.get("/")
def index():
    return PAGE.replace("__CSRF__", CSRF)


def _guard():
    if request.headers.get("X-CSRF") != CSRF or not request.is_json:
        return jsonify(error="forbidden"), 403


@app.post("/draft")
def draft():
    if (g := _guard()):
        return g
    from agent import draft_post
    b = request.get_json()
    topic = (b.get("topic") or "").strip()[:300]
    if not topic:
        return jsonify(error="topic required"), 400
    try:
        d = draft_post(topic, (b.get("tone") or "practical")[:100],
                       (b.get("audience") or "a general LinkedIn audience")[:100], (b.get("notes") or "")[:1000])
    except Exception as e:
        return jsonify(error=str(e)), 500
    DRAFTS.mkdir(exist_ok=True)
    path = DRAFTS / f"{datetime.now():%Y%m%d-%H%M%S}.md"
    path.write_text(d["post"] + "\n\n---SOURCES---\n" + "\n".join(d["sources"]) + "\n")
    return jsonify(post=d["post"], sources=d["sources"], saved=path.name)


@app.post("/publish")
def publish_route():
    if (g := _guard()):
        return g
    from linkedin import publish
    text = (request.get_json().get("text") or "").strip()
    if not text or len(text) > 3000:
        return jsonify(error="text must be 1-3000 chars"), 400
    try:
        return jsonify(id=publish(text))
    except (Exception, SystemExit) as e:
        return jsonify(error=str(e)), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
