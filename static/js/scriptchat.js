let isTtsEnabled = true;
let selectedDrug = null;

document.getElementById("new-drug-btn").addEventListener("click", function() {
    selectedDrug = null;
    const chatBox = document.getElementById("chat-box");
    chatBox.innerHTML += `<div class="message bot-message">Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?</div>`;
    chatBox.scrollTop = chatBox.scrollHeight;
});

document.getElementById("send-btn").addEventListener("click", function() {
    const userInputElement = document.getElementById("user-input");
    const userInput = userInputElement.value.trim();
    if (!userInput) return; 
    
    const chatBox = document.getElementById("chat-box");
    const sendButton = document.getElementById("send-btn");

    // 1. Kullanıcı mesajını ekle
    chatBox.innerHTML += `<div class="message user-message">${userInput}</div>`;
    chatBox.scrollTop = chatBox.scrollHeight;

    if (selectedDrug === null) {
        selectedDrug = userInput;
        userInputElement.value = "";
        chatBox.innerHTML += `<div class="message bot-message">Tamam, ${selectedDrug} hakkında sorularınızı sorun.</div>`;
        chatBox.scrollTop = chatBox.scrollHeight;
        return;
    }

    // Yeni ilaç seçimi için kontrol
    if (userInput.toLowerCase() === "yeni ilaç") {
        selectedDrug = null;
        userInputElement.value = "";
        chatBox.innerHTML += `<div class="message bot-message">Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?</div>`;
        chatBox.scrollTop = chatBox.scrollHeight;
        return;
    }

    const NO_INFO_MESSAGE_TR = "Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.";

    // YENİ: Gösterge HTML'ini tanımla (Dinamik olarak eklenecek)
    const indicatorHTML = `<div id="typing-indicator" class="message bot-message typing-indicator">
                            <div class="typing-dots">
                                <span class="dot"></span>
                                <span class="dot"></span>
                                <span class="dot"></span>
                            </div>
                            <span class="typing-indicator-text">Yazıyor...</span>
                       </div>`;
    
    // 2. GÖSTERGEYİ EKLE ve kilitleri ayarla
    chatBox.innerHTML += indicatorHTML; // Göstergeyi sohbet kutusuna ekle
    sendButton.disabled = true; // Butonu kilitle
    userInputElement.disabled = true; // Inputu kilitle
    userInputElement.value = ""; // Inputu temizle
    chatBox.scrollTop = chatBox.scrollHeight; // Yeni göstergenin görünmesi için kaydır

    // Gösterge elementine DOM üzerinden tekrar eriş (Çünkü innerHTML ile yeniden oluşturuldu)
    const typingIndicator = document.getElementById("typing-indicator"); 

    const query = selectedDrug + " " + userInput;

    fetch("/chat", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({message: query})
    })
    .then(res => res.json())
    .then(data => {
        
        // 3. YÜKLENİYOR İŞLEMLERİNİ BİTİR: Göstergeyi DOM'dan KALDIR
        if (typingIndicator) {
             typingIndicator.remove(); 
        }
        sendButton.disabled = false;
        userInputElement.disabled = false;

        // 4. Bot cevabını ekle
        if (data.status === "success" && data.reply) {
        let botReplyHTML = `<div class="message bot-message">${data.reply}</div>`;
        
        const replyStartsWithNoInfo = data.reply.trim().startsWith(NO_INFO_MESSAGE_TR);

        // YENİ KISIM: Kaynakları kontrol et ve HTML'e ekle
        if (data.sources && data.sources.length > 0 && !replyStartsWithNoInfo) {
            // ... (Tek kaynak atfı mantığı) ...
            const firstSource = data.sources[0];
            const sourceName = firstSource.name || 'Bilinmeyen İlaç Adı';
            const sourceLink = firstSource.link || '#'; 

            let sourcesHTML = '<div class="source-citation">';
            sourcesHTML += 'Kullanılan Kaynak: ';
            
            sourcesHTML += `<a href="${sourceLink}" target="_blank" title="PDF Kaynağı: ${sourceLink}">
                                ${sourceName} (PDF) 
                            </a>`;
            sourcesHTML += '</div>';
            
            botReplyHTML += sourcesHTML;
        }
        
        chatBox.innerHTML += botReplyHTML;
        
        // *** TTS ÖZELLİĞİNİ ÇAĞIRAN KOD PARÇASI ***
        // Cevabın sesli okunmasını sağla
        speak(data.reply); 
        // ***************************************
        
    }else {
         // ... (Hata mesajı ekleme kısmı aynı kalır) ...
    }
        
        chatBox.scrollTop = chatBox.scrollHeight;
    })
    .catch(error => {
        console.error('Fetch hatası:', error);

        // Hata olsa bile göstergeyi kaldır
        const currentIndicator = document.getElementById("typing-indicator");
        if (currentIndicator) {
             currentIndicator.remove();
        }
        sendButton.disabled = false;
        userInputElement.disabled = false;

        chatBox.innerHTML += `<div class="message bot-message error-message">Kritik Hata: Sunucuya ulaşılamadı.</div>`;
        chatBox.scrollTop = chatBox.scrollHeight;
    });
});


// Enter tuşu işleyicisi aynı kalır
document.getElementById("user-input").addEventListener("keypress", function(e) {
    if (e.key === 'Enter' && !document.getElementById("send-btn").disabled) {
        e.preventDefault(); 
        document.getElementById("send-btn").click();
    }
});

// Hamburger menü işleyicisi (Sadece mobil için)

