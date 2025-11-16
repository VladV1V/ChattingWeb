(function () {
    function escapeHtml(str) {
        const div = document.createElement("div");
        div.innerText = str;
        return div.innerHTML;
    }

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

    function wireCommentForm(form) {
        const textarea = form.querySelector("textarea[name='comment']");
        if (!textarea) return;

        form.addEventListener("submit", function (e) {
            e.preventDefault();
            const text = textarea.value.trim();
            if (!text) return;

            const data = new FormData(form);
            fetch(form.action, {
                method: "POST",
                body: data,
                headers: { "X-Requested-With": "XMLHttpRequest" }
            }).then(function (res) {
                if (!res.ok) return;

                const section = document.querySelector("section.comments");
                if (!section) return;

                let list = section.querySelector(".comments-list");
                const empty = section.querySelector(".comments-empty");
                if (!list) {
                    if (empty) empty.remove();
                    list = document.createElement("ul");
                    list.className = "comments-list";
                    section.appendChild(list);
                }

                const displayName = form.dataset.currentUserDisplay || "You";
                const nowText = "Just now";

                const li = document.createElement("li");
                li.style.marginTop = "10px";
                li.innerHTML =
                    "<div>" +
                        "<strong>" + escapeHtml(displayName) + "</strong>" +
                        '<span class="muted">— ' + nowText + "</span>" +
                    "</div>" +
                    "<div>" +
                        escapeHtml(text).replace(/\n/g, "<br>") +
                    "</div>" +
                    '<div class="muted" style="margin-top: 6px;">' +
                        '<span class="comment-likes-count" data-comment-id="" data-count="0">' +
                            "Likes: 0" +
                        "</span>" +
                    "</div>";

                list.prepend(li);

                const commentsLabel = document.querySelector(".comments-count");
                if (commentsLabel) {
                    const current = parseInt(commentsLabel.dataset.count || "0", 10);
                    const next = current + 1;
                    commentsLabel.dataset.count = String(next);
                    commentsLabel.textContent = "Comments (" + next + ")";
                }

                textarea.value = "";
            }).catch(function () {});
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        document.querySelectorAll("form.js-like-entry-form").forEach(wireEntryLike);
        document.querySelectorAll("form.js-like-comment-form").forEach(wireCommentLike);

        const commentForm = document.querySelector("form.comment-form");
        if (commentForm) {
            wireCommentForm(commentForm);
        }
    });
})();
