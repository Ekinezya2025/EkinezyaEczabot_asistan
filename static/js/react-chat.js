(function () {
    const { h, Icon, Navbar } = window.EczabotReact;
    const { useEffect, useRef, useState } = React;
    const root = ReactDOM.createRoot(document.getElementById("root"));
    const noInfoMessage = "Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.";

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

        // İKİ AYRI LOADING DURUMU:
        // isChatLoading → /chat isteği beklenirken (typing indicator gösterir)
        // isSttLoading  → Whisper transkript isteği beklenirken (typing indicator GÖSTERMEZ)
        const [isChatLoading, setIsChatLoading] = useState(false);
        const [isSttLoading, setIsSttLoading] = useState(false);

        const [isTtsEnabled, setIsTtsEnabled] = useState(true);
        const [isListening, setIsListening] = useState(false);

        const chatBoxRef = useRef(null);
        const currentAudioRef = useRef(null);
        const mediaRecorderRef = useRef(null);
        const audioChunksRef = useRef([]);
        const nextId = useRef(2);

        // Herhangi bir yükleme varsa genel disabled durumu
        const isLoading = isChatLoading || isSttLoading;

        function addMessage(message) {
            setMessages((prev) => [...prev, { id: nextId.current++, ...message }]);
        }

        useEffect(() => {
            if (chatBoxRef.current) {
                chatBoxRef.current.scrollTop = chatBoxRef.current.scrollHeight;
            }
        }, [messages, isChatLoading]);

        // ── Edge TTS ──────────────────────────────────────────────────────
        function speakEdgeTTS(text, enabled) {
            if (!enabled || !text) return;

            if (currentAudioRef.current) {
                currentAudioRef.current.pause();
                currentAudioRef.current = null;
            }

            fetch("/api/speak", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text })
            })
            .then((res) => {
                if (!res.ok) throw new Error("TTS yanıt hatası");
                return res.blob();
            })
            .then((blob) => {
                const url = URL.createObjectURL(blob);
                const audio = new Audio(url);
                currentAudioRef.current = audio;
                audio.onended = () => {
                    URL.revokeObjectURL(url);
                    currentAudioRef.current = null;
                };
                audio.play();
            })
            .catch((err) => console.warn("[TTS]", err));
        }

        function stopSpeaking() {
            if (currentAudioRef.current) {
                currentAudioRef.current.pause();
                currentAudioRef.current = null;
            }
        }

        // ── Whisper STT ───────────────────────────────────────────────────
        function startWhisperRecording() {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                addMessage({ sender: "bot", text: "Tarayıcınız mikrofon erişimini desteklemiyor.", error: true });
                return;
            }

            navigator.mediaDevices.getUserMedia({ audio: true })
            .then((stream) => {
                audioChunksRef.current = [];

                const preferredTypes = [
                    "audio/webm;codecs=opus",
                    "audio/webm",
                    "audio/ogg;codecs=opus",
                    "audio/ogg",
                    "audio/mp4",
                ];
                const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t)) || "";
                const mediaRecorder = mimeType
                    ? new MediaRecorder(stream, { mimeType })
                    : new MediaRecorder(stream);
                mediaRecorderRef.current = mediaRecorder;

                mediaRecorder.ondataavailable = (e) => {
                    if (e.data.size > 0) audioChunksRef.current.push(e.data);
                };

                mediaRecorder.onstop = () => {
                    stream.getTracks().forEach((t) => t.stop());
                    const finalMime = mediaRecorder.mimeType || "audio/webm";
                    const ext = finalMime.includes("ogg") ? ".ogg"
                              : finalMime.includes("mp4") ? ".mp4"
                              : ".webm";
                    const blob = new Blob(audioChunksRef.current, { type: finalMime });
                    sendAudioToWhisper(blob, ext);
                };

                mediaRecorder.start();
                setIsListening(true);
            })
            .catch((err) => {
                console.error("[MIC]", err);
                addMessage({ sender: "bot", text: "Mikrofon erişimi reddedildi.", error: true });
            });
        }

        function stopWhisperRecording() {
            if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
                mediaRecorderRef.current.stop();
            }
            setIsListening(false);
        }

        function sendAudioToWhisper(blob, ext) {
            const filename = "recording" + (ext || ".webm");
            const form = new FormData();
            form.append("audio", blob, filename);

            // STT yüklemesi: sadece input/buton kilitlenir, typing indicator ÇIKMAZ
            setIsSttLoading(true);

            fetch("/api/transcribe", { method: "POST", body: form })
            .then((res) => res.json())
            .then((data) => {
                setIsSttLoading(false);
                if (data.status === "success" && data.transcript) {
                    // Transkripti input kutusuna yaz
                    setInput(data.transcript);
                } else {
                    addMessage({ sender: "bot", text: "Ses anlaşılamadı, lütfen tekrar deneyin.", error: true });
                }
            })
            .catch((err) => {
                console.error("[WHISPER]", err);
                addMessage({ sender: "bot", text: "Ses tanıma sırasında hata oluştu.", error: true });
                setIsSttLoading(false);
            });
        }

        function toggleMic() {
            if (isLoading) return;
            if (isListening) {
                stopWhisperRecording();
            } else {
                startWhisperRecording();
            }
        }

        // ── Mesaj gönderme ────────────────────────────────────────────────
        function sendMessage(rawValue) {
            const userInput = (rawValue !== undefined ? rawValue : input).trim();
            if (!userInput || isLoading) return;

            addMessage({ sender: "user", text: userInput });
            setInput("");

            if (selectedDrug === null) {
                setSelectedDrug(userInput);
                addMessage({ sender: "bot", text: `Tamam, ${userInput} hakkında sorularınızı sorun.` });
                return;
            }

            if (userInput.toLocaleLowerCase("tr-TR") === "yeni ilaç") {
                setSelectedDrug(null);
                addMessage({ sender: "bot", text: "Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?" });
                return;
            }

            // Sadece /chat isteğinde typing indicator gösterilir
            setIsChatLoading(true);

            fetch("/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: `${selectedDrug} ${userInput}` })
            })
            .then((res) => res.json())
            .then((data) => {
                if (data.status === "success" && data.reply) {
                    const firstSource = data.sources && data.sources.length > 0 ? data.sources[0] : null;
                    const shouldShowSource = firstSource && !data.reply.trim().startsWith(noInfoMessage);
                    addMessage({
                        sender: "bot",
                        text: data.reply,
                        source: shouldShowSource ? firstSource : null
                    });
                    speakEdgeTTS(data.reply, isTtsEnabled);
                    return;
                }
                addMessage({ sender: "bot", text: data.reply || "Yanıt alınamadı.", error: true });
            })
            .catch(() => {
                addMessage({ sender: "bot", text: "Kritik Hata: Sunucuya ulaşılamadı.", error: true });
            })
            .finally(() => setIsChatLoading(false));
        }

        function resetDrug() {
            setSelectedDrug(null);
            addMessage({ sender: "bot", text: "Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?" });
        }

        function toggleTts() {
            setIsTtsEnabled((enabled) => {
                if (enabled) stopSpeaking();
                return !enabled;
            });
        }

        // Toolbar durum metni
        function statusText() {
            if (isChatLoading) return "Yanıt hazırlanıyor";
            if (isListening)   return "Dinleniyor...";
            if (isSttLoading)  return "Ses işleniyor...";
            return "Hazır";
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
                                h("span", null, statusText())
                            )
                        ),
                        h("div", { className: "chat-box", id: "chat-box", ref: chatBoxRef },
                            messages.map((message) => h(Message, { key: message.id, message })),
                            // Typing indicator yalnızca chat isteğinde gösterilir
                            isChatLoading && h(TypingIndicator)
                        ),
                        h("div", { className: "input-box" },
                            h("button", {
                                id: "tts-toggle-btn",
                                className: `icon-button${isTtsEnabled ? "" : " off"}`,
                                title: isTtsEnabled ? "Sesli okumayı kapat" : "Sesli okumayı aç",
                                type: "button",
                                onClick: toggleTts
                            }, Icon(isTtsEnabled ? "fa-volume-up" : "fa-volume-off")),
                            h("button", {
                                id: "mic-btn",
                                className: `icon-button${isListening ? " recording" : ""}`,
                                title: isListening ? "Kaydı durdur" : "Sesli giriş (Whisper)",
                                type: "button",
                                disabled: isLoading && !isListening,
                                onClick: toggleMic
                            }, Icon("fa-microphone")),
                            h("input", {
                                type: "text",
                                id: "user-input",
                                placeholder: isListening
                                    ? "Dinleniyor... (mikrofona tekrar tıkla = gönder)"
                                    : isSttLoading
                                    ? "Ses işleniyor..."
                                    : selectedDrug
                                    ? "Sorunuzu yazın..."
                                    : "İlaç adını yazın...",
                                autoComplete: "off",
                                value: input,
                                disabled: isLoading || isListening,
                                onChange: (e) => setInput(e.target.value),
                                onKeyDown: (e) => {
                                    if (e.key === "Enter") { e.preventDefault(); sendMessage(); }
                                }
                            }),
                            h("button", {
                                id: "send-btn",
                                className: "send-button",
                                type: "button",
                                disabled: isLoading || isListening,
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