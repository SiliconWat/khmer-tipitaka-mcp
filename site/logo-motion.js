// Three logos in motion. The one source: https://brand.333.eco/logos/motion.js
//   Silicon Wat   the sun rises behind the glass until its center meets the peak, rests a moment, and fades
//   Factory 333   the red heart is there first; the blue and the green slide out, and the row is 333
//   THonly        the T opens its arms; the other two reach out and meet, and the H is there
// Each plays once and ends as exactly the still logo: the page's own drawing is borrowed, then put back untouched.
// Never a loop, never a heartbeat (a beat says a person is here). Under reduced motion nothing moves.
//   <script src="/logo-motion.js" defer></script>   plays the page's first such logo on arrival and on every refresh;
//                                                   going from page to page inside the site, it stays still
//   add data-manual to only get logoMotion.play(svg)
// Source code: Apache License 2.0. The marks are not licensed by it.
(function () {
    "use strict";
    var NS = "http://www.w3.org/2000/svg", EASE = "cubic-bezier(.2,.7,.2,1)", ids = 0, busy = new WeakSet();
    var tag = document.currentScript, still = window.matchMedia("(prefers-reduced-motion: reduce)");
    var TH = 'path[d^="M9 36H44M26.5 36V85"]', SW = 'path[d^="M38 77V"][fill-opacity]', F3 = 'path[transform="translate(-5.2 22.35) scale(2.5)"]';

    function el(name, attrs, parent) {
        var e = document.createElementNS(NS, name);
        for (var k in attrs) e.setAttribute(k, attrs[k]);
        if (parent) parent.appendChild(e);
        return e;
    }
    // Every change to the drawing is paired with its undo; every animation is waited for.
    function stage() {
        var undo = [], runs = [];
        return {
            undo: undo,
            run: function (e, frames, ms, o) {
                var t = { duration: ms, easing: EASE, fill: "both" };
                for (var k in o) t[k] = o[k];
                runs.push(e.animate(frames, t));
            },
            wrap: function (p) {
                var g = el("g", {});
                p.replaceWith(g); g.appendChild(p);
                undo.push(function () { g.replaceWith(p); });
                return g;
            },
            end: function () {
                return Promise.all(runs.map(function (a) { return a.finished.catch(function () {}); })).then(function () {
                    runs.forEach(function (a) { a.cancel(); });
                    undo.reverse().forEach(function (f) { f(); });
                });
            }
        };
    }
    function sun(s, tower) {
        var glass = tower.parentNode, id = "lm" + ++ids, box = el("g", {});
        var grad = el("radialGradient", { id: id + "g" }, box);
        [["0", "#fff3b0", 1], [".45", "#ffc83d", 1], ["1", "#ffc83d", 0]].forEach(function (c) { el("stop", { offset: c[0], "stop-color": c[1], "stop-opacity": c[2] }, grad); });
        el("rect", { x: -40, y: -60, width: 180, height: 139.4 }, el("clipPath", { id: id + "c" }, box)); // the horizon: the top of the base
        var disc = el("circle", { cx: 50, cy: 8, r: 30, fill: "url(#" + id + "g)" }, el("g", { "clip-path": "url(#" + id + "c)" }, box)); // 50, 8 is the peak
        glass.parentNode.insertBefore(box, glass);
        s.undo.push(function () { box.remove(); });
        s.run(disc, [{ transform: "translateY(104px)", opacity: 1, offset: 0, easing: "cubic-bezier(.3,.5,.3,1)" }, { transform: "translateY(0)", opacity: 1, offset: 0.62 }, { transform: "translateY(0)", opacity: 1, offset: 0.8 }, { transform: "translateY(0)", opacity: 0, offset: 1 }], 4000, { easing: "linear" });
        glass.querySelectorAll("path[fill-opacity]").forEach(function (p) {
            var o = +p.getAttribute("fill-opacity");
            s.run(p, [{ fillOpacity: o, offset: 0 }, { fillOpacity: o * 0.66, offset: 0.5 }, { fillOpacity: o * 0.66, offset: 0.8 }, { fillOpacity: o, offset: 1 }], 4000, { easing: "ease-in-out" });
        });
    }
    function hearts(s, red) {
        var home = red.parentNode, groups = [].filter.call(home.children, function (c) { return c.localName === "g" && c.hasAttribute("mask"); }), masks = home.querySelectorAll("mask");
        if (groups.length !== 2 || masks.length !== 2) return;
        var x = function (n) { return "translateX(" + n * 21.2 + "px)"; };
        var one = [{ transform: x(-1) }, { transform: x(0) }], two = [{ transform: x(-2), offset: 0 }, { transform: x(-1), offset: 0.45, easing: EASE }, { transform: x(0), offset: 1 }];
        // drawn back to front: green, blue, then red. The second mask is the blue heart's edge, so it travels with the blue heart
        s.run(s.wrap(groups[1].querySelector("path")), one, 900, { delay: 350 });
        s.run(s.wrap(masks[1].querySelector("path")), one, 900, { delay: 350 });
        s.run(s.wrap(groups[0].querySelector("path")), two, 2000, { delay: 350, easing: "linear" });
    }
    function hands(s, letters) {
        var g = el("g", {});
        function line(d) {
            var p = letters.cloneNode(false);
            p.removeAttribute("id"); p.setAttribute("d", d); p.setAttribute("pathLength", 1);
            return g.appendChild(p);
        }
        line("M26.5 36V85"); line("M60 36V85"); line("M88 36V85");
        var grow = [{ strokeDasharray: "0 2" }, { strokeDasharray: "1 2" }];
        ["M26.5 36H9", "M26.5 36H44"].forEach(function (d) { s.run(line(d), grow, 800, { delay: 300 }); });
        ["M60 57H74.2", "M88 57H73.8"].forEach(function (d) { s.run(line(d), grow, 1100, { delay: 1100, easing: "cubic-bezier(.5,0,.2,1)" }); });
        letters.replaceWith(g);
        s.undo.push(function () { g.replaceWith(letters); });
    }
    function drawings(svg) {
        return [].concat([].map.call(svg.querySelectorAll(SW), function (e) { return [sun, e]; }), [].map.call(svg.querySelectorAll(TH), function (e) { return [hands, e]; }),
            [].filter.call(svg.querySelectorAll(F3), function (e) { return !e.closest("mask"); }).map(function (e) { return [hearts, e]; }));
    }
    // Plays every drawing in one svg (the light one and the dark one). Resolves to whether it played.
    function play(svg) {
        var found = drawings(svg);
        if (!found.length || still.matches || busy.has(svg) || !svg.animate) return Promise.resolve(false);
        busy.add(svg);
        var s = stage(), was = svg.getAttribute("style");
        svg.style.overflow = "visible";
        s.undo.push(function () { if (was === null) svg.removeAttribute("style"); else svg.setAttribute("style", was); });
        found.forEach(function (f) { f[0](s, f[1]); });
        return s.end().then(function () { busy.delete(svg); return true; });
    }
    function first(root) {
        var all = root.querySelectorAll("*");
        for (var i = 0; i < all.length; i++) {
            if (all[i].localName === "svg" && all[i].getClientRects().length && drawings(all[i]).length) return all[i]; // never a hidden twin
            var inside = all[i].shadowRoot && first(all[i].shadowRoot);
            if (inside) return inside;
        }
        return null;
    }
    window.logoMotion = { play: play };
    if ((tag && tag.hasAttribute("data-manual")) || still.matches) return;
    var KEY = "logo-motion", until = Date.now() + 6000, nav = performance.getEntriesByType("navigation")[0];
    try { if (sessionStorage.getItem(KEY) && !(nav && nav.type === "reload")) return; } catch (e) { return; }
    (function look() {
        if (document.hidden) return document.addEventListener("visibilitychange", look, { once: true });
        var svg = first(document);
        if (!svg) return void (Date.now() < until && setTimeout(look, 200)); // a component may draw its header later
        try { sessionStorage.setItem(KEY, "1"); } catch (e) {}
        play(svg);
    })();
})();
