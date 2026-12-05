// Dark Mode Toggle
document.addEventListener('DOMContentLoaded', function() {
    // Cek preferensi user yang tersimpan
    const darkMode = localStorage.getItem('darkMode') === 'true';
    
    // Terapkan dark mode jika sebelumnya aktif
    if (darkMode) {
        document.body.classList.add('dark-mode');
        updateToggleButton(true);
    }
    
    // Buat tombol toggle
    createToggleButton();
});

function createToggleButton() {
    // Cek apakah tombol sudah ada
    if (document.getElementById('theme-toggle')) return;
    
    // Buat container
    const toggleDiv = document.createElement('div');
    toggleDiv.id = 'theme-toggle';
    toggleDiv.className = 'theme-toggle';
    
    // Buat tombol
    const toggleBtn = document.createElement('button');
    toggleBtn.className = 'theme-toggle-btn';
    toggleBtn.id = 'theme-toggle-btn';
    toggleBtn.innerHTML = '🌙'; // Default icon
    
    // Set icon sesuai mode
    if (document.body.classList.contains('dark-mode')) {
        toggleBtn.innerHTML = '☀️';
    }
    
    // Tambah event listener
    toggleBtn.addEventListener('click', toggleDarkMode);
    
    // Gabungkan
    toggleDiv.appendChild(toggleBtn);
    document.body.appendChild(toggleDiv);
}

function toggleDarkMode() {
    const isDarkMode = document.body.classList.toggle('dark-mode');
    
    // Simpan preferensi user
    localStorage.setItem('darkMode', isDarkMode);
    
    // Update icon tombol
    updateToggleButton(isDarkMode);
}

function updateToggleButton(isDarkMode) {
    const toggleBtn = document.getElementById('theme-toggle-btn');
    if (toggleBtn) {
        toggleBtn.innerHTML = isDarkMode ? '☀️' : '🌙';
    }
}

// Fungsi untuk toggle manual (bisa dipanggil dari HTML)
function toggleTheme() {
    toggleDarkMode();
}