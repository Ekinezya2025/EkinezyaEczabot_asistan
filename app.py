"""
Ekinezya Medical RAG Chatbot — Ana Flask Uygulaması
====================================================
- RAG Zinciri : LangChain + Qdrant + OpenAI (rag_adapter.py'den)
- STT         : Whisper (speech_to_text.py → WhisperSTT)
- TTS         : Edge TTS (text_to_speech.py → EdgeTTS)
- Arayüz      : Mevcut Flask/Jinja şablonları (chat.html değişmedi)
"""

from __future__ import annotations  # EN TEPEDE OLMALI

import os
import sys
import io
import tempfile
from pathlib import Path
from typing import Any, Dict, List

# ---------- .env yükleme (override=True → VS Code uyarısını aşar) ----------
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env", override=True)

# ---------- UTF-8 stdout (Türkçe karakterler için) ----------
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
os.environ["PYTHONIOENCODING"] = "utf-8"

from flask import Flask, render_template, request, jsonify, send_file

# ============================================================
# 1. RAG ZINCIRI
# ============================================================
from rag_adapter import RagAdapter, get_final_rag_chain

_rag_adapter: RagAdapter | None = None


def get_rag_adapter() -> RagAdapter:
    global _rag_adapter
    if _rag_adapter is None:
        print("RAG zinciri başlatılıyor (ilk istek)...")
        _rag_adapter = RagAdapter()
        print("RAG zinciri hazır.")
    return _rag_adapter


# ============================================================
# 2. STT (Whisper)
# ============================================================
from speech_to_text import WhisperSTT

_stt: WhisperSTT | None = None


def get_stt() -> WhisperSTT:
    global _stt
    if _stt is None:
        model_name = os.getenv("WHISPER_MODEL", "base")
        language   = os.getenv("WHISPER_LANGUAGE", "tr")
        print(f"Whisper modeli yükleniyor: {model_name}")
        _stt = WhisperSTT(model_name=model_name, language=language)
        print("Whisper modeli hazır.")
    return _stt


# ============================================================
# 3. TTS (Edge TTS)
# ============================================================
from text_to_speech import EdgeTTS

_tts: EdgeTTS | None = None


def get_tts() -> EdgeTTS:
    global _tts
    if _tts is None:
        _tts = EdgeTTS()
    return _tts


# ============================================================
# 4. Transkript normalizer (opsiyonel)
# ============================================================
try:
    from medical_normalizer import MedicalTranscriptNormalizer
    _normalizer = MedicalTranscriptNormalizer()
except Exception:
    _normalizer = None


def normalize_query(text: str) -> str:
    if _normalizer is not None:
        result = _normalizer.normalize(text)
        return result.normalized_text or text
    return text.strip()


# ============================================================
# 5. Flask Uygulaması
# ============================================================
app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/chat", methods=["GET"])
def chat():
    return render_template("chat.html")


@app.route("/chat", methods=["POST"])
def handle_chat_query():
    try:
        data       = request.get_json(force=True)
        user_query = (data.get("message") or "").strip()
    except Exception:
        return jsonify({"reply": "Geçersiz istek formatı.", "status": "error"}), 400

    if not user_query:
        return jsonify({"reply": "Lütfen bir mesaj yazın.", "status": "error"}), 400

    print(f"[CHAT] Sorgu: {user_query}")

    try:
        normalized = normalize_query(user_query)
        adapter    = get_rag_adapter()
        rag_result = adapter.ask(normalized)

        answer: str         = rag_result.answer
        raw:    Any         = rag_result.raw
        sources: List[Dict] = []

        if isinstance(raw, dict):
            context_docs = raw.get("context", [])
            seen_drugs: set[str] = set()
            for doc in context_docs:
                meta      = getattr(doc, "metadata", {})
                drug_name = (
                    meta.get("İlaç Adı")
                    or meta.get("ilac_adi")
                    or meta.get("drug_name")
                )
                pdf_link = meta.get("PDF Linki") or meta.get("pdf_link")
                if drug_name and drug_name not in seen_drugs:
                    entry = {"name": drug_name}
                    if pdf_link:
                        entry["link"] = pdf_link
                    sources.append(entry)
                    seen_drugs.add(drug_name)

        return jsonify({
            "query":   user_query,
            "reply":   answer,
            "sources": sources,
            "status":  "success",
        })

    except Exception as e:
        print(f"[CHAT ERROR] {e}")
        return jsonify({
            "reply":   "RAG sistemi yanıt üretirken bir hata oluştu. Lütfen daha sonra tekrar deneyin.",
            "status":  "error",
            "details": str(e),
        }), 500


@app.route("/api/transcribe", methods=["POST"])
def handle_transcribe():
    audio_file = request.files.get("audio")
    if audio_file is None:
        return jsonify({"status": "error", "message": "Ses dosyası bulunamadı."}), 400

    original_name = audio_file.filename or "recording.webm"
    suffix        = Path(original_name).suffix or ".webm"
    tmp_path      = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            audio_file.save(tmp.name)
            tmp_path = tmp.name

        stt    = get_stt()
        result = stt.transcribe_file(tmp_path)
        text   = result.get("text", "").strip()

        return jsonify({"transcript": text, "status": "success"})

    except Exception as e:
        print(f"[STT ERROR] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.route("/api/speak", methods=["POST"])
def handle_speak():
    try:
        data = request.get_json(force=True)
        text = (data.get("text") or "").strip()
    except Exception:
        return jsonify({"status": "error", "message": "Geçersiz istek."}), 400

    if not text:
        return jsonify({"status": "error", "message": "Metin boş."}), 400

    MAX_TTS_CHARS = int(os.getenv("MAX_TTS_CHARS", 2000))
    text = text[:MAX_TTS_CHARS]

    try:
        tts    = get_tts()
        result = tts.synthesize(text)
        audio  = result["audio_bytes"]

        return send_file(
            io.BytesIO(audio),
            mimetype="audio/mpeg",
            as_attachment=False,
            download_name="response.mp3",
        )

    except Exception as e:
        print(f"[TTS ERROR] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


# ============================================================
# 6. Uygulama başlatma
# ============================================================
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)