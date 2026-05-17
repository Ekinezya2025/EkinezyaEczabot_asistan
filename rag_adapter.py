"""Minimal adapter to connect the voice core to the existing RAG chain.

This module contains the canonical RAG chain initialization (moved from main.py).
The chain is initialized lazily when first requested to avoid import-time side-effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
import os
import sys
from dotenv import load_dotenv

# LangChain / Qdrant imports (copied from main.py)
from operator import itemgetter
from langchain_community.embeddings import HuggingFaceEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from langchain_qdrant import QdrantVectorStore
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda


load_dotenv()

COLLECTION_NAME = os.getenv("COLLECTION_NAME", "ilaclar-trmteb-turkish-embedding-model-fine-tuned")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "trmteb/turkish-embedding-model-fine-tuned")


def format_docs_with_metadata(docs):
    formatted_docs = []
    for doc in docs:
        drug_name = doc.metadata.get("İlaç Adı", doc.metadata.get("ilac_adi", doc.metadata.get("drug_name", "Bilinmeyen İlaç")))
        formatted_docs.append(f"İlaç Adı: {drug_name}\nProspektüs Metni: {doc.page_content}")
    return "\n\n---\n\n".join(formatted_docs)


def log_prompt_before_llm(prompt_value):
    print("\n--- LLM'e Gönderilen Nihai Prompt ---")
    if hasattr(prompt_value, 'to_string'):
        prompt_text = prompt_value.to_string()
    else:
        prompt_text = str(prompt_value)
    try:
        print(prompt_text)
    except UnicodeEncodeError:
        out_enc = (sys.stdout.encoding or "utf-8")
        safe_text = prompt_text.encode(out_enc, errors="backslashreplace").decode(out_enc, errors="ignore")
        print(safe_text)
    print("--------------------------------------\n")
    return prompt_value


_chain_initialized = False
_chain_obj: Optional[Any] = None


def get_final_rag_chain():
    """Initialize and return the shared final RAG chain (lazy)."""
    global _chain_initialized, _chain_obj
    if _chain_initialized and _chain_obj is not None:
        return _chain_obj

    print("Embedding modeli, Qdrant retriever ve LLM zinciri hazırlanıyor...")

    qdrant_url = os.getenv("QDRANT_URL")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")

    embd = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        encode_kwargs={'normalize_embeddings': True}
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
    except Exception as e:
        raise RuntimeError(f"Qdrant baglantisi basarisiz. Detay: {e}") from e

    if COLLECTION_NAME not in existing_collections:
        raise RuntimeError(f"Qdrant koleksiyonu bulunamadi: '{COLLECTION_NAME}'. Mevcut koleksiyonlar: {existing_collections}")

    qdrant = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embd,
    )

    retriever = qdrant.as_retriever(search_type="similarity", search_kwargs={"k": 10})

    chat_llm = ChatOpenAI(
        model=os.getenv("CHAT_MODEL", "gpt-4o-mini"),
        temperature=0.0,
        max_tokens=1024,
        timeout=60,
        model_kwargs={
            "top_p": 1.0,
            "frequency_penalty": 0.0,
            "presence_penalty": 0.0,
        },
    )

    system_template = os.getenv("SYSTEM_TEMPLATE", "") or (
        "You are an **AI Medication Information Assistant** whose sole purpose is to answer user questions based **EXCLUSIVELY** on the provided drug leaflet texts (context).\n\n"
        "**STRICT GENERATION RULES:**\n1. **Use Only the Context (CRITICAL):** Do not introduce any external information or knowledge. Operate solely within the boundaries of the provided Context.\n"
        "2. **Handling Missing Data (MANDATORY):** If the answer CANNOT be found within the context, you **MUST** respond with the exact phrase: \"**Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.**\"\n"
        "3. **Mandatory Citation:** In your answer, clearly reference the **Drug Name** (provided in the context) by using **BOLD** formatting.\n4. **Language:** Provide the entire answer strictly in Turkish. Start directly with the answer."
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

    final_chain = (
        {
            "context": itemgetter("question") | retriever | format_docs_with_metadata,
            "question": itemgetter("question"),
        }
        | prompt
        | RunnableLambda(log_prompt_before_llm)
        | chat_llm
        | StrOutputParser()
    )

    print("Retriever ve RAG zinciri başarıyla yüklendi ve hazır. Prompt loglama eklendi.")

    _chain_obj = final_chain
    _chain_initialized = True
    return _chain_obj


@dataclass
class RagAnswerResult:
    answer: str
    raw: Any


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
