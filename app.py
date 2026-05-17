import shutil
import traceback
import sys
from pathlib import Path
from uuid import uuid4
from flask import Flask, render_template, request, jsonify, send_file

# Windows stdout encoding fix – prevents [Errno 22] when printing Turkish chars
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# -----------------------------------
# Flask Uygulaması
app = Flask(__name__)


def ask_rag(question: str) -> str:
    from voice_services import get_rag_adapter

    return get_rag_adapter().ask(transcript_text=question).answer.strip()


# --- Sayfa Yönlendirmeleri (Rendering HTML) ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/chat')
def chat():
    return render_template('chat.html')

# --- RAG API Uç Noktası ---

@app.route('/chat', methods=['POST'])
def handle_chat_query():
    # 1. Gelen JSON verisini kontrol et
    try:
        data = request.get_json()
        user_query = data.get('message', '').strip()

        if not user_query:
            return jsonify({"reply": "Lütfen bir mesaj yazın.", "status": "error"}), 400
    except Exception:
        return jsonify({"reply": "Geçersiz istek formatı.", "status": "error"}), 400

    print(f"POST /chat isteği alındı: {user_query}", flush=True)

    try:
        answer = ask_rag(user_query)
        
        return jsonify({
            "query": user_query,
            "reply": answer,
            "answer": answer,
            "sources": [],
            "status": "success"
        })
    except Exception as e:
        # Hata yönetimi
        print(f"RAG Zinciri Çağrısında Hata: {e}")
        return jsonify({
            "reply": "RAG sistemi yanıt üretirken kritik bir hata oluştu. Lütfen daha sonra tekrar deneyin.", 
            "status": "error",
            "details": str(e)
        }), 500

# --- Ses API Uç Noktaları ---

VOICE_RUNTIME_DIR = Path(__file__).resolve().parent / "static" / "voice_runtime"
VOICE_INPUT_DIR = VOICE_RUNTIME_DIR / "inputs"
VOICE_OUTPUT_DIR = VOICE_RUNTIME_DIR / "outputs"
VOICE_INPUT_DIR.mkdir(parents=True, exist_ok=True)
VOICE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def synthesize_answer_audio(answer_text: str, request_id: str) -> tuple[str | None, str | None]:
    from voice_services import get_tts

    output_path = VOICE_OUTPUT_DIR / f"{request_id}.mp3"
    try:
        get_tts().synthesize(answer_text, output_path)
        return f"/api/audio/{request_id}.mp3", None
    except Exception as exc:
        tb = traceback.format_exc()
        print(f"[TTS HATA] {exc}\nTraceback:\n{tb}", flush=True)
        return None, str(exc)


@app.route('/api/text-chat', methods=['POST'])
def handle_text_chat_with_voice():
    try:
        from voice_services import get_normalizer

        print("POST /api/text-chat istegi alindi.", flush=True)
        data = request.get_json() or {}
        question = (data.get('question') or '').strip()
        if not question:
            return jsonify({"reply": "Lütfen bir mesaj yazın.", "status": "error"}), 400

        normalization = get_normalizer().normalize(question)
        normalized = normalization.normalized_text.strip()
        if not normalized:
            raise ValueError("Normalized text is empty")

        answer = ask_rag(normalized)
        if not answer:
            raise ValueError("RAG returned an empty answer")

        request_id = uuid4().hex
        audio_url, tts_error = synthesize_answer_audio(answer, request_id)

        return jsonify({
            "request_id": request_id,
            "transcript": question,
            "normalized_transcript": normalized,
            "answer": answer,
            "reply": answer,
            "sources": [],
            "audio_url": audio_url,
            "tts_error": tts_error,
            "status": "success"
        })
    except Exception as e:
        print(f"Metin + Ses Pipeline Hatası: {e}")
        return jsonify({
            "reply": "Sesli yanıt üretilirken bir hata oluştu.",
            "status": "error",
            "details": str(e)
        }), 500


@app.route('/api/voice-chat', methods=['POST'])
def handle_voice_chat():
    from voice_services import get_voice_pipeline

    print("POST /api/voice-chat isteği alındı.", flush=True)
    audio = request.files.get('audio')
    if audio is None:
        return jsonify({"reply": "Ses dosyası bulunamadı.", "status": "error"}), 400

    content_type = (audio.content_type or "").lower()
    if content_type and "audio" not in content_type:
        return jsonify({"reply": "Yüklenen dosya ses dosyası olmalıdır.", "status": "error"}), 400

    request_id = uuid4().hex
    suffix = Path(audio.filename or "input.webm").suffix or ".webm"
    input_path = VOICE_INPUT_DIR / f"{request_id}{suffix}"
    output_path = VOICE_OUTPUT_DIR / f"{request_id}.mp3"

    try:
        with input_path.open("wb") as target:
            shutil.copyfileobj(audio.stream, target)

        pipeline = get_voice_pipeline()
        stt_result = pipeline.stt.transcribe_file(input_path)
        transcript = (stt_result.get("text") or "").strip()
        if not transcript:
            raise ValueError("Whisper produced an empty transcript")

        normalization = pipeline.normalizer.normalize(transcript)
        normalized_transcript = normalization.normalized_text.strip()
        if not normalized_transcript:
            raise ValueError("Normalized transcript is empty")

        selected_drug = (request.form.get("selected_drug") or "").strip()
        rag_question = f"{selected_drug} {normalized_transcript}".strip()
        rag_result = pipeline.rag_adapter.ask(transcript_text=rag_question)
        answer = rag_result.answer.strip()
        if not answer:
            raise ValueError("RAG returned an empty answer")

        audio_url = None
        tts_error = None
        try:
            pipeline.tts.synthesize(final_answer_text=answer, output_path=output_path)
            audio_url = f"/api/audio/{request_id}.mp3"
        except Exception as exc:
            tts_error = str(exc)
            print(f"TTS Hatası: {exc}", flush=True)

        return jsonify({
            "request_id": request_id,
            "transcript": transcript,
            "normalized_transcript": normalized_transcript,
            "answer": answer,
            "reply": answer,
            "sources": [],
            "audio_url": audio_url,
            "tts_error": tts_error,
            "status": "success"
        })
    except Exception as e:
        print(f"Ses Pipeline Hatası: {e}")
        return jsonify({
            "reply": "Ses işlenirken bir hata oluştu.",
            "status": "error",
            "details": str(e)
        }), 500


@app.route('/api/audio/<file_name>')
def get_voice_audio(file_name: str):
    safe_name = Path(file_name).name
    file_path = VOICE_OUTPUT_DIR / safe_name
    if not file_path.exists():
        return jsonify({"reply": "Ses dosyası bulunamadı.", "status": "error"}), 404
    return send_file(file_path, mimetype="audio/mpeg", as_attachment=False, download_name=safe_name)


if __name__ == '__main__':
    print("Flask sunucusu başlatılıyor: http://127.0.0.1:5000", flush=True)
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)
