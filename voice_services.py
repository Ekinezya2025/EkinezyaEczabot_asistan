from __future__ import annotations

import asyncio
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from operator import itemgetter
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Union

from dotenv import load_dotenv
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient


load_dotenv()

COLLECTION_NAME = os.getenv("COLLECTION_NAME", "ilaclar-trmteb-turkish-embedding-model-fine-tuned")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "trmteb/turkish-embedding-model-fine-tuned")


@dataclass
class NormalizationResult:
    original_text: str
    normalized_text: str
    applied_rules: list[str]


@dataclass
class RagAnswerResult:
    answer: str
    raw: Any


@dataclass
class VoicePipelineResult:
    transcript: str
    normalized_transcript: str
    answer: str
    audio_bytes: bytes
    audio_content_type: str
    audio_file: Optional[str]
    metadata: Dict[str, Any]


class MedicalTranscriptNormalizer:
    """Applies conservative transcript cleanup for medical Q&A."""

    def __init__(self) -> None:
        self._filler_pattern = re.compile(
            r"\b(hm+|umm+|eee+|aaa+|yani|seey|sey|simdi|şimdi|hadi)\b",
            flags=re.IGNORECASE,
        )
        self._medical_map = {
            "ibupurofen": "ibuprofen",
            "parasetamol": "paracetamol",
            "asetaminofen": "parasetamol",
            "propektus": "prospektüs",
            "prospektus": "prospektüs",
            "yan etki ler": "yan etkiler",
        }
        self._unit_map = {
            " mg": " miligram",
            " ml": " mililitre",
            " mcg": " mikrogram",
        }

    def normalize(self, transcript_text: str) -> NormalizationResult:
        original = transcript_text or ""
        text = original.strip()
        applied_rules: list[str] = []

        if not text:
            return NormalizationResult(original, "", applied_rules)

        new_text = self._filler_pattern.sub(" ", text)
        if new_text != text:
            applied_rules.append("remove_fillers")
            text = new_text

        new_text = re.sub(r"\s+", " ", text)
        new_text = re.sub(r"\s+([,.;!?])", r"\1", new_text)
        if new_text != text:
            applied_rules.append("normalize_whitespace")
            text = new_text

        lower_text = text.lower()

        for src, dst in self._medical_map.items():
            if src in lower_text:
                lower_text = lower_text.replace(src, dst)
                applied_rules.append(f"medical_map:{src}->{dst}")

        for src, dst in self._unit_map.items():
            if src in lower_text:
                lower_text = lower_text.replace(src, dst)
                applied_rules.append(f"unit_map:{src.strip()}->{dst.strip()}")

        return NormalizationResult(original, lower_text.strip(), applied_rules)


