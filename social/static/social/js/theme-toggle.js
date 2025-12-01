document.addEventListener('DOMContentLoaded', function() {
    const btn = document.getElementById('mode-toggle');
    if (!btn) return; // prevent errors if button is missing

    // Restore theme from localStorage
    if (localStorage.getItem('theme') === "dark") {
        document.body.classList.add('dark-mode');
    }

    // Toggle theme
    btn.addEventListener('click', function() {
        document.body.classList.toggle('dark-mode');

        if (document.body.classList.contains('dark-mode')) {
            localStorage.setItem('theme', 'dark');
        } else {
            localStorage.setItem('theme', 'light');
        }
    });
});