document.addEventListener('DOMContentLoaded', (event) => {
    const menuToggle = document.getElementById('menu-toggle');
    const mainNav = document.getElementById('main-nav');
    
    // Yalnızca mobil ekran boyutunda menü simgesini göster/gizle
    function checkMenuVisibility() {
        if (window.innerWidth <= 768) {
            menuToggle.style.display = 'block';
            mainNav.classList.remove('active'); // Yeni açılışta kapalı olsun
        } else {
            menuToggle.style.display = 'none';
            mainNav.classList.remove('active'); // Büyük ekranda menü her zaman açık
        }
    }
    
    // Tıklama olayı
    if (menuToggle && mainNav) {
        menuToggle.addEventListener('click', () => {
            mainNav.classList.toggle('active'); // 'active' sınıfını ekle/kaldır
        });
    }
    
    // Sayfa yüklendiğinde ve yeniden boyutlandırıldığında kontrol et
    checkMenuVisibility();
    window.addEventListener('resize', checkMenuVisibility);

    // Linke tıklandığında menüyü kapat (Mobil UX için)
    const navLinks = mainNav.querySelectorAll('a');
    navLinks.forEach(link => {
        link.addEventListener('click', () => {
            if (window.innerWidth <= 768) {
                mainNav.classList.remove('active');
            }
        });
    });
});


document.addEventListener('DOMContentLoaded', () => {
    const ttsButton = document.getElementById('tts-toggle-btn');

    if (ttsButton) {
        ttsButton.addEventListener('click', () => {
            isTtsEnabled = !isTtsEnabled; // Durumu tersine çevir
            
            const icon = ttsButton.querySelector('i');
            
            if (isTtsEnabled) {
                // AÇIK duruma geçti: Stilleri güncelle
                ttsButton.classList.remove('off');
                icon.className = 'fas fa-volume-up'; 
                ttsButton.title = 'Sesli Okumayı Kapat';
            } else {
                // KAPALI duruma geçti: Konuşmayı durdur ve stilleri güncelle
                window.speechSynthesis.cancel(); // Anında konuşmayı durdur
                ttsButton.classList.add('off');
                icon.className = 'fas fa-volume-off'; 
                ttsButton.title = 'Sesli Okumayı Aç';
            }
        });
    }
});

const micButton = document.getElementById('mic-btn');
const userInputElement = document.getElementById('user-input');

// Tarayıcının SpeechRecognition desteğini kontrol et
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.continuous = false; // Tek bir ses girdisinden sonra dursun
    recognition.lang = 'tr-TR';     
    recognition.interimResults = false; 

    let isListening = false; // Kayıt durumunu tutan değişken

    micButton.addEventListener('click', () => {
        if (!isListening) {
            // Kaydı Başlat
            recognition.start();
            micButton.classList.add('recording');
            micButton.title = 'Dinleniyor... Konuşmayı Bitir.';
            isListening = true;
        } else {
            // Kaydı Durdur (Manuel Durdurma)
            recognition.stop();
            // Stiller onend event'i temizleyecektir.
        }
    });

    // Ses tanıma başarılı olduğunda
    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        userInputElement.value = transcript; // Metni input alanına yaz
        
        // Ses tanıma tamamlandıktan sonra, otomatik olarak gönder butonunu tetikle
        if (transcript.trim().length > 0) {
            document.getElementById("send-btn").click();
        }
    };

    // Kayıt bittiğinde (konuşma durdurulduğunda veya manuel olarak stop edildiğinde)
    recognition.onend = () => {
        micButton.classList.remove('recording');
        micButton.title = 'Sesli Giriş';
        isListening = false;
    };
    
    recognition.onerror = (event) => {
        console.error('Ses Tanıma Hatası:', event.error);
        micButton.classList.remove('recording');
        micButton.title = 'Hata: Tekrar Deneyin.';
        isListening = false;
        // Hata durumunda konuşmayı da iptal et
        window.speechSynthesis.cancel(); 
        
        // Sesli okuma kapalıysa, ekrana hata mesajı yazdırılabilir
        if (!isTtsEnabled) {
             const chatBox = document.getElementById("chat-box");
             chatBox.innerHTML += `<div class="message bot-message error-message">Sesli giriş sırasında bir hata oluştu. Lütfen tekrar deneyin.</div>`;
             chatBox.scrollTop = chatBox.scrollHeight;
        } else {
            // Sesli okuma açıksa, hatayı sesli bildir
            speak('Sesli giriş sırasında bir hata oluştu. Lütfen tekrar deneyin.');
        }
    };

} else {
    // Tarayıcı desteklemiyorsa butonu gizle
    micButton.style.display = 'none'; 
    console.warn('Tarayıcınız Konuşmayı Metne Çevirme API\'sini desteklemiyor.');
}

// Konuşmayı Başlatan İşlev (Text-to-Speech)
// scriptchat.js dosyasının altındaki Konuşmayı Başlatan İşlev (Text-to-Speech)
function speak(text) {
    // *** KRİTİK KONTROL: TTS kapalıysa konuşmayı başlatma ***
    if (!isTtsEnabled) {
        return;
    }
    
    if (!('speechSynthesis' in window)) {
        console.warn("Tarayıcınız sesli okumayı (Speech Synthesis) desteklemiyor.");
        return;
    }
    
    // Önceki konuşmayı durdur
    window.speechSynthesis.cancel();

    const speech = new SpeechSynthesisUtterance(text);
    
    // Türkçe sesi bulmaya çalış
    speech.lang = 'tr-TR';
    speech.rate = 1.0; 
    speech.pitch = 1.0; 
    
    window.speechSynthesis.speak(speech);
}