(function () {
    function wireFollowForm(form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();

            const li = form.closest("li");
            const data = new FormData(form);

            fetch(form.action, {
                method: "POST",
                body: data,
                headers: { "X-Requested-With": "XMLHttpRequest" }
            }).then(function (res) {
                if (!res.ok) return;

                if (li) li.remove();

                const list = document.querySelector(".follow-requests-list");
                const emptyMsg = document.querySelector(".follow-requests-empty");

                if (list && !list.querySelector("li")) {
                    if (emptyMsg) emptyMsg.style.display = "block";
                } else if (!list) {
                    if (emptyMsg) emptyMsg.style.display = "block";
                }
            }).catch(function () {});
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        document
            .querySelectorAll("form.js-follow-approve-form, form.js-follow-deny-form")
            .forEach(wireFollowForm);
    });
})();
