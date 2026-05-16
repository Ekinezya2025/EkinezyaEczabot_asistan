(function () {
    const { h, Icon, Navbar } = window.EczabotReact;
    const { useEffect, useRef, useState } = React;
    const root = ReactDOM.createRoot(document.getElementById("root"));
    const noInfoMessage = "Üzgünüm, bu soruya yanıt verebilecek bir bilgi, sağlanan ilaç broşürü metinleri (context) arasında bulunmamaktadır.";

    function speak(text, isEnabled) {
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
        const [speechSupported, setSpeechSupported] = useState(false);
        const chatBoxRef = useRef(null);
        const recognitionRef = useRef(null);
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

        function sendMessage(rawValue) {
            const userInput = (rawValue || input).trim();
            if (!userInput || isLoading) {
                return;
            }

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

            setIsLoading(true);
            fetch("/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: `${selectedDrug} ${userInput}` })
            })
                .then((response) => response.json())
                .then((data) => {
                    if (data.status === "success" && data.reply) {
                        const firstSource = data.sources && data.sources.length > 0 ? data.sources[0] : null;
                        const shouldShowSource = firstSource && !data.reply.trim().startsWith(noInfoMessage);
                        addMessage({
                            sender: "bot",
                            text: data.reply,
                            source: shouldShowSource ? firstSource : null
                        });
                        speak(data.reply, isTtsEnabled);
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

            if (!SpeechRecognition) {
                setSpeechSupported(false);
                return undefined;
            }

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
            setSpeechSupported(true);
            return () => {
                recognition.onresult = null;
                recognition.onend = null;
                recognition.onerror = null;
            };
        }, []);

        function resetDrug() {
            setSelectedDrug(null);
            addMessage({ sender: "bot", text: "Tamam, hangi ilaç hakkında bilgi almak istiyorsunuz?" });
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
            if (!recognitionRef.current || isLoading) {
                return;
            }

            if (isListening) {
                recognitionRef.current.stop();
                return;
            }

            recognitionRef.current.start();
            setIsListening(true);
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
                                speechSupported && h("button", {
                                    id: "mic-btn",
                                    className: `icon-button${isListening ? " recording" : ""}`,
                                    title: isListening ? "Dinleniyor... Konuşmayı bitir." : "Sesli giriş",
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
