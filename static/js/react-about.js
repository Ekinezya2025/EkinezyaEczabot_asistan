(function () {
    const { h, Icon, Navbar } = window.EczabotReact;
    const root = ReactDOM.createRoot(document.getElementById("root"));

    function AboutPage() {
        return h(React.Fragment, null,
            h(Navbar),
            h("main", { className: "about-page" },
                h("section", { className: "page-hero" },
                    h("span", { className: "eyebrow" }, "Ekinezya hakkında"),
                    h("h1", null, "Sağlık bilgisini daha erişilebilir hale getiren asistan."),
                    h("p", null, "Ekinezya, ilaç prospektüslerinden alınan bilgileri RAG mimarisiyle işler ve kullanıcıya anlaşılır, kaynaklı cevaplar üretir.")
                ),
                h("section", { className: "content-grid" },
                    h("article", { className: "info-panel" },
                        h("div", { className: "panel-icon" }, Icon("fa-capsules")),
                        h("h2", null, "Eczabot Projesi"),
                        h("p", null, "Kullanıcı önce ilaç adını belirtir, ardından o ilaca özel sorular sorabilir. Sistem, ilgili prospektüs metinlerini getirerek cevap üretir.")
                    ),
                    h("article", { className: "info-panel" },
                        h("div", { className: "panel-icon" }, Icon("fa-network-wired")),
                        h("h2", null, "Teknoloji"),
                        h("p", null, "LangChain, Qdrant ve HuggingFace modelleri birlikte kullanılarak bağlama dayalı doğal dil yanıtları oluşturulur.")
                    ),
                    h("article", { className: "info-panel" },
                        h("div", { className: "panel-icon" }, Icon("fa-phone")),
                        h("h2", null, "İletişim"),
                        h("ul", { className: "contact-list" },
                            h("li", null, h("span", null, "Email"), "info@ekinezya.com"),
                            h("li", null, h("span", null, "Telefon"), "+90 123 456 7890"),
                            h("li", null, h("span", null, "Adres"), "İstanbul, Türkiye")
                        )
                    )
                )
            )
        );
    }

    root.render(h(AboutPage));
}());
