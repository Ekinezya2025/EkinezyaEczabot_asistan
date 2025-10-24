

document.addEventListener('DOMContentLoaded', (event) => {
    const menuToggle = document.getElementById('menu-toggle');
    const mainNav = document.getElementById('main-nav');

    // Yalnızca mobil ekran boyutunda menü simgesini göster/gizle
    function checkMenuVisibility() {
        if (window.innerWidth <= 768) {
            menuToggle.style.display = 'block';
            // Büyük ekranda menü ortada olduğu için, mobil menüyü varsayılan olarak gizliyoruz
            mainNav.classList.remove('active'); 
        } else {
            menuToggle.style.display = 'none';
            // Büyük ekranda menü her zaman görünür olmalı
            mainNav.classList.remove('active'); 
        }
    }

    // Tıklama olayı: active sınıfını ekle/kaldır
    if (menuToggle && mainNav) {
        menuToggle.addEventListener('click', () => {
            mainNav.classList.toggle('active'); 
        });
    }

    // Sayfa yüklendiğinde ve yeniden boyutlandırıldığında kontrol et
    checkMenuVisibility();
    window.addEventListener('resize', checkMenuVisibility);

    // Mobil menüdeki linke tıklandığında menüyü kapat
    const navLinks = mainNav.querySelectorAll('a');
    navLinks.forEach(link => {
        link.addEventListener('click', () => {
            if (window.innerWidth <= 768) {
                mainNav.classList.remove('active');
            }
        });
    });
});