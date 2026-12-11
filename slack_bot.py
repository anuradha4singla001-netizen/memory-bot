"""
slack_bot.py
------------
Lets engineers query the memory engine directly from Slack.

When someone types "@memorybot why was X changed?" in Slack:
1. Slack sends that message to this server
2. We query Ollama + ChromaDB locally
3. We send the answer back to Slack

Completely private — everything runs on your machine.
"""

import os
import hmac
import hashlib
import time
import threading
import json
import re
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler


def send_slack_message(channel: str, text: str, bot_token: str):
    payload = json.dumps({"channel": channel, "text": text, "mrkdwn": True}).encode("utf-8")
    req = urllib.request.Request(
        "https://slack.com/api/chat.postMessage",
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {bot_token}"}
    )
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        if not result.get("ok"):
            print(f"Slack error: {result.get('error')}")


def verify_slack_signature(body: bytes, timestamp: str, signature: str, secret: str) -> bool:
    if abs(time.time() - float(timestamp)) > 300:
        return False
    base = f"v0:{timestamp}:{body.decode('utf-8')}"
    expected = "v0=" + hmac.new(secret.encode(), base.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


class SlackBotHandler(BaseHTTPRequestHandler):
    vector_store   = None
    bot_token      = None
    signing_secret = None
    ask_fn         = None
    ollama_model   = "llama3"

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)

        ts  = self.headers.get("X-Slack-Request-Timestamp", "")
        sig = self.headers.get("X-Slack-Signature", "")
        if not verify_slack_signature(body, ts, sig, self.signing_secret):
            self.send_response(403); self.end_headers(); return

        ct   = self.headers.get("Content-Type", "")
        data = json.loads(body) if "application/json" in ct else dict(urllib.parse.parse_qsl(body.decode()))

        # URL verification handshake
        if data.get("type") == "url_verification":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"challenge": data["challenge"]}).encode())
            return

        # Acknowledge immediately (Slack needs response in 3s)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

        event = data.get("event", {})
        if event.get("type") == "app_mention":
            threading.Thread(target=self._handle, args=(event,), daemon=True).start()

    def _handle(self, event):
        channel  = event.get("channel", "")
        text     = event.get("text", "")
        question = re.sub(r"<@[A-Z0-9]+>", "", text).strip()

        if not question:
            send_slack_message(channel,
                "👋 Ask me anything! e.g:\n> `@memorybot why was auth rewritten?`",
                self.bot_token)
            return

        send_slack_message(channel, "🧠 _Searching codebase memory (running locally with Ollama)..._", self.bot_token)

        try:
            answer = self.ask_fn(question, self.vector_store, model=self.ollama_model)
        except Exception as e:
            answer = f"❌ Error: {e}"

        send_slack_message(channel, f"*Q: {question}*\n\n{answer}", self.bot_token)

    def log_message(self, fmt, *args):
        print(f"[SlackBot] {args[0]} {args[1]}")


def start_slack_bot(vector_store, ask_fn, ollama_model: str = "llama3", port: int = 3000):
    bot_token      = os.getenv("SLACK_BOT_TOKEN")
    signing_secret = os.getenv("SLACK_SIGNING_SECRET")

    if not bot_token or not signing_secret:
        print("⚠️  SLACK_BOT_TOKEN or SLACK_SIGNING_SECRET missing from .env")
        return None

    SlackBotHandler.vector_store   = vector_store
    SlackBotHandler.bot_token      = bot_token
    SlackBotHandler.signing_secret = signing_secret
    SlackBotHandler.ask_fn         = ask_fn
    SlackBotHandler.ollama_model   = ollama_model

    server = HTTPServer(("0.0.0.0", port), SlackBotHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    print(f"✅ Slack bot running on port {port}")
    print(f"   Expose with: ngrok http {port}")
    return server