class WhisperSTT:
    """Converts audio to text using local Whisper models."""

    def __init__(self, model_name: str = "base", language: str = "tr", task: str = "transcribe") -> None:
        try:
            import whisper
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "openai-whisper is not installed. Install it with `pip install openai-whisper` "
                "and make sure FFmpeg is available in PATH."
            ) from exc

        self.language = language
        self.task = task
        self._model = whisper.load_model(model_name)

    def transcribe_file(self, audio_path: Union[str, Path], language: Optional[str] = None) -> Dict[str, Any]:
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("FFmpeg is not installed or not in PATH. Install FFmpeg and restart the server.")

        path = Path(audio_path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")

        result = self._model.transcribe(str(path), language=language or self.language, task=self.task)
        return {
            "text": (result.get("text") or "").strip(),
            "language": result.get("language"),
            "segments": result.get("segments", []),
            "raw": result,
        }

    def transcribe_bytes(self, audio_bytes: bytes, suffix: str = ".webm") -> Dict[str, Any]:
        if not audio_bytes:
            raise ValueError("audio_bytes is empty")

        with tempfile.NamedTemporaryFile(delete=True, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp.flush()
            return self.transcribe_file(tmp.name)


class EdgeTTS:
    """Converts final validated RAG answer text into audio bytes via Edge TTS."""

    def __init__(
        self,
        voice_id: Optional[str] = None,
        rate: Optional[str] = None,
        volume: Optional[str] = None,
        request_timeout_sec: int = 60,
    ) -> None:
        try:
            import edge_tts
        except ModuleNotFoundError as exc:
            raise RuntimeError("edge-tts is not installed. Install it with `pip install edge-tts`.") from exc

        self._edge_tts = edge_tts
        self.voice_id = voice_id or os.getenv("EDGE_TTS_VOICE", "tr-TR-EmelNeural")
        self.rate = rate or os.getenv("EDGE_TTS_RATE", "+0%")
        self.volume = volume or os.getenv("EDGE_TTS_VOLUME", "+0%")
        self.request_timeout_sec = request_timeout_sec

    async def _synthesize_async(self, final_answer_text: str, output_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        text = (final_answer_text or "").strip()
        if not text:
            raise ValueError("TTS input is empty")

        communicate = self._edge_tts.Communicate(
            text=text,
            voice=self.voice_id,
            rate=self.rate,
            volume=self.volume,
        )

        chunks: list[bytes] = []
        async for event in communicate.stream():
            if event.get("type") == "audio":
                chunks.append(event.get("data", b""))

        audio_bytes = b"".join(chunks)
        if not audio_bytes:
            raise RuntimeError("Edge TTS produced empty audio")

        saved_file: Optional[str] = None
        if output_path is not None:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(audio_bytes)
            saved_file = str(path)

        return {
            "audio_bytes": audio_bytes,
            "content_type": "audio/mpeg",
            "saved_file": saved_file,
            "byte_length": len(audio_bytes),
            "provider": "edge-tts",
            "voice_id": self.voice_id,
        }

    def synthesize(self, final_answer_text: str, output_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
        try:
            asyncio.get_running_loop()
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(lambda: asyncio.run(self._synthesize_async(final_answer_text, output_path)))
                return future.result(timeout=self.request_timeout_sec + 30)
        except RuntimeError:
            return asyncio.run(self._synthesize_async(final_answer_text, output_path))


def format_docs_with_metadata(docs: list[Any]) -> str:
    formatted_docs: list[str] = []
    for doc in docs:
        metadata = getattr(doc, "metadata", {}) or {}
        drug_name = metadata.get("İlaç Adı", metadata.get("ilac_adi", metadata.get("drug_name", "Bilinmeyen İlaç")))
        formatted_docs.append(f"İlaç Adı: {drug_name}\nProspektüs Metni: {doc.page_content}")
    return "\n\n---\n\n".join(formatted_docs)


def log_prompt_before_llm(prompt_value: Any) -> Any:
    print("\n--- LLM'e Gönderilen Nihai Prompt ---")
    prompt_text = prompt_value.to_string() if hasattr(prompt_value, "to_string") else str(prompt_value)
    try:
        print(prompt_text)
    except (UnicodeEncodeError, OSError):
        try:
            out_enc = sys.stdout.encoding or "utf-8"
            safe_text = prompt_text.encode(out_enc, errors="backslashreplace").decode(out_enc, errors="ignore")
            print(safe_text)
        except Exception:
            print("[Prompt metni gosterilemiyor]")
    print("--------------------------------------\n")
    return prompt_value


_chain_initialized = False
_chain_obj: Optional[Any] = None


def get_final_rag_chain() -> Any:
    """Initialize and return the OpenAI-backed RAG chain from environment variables."""
    global _chain_initialized, _chain_obj
    if _chain_initialized and _chain_obj is not None:
        return _chain_obj

    print("Voice RAG bileşenleri yükleniyor... Bu biraz zaman alabilir...", flush=True)

    qdrant_url = os.getenv("QDRANT_URL")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")
    print(f"Qdrant URL: {qdrant_url}", flush=True)
    print(f"Qdrant collection: {COLLECTION_NAME}", flush=True)
    print(f"Embedding model: {EMBEDDING_MODEL}", flush=True)

    if not qdrant_url:
        raise RuntimeError("QDRANT_URL is missing in .env")
    if not qdrant_api_key:
        raise RuntimeError("QDRANT_API_KEY is missing in .env")
    embd = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        encode_kwargs={"normalize_embeddings": True},
    )

    client = QdrantClient(
        url=qdrant_url,
        api_key=qdrant_api_key,
        timeout=15,
        check_compatibility=False,
    )

    try:
        collections_response = client.get_collections()
        existing_collections = [c.name for c in collections_response.collections]
    except Exception as exc:
        raise RuntimeError(f"Qdrant bağlantısı başarısız. Detay: {exc}") from exc

    if COLLECTION_NAME not in existing_collections:
        raise RuntimeError(f"Qdrant koleksiyonu bulunamadı: '{COLLECTION_NAME}'. Mevcut koleksiyonlar: {existing_collections}")

    qdrant = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embd,
    )
    retriever = qdrant.as_retriever(search_type="similarity", search_kwargs={"k": int(os.getenv("RETRIEVER_K", "10"))})

    chat_llm = ChatOpenAI(
        model=os.getenv("CHAT_MODEL", "gpt-4o-mini"),
        temperature=0.0,
        max_tokens=int(os.getenv("CHAT_MAX_TOKENS", "1024")),
        timeout=60,
        model_kwargs={
            "top_p": 1.0,
            "frequency_penalty": 0.0,
            "presence_penalty": 0.0,
        },
    )

    system_template = os.getenv("SYSTEM_TEMPLATE", "") or (
        "You are an **AI Medication Information Assistant** whose sole purpose is to answer user questions based "
        "**EXCLUSIVELY** on the provided drug leaflet texts (context).\n\n"
        "**STRICT GENERATION RULES:**\n"
        "1. **Use Only the Context (CRITICAL):** Do not introduce any external information or knowledge. Operate solely within the boundaries of the provided Context.\n"
        "2. **Handling Missing Data (MANDATORY):** If the answer CANNOT be found within the context, you **MUST** respond with the exact phrase: "
        "\"**Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.**\"\n"
        "3. **Mandatory Citation:** In your answer, clearly reference the **Drug Name** (provided in the context) by using **BOLD** formatting.\n"
        "4. **Language:** Provide the entire answer strictly in Turkish. Start directly with the answer."
    )

    user_template = """
**Context (Drug Leaflet Texts):**
{context}

**Question (Query):**
{question}
"""

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_template),
        ("human", user_template),
    ])

    _chain_obj = (
        {
            "context": itemgetter("question") | retriever | format_docs_with_metadata,
            "question": itemgetter("question"),
        }
        | prompt
        | RunnableLambda(log_prompt_before_llm)
        | chat_llm
        | StrOutputParser()
    )
    print("Voice RAG zinciri başarıyla yüklendi ve hazır.", flush=True)
    _chain_initialized = True
    print("Retriever ve RAG zinciri basariyla yuklendi ve hazir. Prompt loglama eklendi.", flush=True)
    return _chain_obj


