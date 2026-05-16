(function () {
    const { h, Icon, Navbar, config } = window.EczabotReact;
    const root = ReactDOM.createRoot(document.getElementById("root"));

    function HomePage() {
        return h(React.Fragment, null,
            h(Navbar),
            h("main", { className: "home-page" },
                h("section", { className: "hero-section" },
                    h("div", { className: "hero-copy" },
                        h("span", { className: "eyebrow" }, "RAG destekli ilaç bilgi asistanı"),
                        h("h1", null, "Ekinezya"),
                        h("p", null, "İlaç prospektüslerinden beslenen, sade ve güvenilir cevaplar sunan modern medikal asistan."),
                        h("div", { className: "hero-actions" },
                            h("a", { href: config.routes.chat, className: "primary-action" }, "Eczabot'u Aç", Icon("fa-arrow-right")),
                            h("a", { href: config.routes.about, className: "secondary-action" }, "Projeyi İncele")
                        )
                    ),
                    h("div", { className: "hero-preview", "aria-label": "Eczabot önizlemesi" },
                        h("div", { className: "preview-topbar" },
                            h("span", null),
                            h("span", null),
                            h("span", null)
                        ),
                        h("div", { className: "preview-message bot" }, "Merhaba! Hangi ilaç hakkında bilgi almak istiyorsunuz?"),
                        h("div", { className: "preview-message user" }, "Parol hakkında bilgi almak istiyorum."),
                        h("div", { className: "preview-message bot wide" }, "Tamam, Parol hakkında sorularınızı sorun.")
                    )
                ),
                h("section", { className: "value-strip" },
                    h("div", null, Icon("fa-file-medical"), h("span", null, "Prospektüs bağlamı")),
                    h("div", null, Icon("fa-shield-alt"), h("span", null, "Kaynaklı yanıt")),
                    h("div", null, Icon("fa-microphone"), h("span", null, "Sesli giriş")),
                    h("div", null, Icon("fa-volume-up"), h("span", null, "Sesli okuma"))
                )
            )
        );
    }

    root.render(h(HomePage));
}());
