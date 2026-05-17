(function () {
    const { h, Icon, Navbar } = window.EczabotReact;
    const { useEffect, useRef, useState } = React;
    const root = ReactDOM.createRoot(document.getElementById("root"));
    const noInfoMessage = "Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.";

    function speakWithBrowser(text, isEnabled) {
        if (!isEnabled || !("speechSynthesis" in window)) {
            return;
        }

        window.speechSynthesis.cancel();
        const speech = new SpeechSynthesisUtterance(text);
        speech.lang = "tr-TR";
        speech.rate = 1.0;
        speech.pitch = 1.0;
        window.speechSynthesis.speak(speech);
    }

    function playAnswerAudio(audioUrl, fallbackText, isEnabled) {
        if (!isEnabled) {
            return;
        }

        if (audioUrl) {
            const audio = new Audio(`${audioUrl}?t=${Date.now()}`);
            audio.play().catch(() => speakWithBrowser(fallbackText, isEnabled));
            return;
        }

        speakWithBrowser(fallbackText, isEnabled);
    }

    function TypingIndicator() {
        return h("div", { className: "message bot-message typing-indicator" },
            h("div", { className: "typing-dots" },
                h("span", { className: "dot" }),
                h("span", { className: "dot" }),
                h("span", { className: "dot" })
            ),
            h("span", { className: "typing-indicator-text" }, "Yazıyor...")
        );
    }

    function Message({ message }) {
        const className = `message ${message.sender === "user" ? "user-message" : "bot-message"}${message.error ? " error-message" : ""}`;

        return h(React.Fragment, null,
            h("div", { className }, message.text),
            message.source && h("div", { className: "source-citation" },
                "Kullanılan Kaynak: ",
                h("a", {
                    href: message.source.link || "#",
                    target: "_blank",
                    rel: "noreferrer",
                    title: `PDF Kaynağı: ${message.source.link || "#"}`
                }, `${message.source.name || "Bilinmeyen İlaç Adı"} (PDF)`)
            )
        );
    }

    function ChatPage() {
        const [messages, setMessages] = useState([
            { id: 1, sender: "bot", text: "Merhaba! Hangi ilaç hakkında bilgi almak istiyorsunuz?" }
        ]);
        const [input, setInput] = useState("");
        const [selectedDrug, setSelectedDrug] = useState(null);
        const [isLoading, setIsLoading] = useState(false);
        const [isTtsEnabled, setIsTtsEnabled] = useState(true);
        const [isListening, setIsListening] = useState(false);
        const [voiceSupported, setVoiceSupported] = useState(false);
        const [voiceMode, setVoiceMode] = useState("none");
        const chatBoxRef = useRef(null);
        const recognitionRef = useRef(null);
        const mediaRecorderRef = useRef(null);
        const mediaStreamRef = useRef(null);
        const mediaChunksRef = useRef([]);
        const sendMessageRef = useRef(null);
        const nextId = useRef(2);

        function addMessage(message) {
            setMessages((current) => [...current, { id: nextId.current++, ...message }]);
        }

        useEffect(() => {
            if (chatBoxRef.current) {
                chatBoxRef.current.scrollTop = chatBoxRef.current.scrollHeight;
            }
        }, [messages, isLoading]);

        function renderBotPayload(data) {
            const answer = data.answer || data.reply || "Yanıt alınamadı.";
            const firstSource = data.sources && data.sources.length > 0 ? data.sources[0] : null;
            const shouldShowSource = firstSource && !answer.trim().startsWith(noInfoMessage);

            addMessage({
                sender: "bot",
                text: answer,
                source: shouldShowSource ? firstSource : null
            });
            playAnswerAudio(data.audio_url, answer, isTtsEnabled);
        }

        function sendMessage(rawValue) {
            const userInput = (rawValue || input).trim();
            if (!userInput || isLoading) {
                return;
            }

            addMessage({ sender: "user", text: userInput });
            setInput("");

            if (selectedDrug === null) {
                setSelectedDrug(userInput);
                const prompt = `Tamam, ${userInput} hakkında sorularınızı sorun.`;
                addMessage({ sender: "bot", text: prompt });
                speakWithBrowser(prompt, isTtsEnabled);
                return;
            }

            if (userInput.toLocaleLowerCase("tr-TR") === "yeni ilaç") {
                setSelectedDrug(null);
                const prompt = "Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?";
                addMessage({ sender: "bot", text: prompt });
                speakWithBrowser(prompt, isTtsEnabled);
                return;
            }

            setIsLoading(true);
            fetch("/api/text-chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question: `${selectedDrug} ${userInput}` })
            })
                .then((response) => response.json())
                .then((data) => {
                    if (data.status === "success" && (data.answer || data.reply)) {
                        renderBotPayload(data);
                        return;
                    }

                    addMessage({ sender: "bot", text: data.reply || "Yanıt alınamadı.", error: true });
                })
                .catch(() => {
                    addMessage({ sender: "bot", text: "Kritik Hata: Sunucuya ulaşılamadı.", error: true });
                })
                .finally(() => setIsLoading(false));
        }

        sendMessageRef.current = sendMessage;

        useEffect(() => {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

            if (SpeechRecognition) {
                const recognition = new SpeechRecognition();
                recognition.continuous = false;
                recognition.lang = "tr-TR";
                recognition.interimResults = false;
                recognition.onresult = (event) => {
                    const transcript = event.results[0][0].transcript;
                    if (transcript.trim() && sendMessageRef.current) {
                        sendMessageRef.current(transcript);
                    }
                };
                recognition.onend = () => setIsListening(false);
                recognition.onerror = () => {
                    setIsListening(false);
                    window.speechSynthesis.cancel();
                    addMessage({ sender: "bot", text: "Sesli giriş sırasında bir hata oluştu. Lütfen tekrar deneyin.", error: true });
                };

                recognitionRef.current = recognition;
                setVoiceMode("speech-recognition");
                setVoiceSupported(true);
                return () => {
                    recognition.onresult = null;
                    recognition.onend = null;
                    recognition.onerror = null;
                };
            }

            if (navigator.mediaDevices && window.MediaRecorder) {
                setVoiceMode("media-recorder");
                setVoiceSupported(true);
            }

            return undefined;
        }, []);

        async function uploadRecordedAudio(blob) {
            if (!blob || blob.size === 0) {
                addMessage({ sender: "bot", text: "Ses kaydı boş görünüyor. Lütfen tekrar deneyin.", error: true });
                return;
            }

            setIsLoading(true);
            const formData = new FormData();
            formData.append("audio", new File([blob], "input.webm", { type: blob.type || "audio/webm" }));
            if (selectedDrug) {
                formData.append("selected_drug", selectedDrug);
            }

            try {
                const response = await fetch("/api/voice-chat", {
                    method: "POST",
                    body: formData
                });
                const data = await response.json();

                if (data.status === "success") {
                    if (data.transcript) {
                        addMessage({ sender: "user", text: data.transcript });
                    }
                    renderBotPayload(data);
                } else {
                    addMessage({ sender: "bot", text: data.reply || "Ses işlenemedi.", error: true });
                }
            } catch (error) {
                addMessage({ sender: "bot", text: "Ses sunucuya gönderilemedi.", error: true });
            } finally {
                setIsLoading(false);
            }
        }

        async function startMediaRecording() {
            try {
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                const candidates = [
                    "audio/webm;codecs=opus",
                    "audio/webm",
                    "audio/ogg;codecs=opus",
                    "audio/ogg",
                    "audio/mp4"
                ];
                const mimeType = candidates.find((candidate) => MediaRecorder.isTypeSupported(candidate)) || "";
                const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);

                mediaChunksRef.current = [];
                recorder.ondataavailable = (event) => {
                    if (event.data && event.data.size > 0) {
                        mediaChunksRef.current.push(event.data);
                    }
                };
                recorder.onstop = () => {
                    const blobType = mimeType || mediaChunksRef.current[0]?.type || "audio/webm";
                    const blob = new Blob(mediaChunksRef.current, { type: blobType });
                    stream.getTracks().forEach((track) => track.stop());
                    mediaStreamRef.current = null;
                    mediaRecorderRef.current = null;
                    setIsListening(false);
                    uploadRecordedAudio(blob);
                };

                mediaStreamRef.current = stream;
                mediaRecorderRef.current = recorder;
                recorder.start();
                setIsListening(true);
            } catch (error) {
                setIsListening(false);
                addMessage({ sender: "bot", text: "Mikrofon başlatılamadı. Tarayıcı izinlerini kontrol edin.", error: true });
            }
        }

        function stopMediaRecording() {
            if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
                mediaRecorderRef.current.stop();
            }
        }

        function resetDrug() {
            setSelectedDrug(null);
            const prompt = "Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?";
            addMessage({ sender: "bot", text: prompt });
            speakWithBrowser(prompt, isTtsEnabled);
        }

        function toggleTts() {
            setIsTtsEnabled((enabled) => {
                if (enabled) {
                    window.speechSynthesis.cancel();
                }
                return !enabled;
            });
        }

        function toggleMic() {
            if (isLoading || !voiceSupported) {
                return;
            }

            if (voiceMode === "speech-recognition" && recognitionRef.current) {
                if (isListening) {
                    recognitionRef.current.stop();
                    return;
                }

                recognitionRef.current.start();
                setIsListening(true);
                return;
            }

            if (voiceMode === "media-recorder") {
                if (isListening) {
                    stopMediaRecording();
                    return;
                }

                startMediaRecording();
            }
        }

        return h(React.Fragment, null,
            h(Navbar),
            h("main", { className: "chat-page" },
                h("section", { className: "chat-shell" },
                    h("aside", { className: "chat-sidebar" },
                        h("span", { className: "eyebrow" }, "Eczabot"),
                        h("h1", null, "İlaç hakkında sorun."),
                        h("p", null, "Önce ilaç adını yazın, sonra o ilaca özel merak ettiğiniz konuyu sorun."),
                        h("div", { className: "drug-status" },
                            h("span", null, "Seçili ilaç"),
                            h("strong", null, selectedDrug || "Henüz seçilmedi")
                        ),
                        h("button", {
                            className: "reset-button",
                            type: "button",
                            onClick: resetDrug
                        }, Icon("fa-refresh"), "Yeni ilaç seç")
                    ),
                    h("section", { className: "chat-container" },
                        h("div", { className: "chat-toolbar" },
                            h("div", null,
                                h("strong", null, "Sohbet"),
                                h("span", null, isLoading ? "Yanıt hazırlanıyor" : "Hazır")
                            ),
                            h("div", { className: "toolbar-actions" },
                                h("button", {
                                    id: "tts-toggle-btn",
                                    className: `icon-button${isTtsEnabled ? "" : " off"}`,
                                    title: isTtsEnabled ? "Sesli okumayı kapat" : "Sesli okumayı aç",
                                    type: "button",
                                    onClick: toggleTts
                                }, Icon(isTtsEnabled ? "fa-volume-up" : "fa-volume-off")),
                                voiceSupported && h("button", {
                                    id: "mic-btn",
                                    className: `icon-button${isListening ? " recording" : ""}`,
                                    title: isListening ? "Dinleniyor... Bitirmek için tıklayın." : "Sesli giriş",
                                    type: "button",
                                    onClick: toggleMic
                                }, Icon("fa-microphone"))
                            )
                        ),
                        h("div", { className: "chat-box", id: "chat-box", ref: chatBoxRef },
                            messages.map((message) => h(Message, { key: message.id, message })),
                            isLoading && h(TypingIndicator)
                        ),
                        h("div", { className: "input-box" },
                            h("input", {
                                type: "text",
                                id: "user-input",
                                placeholder: selectedDrug ? "Sorunuzu yazın..." : "İlaç adını yazın...",
                                autoComplete: "off",
                                value: input,
                                disabled: isLoading,
                                onChange: (event) => setInput(event.target.value),
                                onKeyDown: (event) => {
                                    if (event.key === "Enter") {
                                        event.preventDefault();
                                        sendMessage();
                                    }
                                }
                            }),
                            h("button", {
                                id: "send-btn",
                                className: "send-button",
                                type: "button",
                                disabled: isLoading,
                                onClick: () => sendMessage(),
                                "aria-label": "Mesaj gönder"
                            }, Icon("fa-arrow-right"))
                        )
                    )
                ),
                h("p", { className: "medical-note" }, "Yanıtlar bilgilendirme amaçlıdır. Tanı, doz ve tedavi kararları için hekime danışın.")
            )
        );
    }

    root.render(h(ChatPage));
}());