class RagAdapter:
    """Wraps an existing LangChain chain or ask function without changing it."""

    def __init__(
        self,
        ask_rag_fn: Optional[Callable[[str], str]] = None,
        rag_chain: Optional[Any] = None,
        chain_input_key: str = "question",
        chain_answer_key: str = "answer",
    ) -> None:
        self.chain_input_key = chain_input_key
        self.chain_answer_key = chain_answer_key

        if ask_rag_fn is None and rag_chain is None:
            rag_chain = get_final_rag_chain()
            self.chain_input_key = "question"

        self._ask_rag_fn = ask_rag_fn
        self._rag_chain = rag_chain

    def ask(self, transcript_text: str, chat_history: Optional[Any] = None) -> RagAnswerResult:
        """Send normalized transcript text into the existing RAG entrypoint."""
        question = (transcript_text or "").strip()
        if not question:
            raise ValueError("Transcript text is empty and cannot be sent to RAG")

        if self._ask_rag_fn is not None:
            answer = self._ask_rag_fn(question)
            if not isinstance(answer, str):
                raise TypeError("ask_rag_fn must return a string answer")
            return RagAnswerResult(answer=answer.strip(), raw=answer)

        if self._rag_chain is None:
            raise RuntimeError("No RAG function or chain configured")

        payload: Dict[str, Any] = {self.chain_input_key: question}
        if chat_history is not None:
            payload["chat_history"] = chat_history

        raw = self._rag_chain.invoke(payload)

        if isinstance(raw, str):
            answer = raw.strip()
        elif isinstance(raw, dict):
            answer = str(raw.get(self.chain_answer_key, "")).strip()
        else:
            answer = str(raw).strip()

        if not answer:
            raise ValueError("RAG returned an empty answer")

        return RagAnswerResult(answer=answer, raw=raw)


