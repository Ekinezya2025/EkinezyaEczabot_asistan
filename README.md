# 🌿 Ekinezya Eczane Chatbot: Retrieval-Augmented Generation (RAG) Asistanı

Bu proje, kullanıcılardan gelen medikal soruları yanıtlamak üzere tasarlanmış, Flask tabanlı modern bir chatbot uygulamasıdır. Geleneksel Büyük Dil Modeli (LLM) yaklaşımlarından farklı olarak, projenin temelinde **Retrieval-Augmented Generation (RAG)** mimarisi bulunur. Bu mimari, modelin yanıtlarını önceden hazırlanmış, güvenilir ilaç broşürü metinlerine dayandırmasını sağlayarak halüsinasyon riskini en aza indirir.

## ✨ Temel Özellikler

* **RAG Mimarisi:** Yanıtlar, LLM'in genel bilgisinden ziyade, Qdrant'ta vektörleştirilmiş spesifik ilaç prospektüslerine dayanır.
* **Tamamen Büyük Harf Normalizasyonu:** Arama tutarlılığını sağlamak için tüm sorgular zorla büyük harfe çevrilir (`UPPER CASE`), bu da "Parol" ve "parolu" gibi çekim hatalarını giderir.
* **Kullanıcı Deneyimi (UX):** Sesli okuma (TTS) toggle butonu ve mobil uyumlu (responsive) hamburger menüye sahiptir.
* **Kaynak Atfı:** Cevabın hemen altında, bilginin alındığı ilacın adı ve orijinal PDF linki gösterilir.

## 🛠️ Kullanılan Teknolojiler

**Arka Plan (RAG & API):**

* **Python:** Flask (Web Çatısı ve Frontend Sunumu)
* **Vektör Veritabanı:** Qdrant (Hız ve Ölçeklenebilirlik için bulut tabanlı vektör deposu)
* **Orkestrasyon:** LangChain (RAG pipeline'ını yönetir)
* **Embedding Modeli:** `intfloat/multilingual-e5-large` (Çok dilli metinleri vektörleştirme)
* **Büyük Dil Modeli (LLM):** `Qwen/Qwen2.5-7B-Instruct` (Hugging Face Endpoint üzerinden)

**Ön Yüz (Frontend):**

* **HTML5 / CSS3 (Poppins Font)**
* **JavaScript:** Dinamik RAG sorguları, sesli okuma (TTS) ve sesli giriş (STT) kontrolü.

## ⚙️ Kurulum ve Çalıştırma Talimatları

Bu projeyi yerel bilgisayarınızda çalıştırmak için aşağıdaki adımları izleyin.

### 1. Projeyi Klonlama

```bash
git clone [GitHub Repo URL'niz]
cd [proje-klasör-adı]
python -m venv venv
```


### 2. Sanal ortamı etkinleştirme
Windows:
```bash
.\venv\Scripts\activate
```
macOS/Linux:
```bash
source venv/bin/activate
```



### 3. Projeyi KlonlamaGerekli kütüphaneleri yükleme
```bash
pip install -r requirements.txt
```
