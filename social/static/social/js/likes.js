(function () {
    function wireEntryLike(form) {
        const button = form.querySelector("button[type='submit']");
        if (!button) return;

        form.addEventListener("submit", function (e) {
            e.preventDefault();
            if (button.disabled) return;

            const data = new FormData(form);
            fetch(form.action, {
                method: "POST",
                body: data,
                headers: { "X-Requested-With": "XMLHttpRequest" }
            }).then(function (res) {
                if (!res.ok) return;

                const label = document.querySelector(".entry-likes-count");
                if (label) {
                    const current = parseInt(label.dataset.count || "0", 10);
                    const next = current + 1;
                    label.dataset.count = String(next);
                    label.textContent = "Likes (" + next + ")";
                }

                button.textContent = "Liked";
                button.disabled = true;
            }).catch(function () {});
        });
    }

    function wireCommentLike(form) {
        const button = form.querySelector("button[type='submit']");
        if (!button) return;
        const commentId = form.dataset.commentId;

        form.addEventListener("submit", function (e) {
            e.preventDefault();
            if (button.disabled) return;

            const data = new FormData(form);
            fetch(form.action, {
                method: "POST",
                body: data,
                headers: { "X-Requested-With": "XMLHttpRequest" }
            }).then(function (res) {
                if (!res.ok) return;

                if (commentId) {
                    const selector = '.comment-likes-count[data-comment-id="' + commentId + '"]';
                    const label = document.querySelector(selector);
                    if (label) {
                        const current = parseInt(label.dataset.count || "0", 10);
                        const next = current + 1;
                        label.dataset.count = String(next);
                        label.textContent = "Likes: " + next;
                    }
                }

                button.textContent = "Liked";
                button.disabled = true;
            }).catch(function () {});
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        document.querySelectorAll("form.js-like-entry-form").forEach(wireEntryLike);
        document.querySelectorAll("form.js-like-comment-form").forEach(wireCommentLike);
    });
})();
