(function () {
    const { createElement: h, useEffect, useState } = React;
    const config = window.APP_CONFIG || {};
    const routes = config.routes || {};

    function useResponsiveMenu() {
        const [isOpen, setIsOpen] = useState(false);

        useEffect(() => {
            function closeOnResize() {
                if (window.innerWidth > 780) {
                    setIsOpen(false);
                }
            }

            window.addEventListener("resize", closeOnResize);
            return () => window.removeEventListener("resize", closeOnResize);
        }, []);

        return { isOpen, setIsOpen };
    }

    function Icon(name) {
        return h("i", { className: `fas ${name}`, "aria-hidden": "true" });
    }

    function Navbar() {
        const { isOpen, setIsOpen } = useResponsiveMenu();
        const links = [
            { href: routes.index || "/", label: "Anasayfa" },
            { href: routes.about || "/about", label: "Hakkımızda" },
            { href: routes.chat || "/chat", label: "Eczabot" }
        ];

        return h("header", { className: "navbar" },
            h("a", { className: "brand", href: routes.index || "/" },
                h("img", { src: config.logoUrl, alt: "Ekinezya Logo", className: "logo" }),
                h("span", { className: "brand-text" },
                    h("strong", null, "Ekinezya"),
                    h("small", null, "Medikal Asistan")
                )
            ),
            h("nav", { id: "main-nav", className: isOpen ? "active" : "" },
                h("ul", null,
                    links.map((link) => h("li", { key: link.href },
                        h("a", { href: link.href, onClick: () => setIsOpen(false) }, link.label)
                    ))
                )
            ),
            h("button", {
                id: "menu-toggle",
                className: "icon-button menu-icon",
                type: "button",
                onClick: () => setIsOpen(!isOpen),
                "aria-label": "Menüyü aç veya kapat",
                "aria-expanded": isOpen ? "true" : "false"
            }, Icon(isOpen ? "fa-times" : "fa-bars"))
        );
    }

    window.EczabotReact = {
        Icon,
        Navbar,
        config,
        h
    };
}());