class MedicalVoicePipeline:
    """Audio -> STT -> normalization -> OpenAI RAG -> final answer -> EdgeTTS."""

    def __init__(
        self,
        stt: Optional[WhisperSTT] = None,
        normalizer: Optional[MedicalTranscriptNormalizer] = None,
        rag_adapter: Optional[RagAdapter] = None,
        tts: Optional[EdgeTTS] = None,
    ) -> None:
        self.stt = stt or WhisperSTT(model_name=os.getenv("WHISPER_MODEL", "base"))
        self.normalizer = normalizer or MedicalTranscriptNormalizer()
        self.rag_adapter = rag_adapter or RagAdapter()
        self.tts = tts or EdgeTTS()

    def run_from_audio_file(
        self,
        audio_path: Union[str, Path],
        *,
        chat_history: Optional[Any] = None,
        save_audio_path: Optional[Union[str, Path]] = None,
        prefix_text: str = "",
    ) -> VoicePipelineResult:
        stt_result = self.stt.transcribe_file(audio_path)
        transcript = (stt_result.get("text") or "").strip()
        if not transcript:
            raise ValueError("Whisper produced an empty transcript")

        normalization = self.normalizer.normalize(transcript)
        normalized_transcript = normalization.normalized_text
        if not normalized_transcript:
            raise ValueError("Normalized transcript is empty")

        rag_question = f"{prefix_text} {normalized_transcript}".strip()
        rag_result = self.rag_adapter.ask(transcript_text=rag_question, chat_history=chat_history)
        final_answer = rag_result.answer.strip()
        if not final_answer:
            raise ValueError("RAG returned an empty final answer")

        tts_result = self.tts.synthesize(final_answer_text=final_answer, output_path=save_audio_path)

        return VoicePipelineResult(
            transcript=transcript,
            normalized_transcript=normalized_transcript,
            answer=final_answer,
            audio_bytes=tts_result["audio_bytes"],
            audio_content_type=tts_result["content_type"],
            audio_file=tts_result.get("saved_file"),
            metadata={
                "stt_language": stt_result.get("language"),
                "normalizer_rules": normalization.applied_rules,
                "rag_raw": rag_result.raw,
                "tts_byte_length": tts_result.get("byte_length", 0),
            },
        )


_normalizer: Optional[MedicalTranscriptNormalizer] = None
_rag_adapter: Optional[RagAdapter] = None
_tts: Optional[EdgeTTS] = None
_pipeline: Optional[MedicalVoicePipeline] = None


def get_normalizer() -> MedicalTranscriptNormalizer:
    global _normalizer
    if _normalizer is None:
        _normalizer = MedicalTranscriptNormalizer()
    return _normalizer


def get_rag_adapter() -> RagAdapter:
    global _rag_adapter
    if _rag_adapter is None:
        _rag_adapter = RagAdapter()
    return _rag_adapter


def get_tts() -> EdgeTTS:
    global _tts
    if _tts is None:
        _tts = EdgeTTS()
    return _tts


def get_voice_pipeline() -> MedicalVoicePipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = MedicalVoicePipeline()
    return _pipeline
