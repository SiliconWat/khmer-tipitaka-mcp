// Language, light or dark, copy, the scene's pause button, and the example's one motion. Nothing is sent anywhere, and only the two choices are kept, in this browser,
// under the same names the reader at /read uses. Storage can be blocked: the pages read the same without it.
(function () {
    var root = document.documentElement;
    function keep(k, v) { try { if (v === undefined) return localStorage.getItem(k); v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { return null; } }
    var theme = keep("theme"); if (theme === "light" || theme === "dark") root.setAttribute("data-theme", theme);
    if (location.pathname === "/") {
        var s = keep("lang"), l = (navigator.language || "").toLowerCase(), tz = "";
        try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (e) {}
        if (s === "km" || (!s && (l.indexOf("km") === 0 || ((!l || l.indexOf("en") === 0) && tz === "Asia/Phnom_Penh")))) return location.replace("/km" + location.hash);
    }
    document.addEventListener("DOMContentLoaded", function () {
        var all = function (q) { return Array.prototype.slice.call(document.querySelectorAll(q)); };
        all("a[data-lang]").forEach(function (a) { a.addEventListener("click", function () { keep("lang", a.dataset.lang); }); });
        function paint(c) { c === "system" ? root.removeAttribute("data-theme") : root.setAttribute("data-theme", c); all("[data-theme-choice]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.themeChoice === c)); }); }
        paint(root.getAttribute("data-theme") || "system");
        all("[data-theme-choice]").forEach(function (b) { b.addEventListener("click", function () { var c = b.dataset.themeChoice; keep("theme", c === "system" ? null : c); paint(c); }); });
        all(".copy").forEach(function (b) {
            var was = b.textContent, code = document.getElementById("address");
            b.addEventListener("click", function () {
                var done = function () { b.textContent = b.dataset.done; setTimeout(function () { b.textContent = was; }, 2200); };
                var pick = function () { var r = document.createRange(); r.selectNodeContents(code); var g = getSelection(); g.removeAllRanges(); g.addRange(r); };
                navigator.clipboard ? navigator.clipboard.writeText(code.textContent).then(done, pick) : pick();
            });
        });
        all(".share").forEach(function (b) {
            b.addEventListener("click", function () {
                var u = location.href.split("#")[0];
                if (navigator.share) return navigator.share({ title: document.title, url: u }).catch(function () {});
                navigator.clipboard && navigator.clipboard.writeText(u).then(function () { var t = document.querySelector(".toast"); t.textContent = b.dataset.done; t.hidden = false; setTimeout(function () { t.hidden = true; }, 2200); });
            });
        });
        // The drawing at the top moves by itself, so it can be stopped, and it rests whenever it is out of sight.
        var hero = document.querySelector(".hero"), hold = document.querySelector(".hold");
        if (hero && hold) {
            var held = false, inView = true, words = hold.getAttribute("aria-label");
            var show = function () { hero.classList.toggle("still", held || !inView); hold.classList.toggle("off", held); hold.setAttribute("aria-label", held ? hold.dataset.play : words); };
            hold.classList.add("on");
            hold.addEventListener("click", function () { held = !held; show(); });
            if ("IntersectionObserver" in window) new IntersectionObserver(function (e) { inView = e[e.length - 1].isIntersecting; show(); }).observe(hero);
        }
        var chat = document.querySelector(".chat");
        if (chat && "IntersectionObserver" in window) {
            var seen = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { chat.classList.add("play"); seen.disconnect(); } }, { threshold: .15 });
            if (chat.getBoundingClientRect().top > innerHeight) { chat.classList.add("wait"); seen.observe(chat); }
        }
    });
})();
