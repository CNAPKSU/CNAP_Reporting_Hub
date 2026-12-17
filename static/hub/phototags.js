/* Tags on the Site Visit photographs (MW 2026-12-15). Works inside the photo viewer (photoview.js), which calls
   PhotoTags.show(link) each time a photograph opens.
   - Each tagged person is a small dot on the photograph. Hover or focus a dot to see the name. "Show all names", or a
     tap on the photograph (phones have no hover), shows every name at once. For administrators, a name opens that
     person's page.
   - Under the photograph: "In this photo: …", for screen readers and anyone who doesn't hover.
   - "Tag myself" (or "Move my tag"): click where you are. "Remove my tag" takes it off.
   - A full Administrator can also tag anyone, and remove anyone's tag. */
(function () {
  var dataEl = document.getElementById("photo-tags");
  if (!dataEl || !window.PHOTO_TAG_URLS) return;
  var D = JSON.parse(dataEl.textContent), URLS = window.PHOTO_TAG_URLS;
  var state = { photo: null, stage: null, img: null, panel: null, picking: null };

  function keyFor(link) {
    var m = /(sv-\d{2})/.exec(link.getAttribute("href") || "");
    return m ? "sv2026/" + m[1] : null;
  }
  function csrf() {
    var m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function tags() { return D.tags[state.photo] || []; }
  function mine() { return tags().filter(function (t) { return t.mine; })[0]; }

  function post(url, body) {
    var f = new FormData();
    Object.keys(body).forEach(function (k) { f.append(k, body[k]); });
    f.append("photo", state.photo);
    return fetch(url, { method: "POST", body: f, credentials: "same-origin",
                        headers: { "X-CSRFToken": csrf(), "X-Requested-With": "fetch" } })
      .then(function (r) { return r.json().catch(function () { return { ok: false }; }); })
      .then(function (j) {
        if (!j.ok) { say(j.error || "That didn’t save. Please try again."); return; }
        D.tags[state.photo] = j.tags; say(""); draw();
      })
      .catch(function () { say("That didn’t save. Please check your connection and try again."); });
  }
  function say(t) { var s = state.panel && state.panel.querySelector(".pt-msg"); if (s) s.textContent = t; }

  function stopPicking() {
    state.picking = null;
    if (state.stage) state.stage.classList.remove("pt-picking");
  }
  function startPicking(who) {
    state.picking = who;
    state.stage.classList.add("pt-picking");
    say(who.id === D.me.id ? "Click or tap where you are in the photograph. Press Escape to cancel."
                           : "Click or tap where " + who.name + " is. Press Escape to cancel.");
  }

  /* A name opens the person's Community profile. Without one, a short note says so (MW 2026-12-16). */
  function nameEl(t, cls) {
    if (t.url) {
      var a = el("a", cls, t.name); a.href = t.url; a.title = "Opens " + t.name + "’s Community profile."; return a;
    }
    var b = el("button", cls + " pt-noprof", t.name); b.type = "button";
    b.setAttribute("aria-describedby", "pt-noprof-note");
    b.onclick = function (e) { e.stopPropagation(); note(b); };
    return b;
  }
  function note(anchor) {
    var n = document.getElementById("pt-noprof-note");
    if (!n) { n = el("span", "pt-note", "Profile page not built yet."); n.id = "pt-noprof-note"; n.setAttribute("role", "status"); document.body.appendChild(n); }
    var r = anchor.getBoundingClientRect();
    n.style.left = (r.left + r.width / 2 + window.scrollX) + "px";
    n.style.top = (r.bottom + 8 + window.scrollY) + "px";
    n.classList.add("on");
    clearTimeout(n._t); n._t = setTimeout(function () { n.classList.remove("on"); }, 2200);
  }

  function draw() {
    if (!state.stage) return;
    [].slice.call(state.stage.querySelectorAll(".pt-tag")).forEach(function (d) { d.remove(); });
    tags().forEach(function (t) {
      /* a dot, and the name under it. The name opens the person's page where there is one to open (MW 2026-12-16):
         administrators get the person's page in Administration; members' own pages come with the directory. */
      var w = el("span", "pt-tag" + (t.mine ? " pt-mine" : ""));
      w.style.left = (t.x * 100) + "%"; w.style.top = (t.y * 100) + "%";
      var b = el("button", "pt-dot"); b.type = "button"; b.setAttribute("aria-label", t.name);
      var n;
      n = nameEl(t, "pt-name");
      w.addEventListener("click", function (e) { e.stopPropagation(); });
      w.appendChild(b); w.appendChild(n);
      state.stage.appendChild(w);
    });

    var p = state.panel; p.innerHTML = "";
    var list = el("p", "pt-in");
    if (tags().length) {
      list.appendChild(document.createTextNode("In this photo: "));
      tags().forEach(function (t, k) {
        if (k) list.appendChild(document.createTextNode(", "));
        var nm;  /* the names under the photograph open the same page as the name on it (MW 2026-12-16) */
        nm = nameEl(t, "pt-inlink");
        list.appendChild(nm);
        if (D.admin && !t.mine) {
          var rm = el("button", "pt-link", "remove");
          rm.type = "button"; rm.title = "Removes " + t.name + "’s tag from this photograph.";
          rm.onclick = function () { post(URLS.untag, { person: t.id }); };
          list.appendChild(document.createTextNode(" ("));
          list.appendChild(rm);
          list.appendChild(document.createTextNode(")"));
        }
      });
    } else {
      list.textContent = "No one is tagged in this photograph yet.";
    }
    p.appendChild(list);

    var acts = el("p", "pt-acts"), me = mine();
    if (tags().length) {  /* every name at once, for a group photograph (MW 2026-12-16) */
      var all = el("button", "pt-btn pt-ghost", state.showAll ? "Hide names" : "Show all names");
      all.type = "button"; all.setAttribute("aria-pressed", String(!!state.showAll));
      all.onclick = function () { state.showAll = !state.showAll; state.stage.classList.toggle("pt-all", state.showAll); draw(); };
      acts.appendChild(all);
    }
    var tagBtn = el("button", "pt-btn", me ? "Move my tag" : "Tag myself");
    tagBtn.type = "button";
    tagBtn.title = "Then click or tap where you are in the photograph. Your name shows to people signed in to the Hub.";
    tagBtn.onclick = function () { startPicking(D.me); };
    acts.appendChild(tagBtn);
    if (me) {
      var rmBtn = el("button", "pt-btn pt-ghost", "Remove my tag");
      rmBtn.type = "button";
      rmBtn.onclick = function () { post(URLS.untag, {}); };
      acts.appendChild(rmBtn);
    }
    if (D.admin && D.people.length) {
      var lab = el("label", "pt-admin");
      lab.appendChild(document.createTextNode("Tag someone else: "));
      var inp = el("input"); inp.setAttribute("list", "pt-people"); inp.placeholder = "Start typing a name";
      inp.setAttribute("aria-label", "Name of the person to tag");
      lab.appendChild(inp);
      var go = el("button", "pt-btn pt-ghost", "Place tag"); go.type = "button";
      go.onclick = function () {
        var who = D.people.filter(function (x) { return x.name === inp.value.trim(); })[0];
        if (!who) { say("Pick a name from the list."); return; }
        startPicking(who);
      };
      acts.appendChild(lab); acts.appendChild(go);
    }
    p.appendChild(acts);
    p.appendChild(el("p", "pt-msg"));
  }

  function onStageClick(e) {
    if (state.picking) {
      var r = state.img.getBoundingClientRect();
      var x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      if (x < 0 || x > 1 || y < 0 || y > 1) return;
      var who = state.picking; stopPicking();
      var body = { x: x.toFixed(4), y: y.toFixed(4) };
      if (who.id !== D.me.id) body.person = who.id;
      post(URLS.tag, body);
      return;
    }
    state.showAll = !state.showAll;  // a tap shows every name (phones have no hover)
    state.stage.classList.toggle("pt-all", state.showAll); draw();
  }

  window.PhotoTags = {
    /* photoview.js calls this with the viewer's <figure> once, then show(link) for each photograph */
    attach: function (fig) {
      var img = fig.querySelector("img"), stage = el("div", "pt-stage");
      img.parentNode.insertBefore(stage, img); stage.appendChild(img);
      var panel = el("div", "pt-panel"); fig.appendChild(panel);
      state.stage = stage; state.img = img; state.panel = panel;
      stage.addEventListener("click", onStageClick);
      if (D.admin && D.people.length && !document.getElementById("pt-people")) {
        var dl = el("datalist"); dl.id = "pt-people";
        D.people.forEach(function (x) { var o = el("option"); o.value = x.name; dl.appendChild(o); });
        document.body.appendChild(dl);
      }
    },
    show: function (link) {
      stopPicking();
      state.photo = keyFor(link);
      if (state.stage) state.stage.classList.toggle("pt-all", !!state.showAll);  /* "Show all names" stays on from photo to photo */
      draw();
    },
    /* Escape cancels placing a tag before it closes the viewer */
    escape: function () { if (state.picking) { stopPicking(); say(""); return true; } return false; },
    keyFor: keyFor
  };
})();
