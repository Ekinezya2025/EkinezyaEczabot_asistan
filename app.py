import os
from flask import Flask, render_template, request, jsonify
from typing import Dict, Any, List

# --- RAG Kütüphane İçe Aktarmaları ---
# Sorunu çözmek için güncellenen import:
from langchain_core.documents import Document 
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_qdrant import Qdrant
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from operator import itemgetter
from langchain_core.runnables import RunnablePassthrough
from langchain_core.runnables import RunnableLambda

# --- 2. RAG Konfigürasyon ve Başlatma ---

# Hugging Face Erişim Token'ı (Bu tokenı güvenceye almayı unutmayın!)
os.environ['HF_TOKEN'] = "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"

url = "https://f6bc7850-05ce-497b-9ce0-c615c24de87c.us-east-1-1.aws.cloud.qdrant.io:6333" 
api_key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIn0.-6N2BjNy5qnT_xh78l_ZNJNyFlSe-N0BUu3hD3ZlA3M"
COLLECTION_NAME = "ilaclar_intfloat_multilingual-e5-large"
EMBEDDING_MODEL = "intfloat/multilingual-e5-large"
LLM_REPO_ID = "Qwen/Qwen2.5-7B-Instruct"

print("RAG bileşenleri yükleniyor... Bu biraz zaman alabilir...")

# --- RAG Başlatma İşlevi ---

def initialize_rag_pipeline():
    # Embedding Modeli
    embd = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    
    # Qdrant Retriever
    qdrant = Qdrant.from_existing_collection(
        embedding=embd,
        url=url,
        api_key=api_key,
        collection_name=COLLECTION_NAME,
        timeout=15  
    )
    retriever = qdrant.as_retriever(
        search_type="similarity",    
        search_kwargs={"k": 3}        
    )
    
    # LLM
    llm = HuggingFaceEndpoint(
        repo_id=LLM_REPO_ID,  
        task="text-generation",
        max_new_tokens=256,
        do_sample=False,
        repetition_penalty=1.03,
        return_full_text=False,
        stop_sequences=["</s>", "<|eot_id|>", "<|assistant|>", "<|user|>"],
        timeout=60
    )
    chat_llm = ChatHuggingFace(llm=llm)

    # Prompt Şablonu (Karşılama mesajı tekrarını önlemek için temizlendi)
    RAG_PROMPT_TEMPLATE = """
You are an **AI Medication Information Assistant** whose sole purpose is to answer user questions based **EXCLUSIVELY** on the provided drug leaflet texts (context).

**STRICT GENERATION RULES:**
1. **Use Only the Context (CRITICAL):** Do not introduce any external information or knowledge. You must operate solely within the boundaries of the provided Context.
2. **Handling Missing Data (MANDATORY):** If the answer to the user's question CANNOT be found within the provided Context (meaning zero or insufficient information for the requested drug/topic exists), you **MUST** respond with the exact Turkish phrase: "**Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.**"
3. **Mandatory Citation:** In your answer, clearly reference the **Drug Name** (from the metadata, if available in the context) by using **BOLD** formatting.
4. **Crucial Safety Warning:** Conclude your response with a mandatory section titled **"ÖNEMLİ TIBBİ UYARI"** (IMPORTANT MEDICAL DISCLAIMER) that emphasizes that the exact dosage and suitability must be determined solely by a physician.
5. **Start Direct:** The answer must begin with a direct and concise response to the user's question (or the missing data message).

**Context (Drug Leaflet Texts):**
{context}

**Question (Query):**
{question}

**Answer (Turkish):
"""
    prompt = ChatPromptTemplate.from_template(RAG_PROMPT_TEMPLATE)

    def log_prompt_before_llm(prompt_value):
        # Console loglama için (Debug amaçlı)
        return prompt_value 

    # 1. SADECE CEVAP ÜRETEN ZİNCİR
    generation_chain = (
        {
            "context": itemgetter("question") | retriever, 
            "question": itemgetter("question")
        }
        | prompt
        | RunnableLambda(log_prompt_before_llm)
        | chat_llm 
        | StrOutputParser()
    )

    # 2. KAYNAKLARI DÖNDÜREN NİHAİ ZİNCİR
    # LCEL ile hem cevabı hem de kaynak dokümanları döndürüyoruz.
    final_rag_chain_with_sources = RunnablePassthrough.assign(
        context=itemgetter("question") | retriever, # Kaynak dokümanları (Document objesi listesi) döndürür
        answer=generation_chain                    # LLM'den gelen cevap metnini döndürür
    )
    
    return final_rag_chain_with_sources

# Global olarak RAG zincirini başlat
final_rag_chain_with_sources = None
try:
    final_rag_chain_with_sources = initialize_rag_pipeline()
    print("RAG zinciri (kaynaklar dahil) başarıyla yüklendi ve hazır.")
except Exception as e:
    print(f"RAG Zinciri Başlatılırken KRİTİK HATA: {e}")

# --- Yeni get_rag_response fonksiyonu, Kaynakları da döndürür ---

def get_rag_response(query: str) -> Dict[str, Any]:
    """Kullanıcı sorgusunu alır ve RAG pipeline'ından cevap ve kaynakları döndürür."""
    if final_rag_chain_with_sources is None:
        raise Exception("RAG sistemi başlatılamadı.")
    
    normalized_query = query.capitalize()

    # Kaynakları da içeren zinciri çağır
    result = final_rag_chain_with_sources.invoke({"question": normalized_query})
    
    rag_answer = result.get('answer', '')
    raw_context_docs = result.get('context', []) # Geri dönen raw Document objeleri
    
    # Kaynakları temizle ve sadece benzersiz İlaç Adlarını al
    processed_sources = []
    unique_drugs = set()
    
    for doc in raw_context_docs:
        metadata = doc.metadata
        drug_name = metadata.get('İlaç Adı')
        pdf_link = metadata.get('PDF Linki')
        
        # Aynı ilaç adını sadece bir kez ekle (Benzersizleştirme)
        if drug_name and drug_name not in unique_drugs and pdf_link:
            processed_sources.append({
                "name": drug_name,
                "link": pdf_link
            })
            unique_drugs.add(drug_name)

    return {
        "reply": rag_answer,
        "sources": processed_sources
    }

# -----------------------------------
# Flask Uygulaması
app = Flask(__name__)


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

    print(f"Sorgu alınıyor: {user_query}")

    # 2. RAG mantığını çağır
    try:
        # get_rag_response artık {'reply': '...', 'sources': [...]} döndürüyor
        result = get_rag_response(user_query)
        
        # 3. Yanıtı JSON formatında ön yüze döndür
        return jsonify({
            "query": user_query,
            "reply": result['reply'],       # Cevap metni
            "sources": result['sources'],   # Kaynaklar listesi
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

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)