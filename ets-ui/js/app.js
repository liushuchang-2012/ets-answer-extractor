(function () {
  "use strict";

  var MODE_KEY = "ets.mode";
  var LAST_KEY = "ets.last";

  var state = {
    papers: [],
    current: "",
    data: null,
    filter: "",
    mode: localStorage.getItem(MODE_KEY) === "brief" ? "brief" : "full",
    dir: "",
    loading: false
  };

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function getJSON(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
        return d;
      });
    });
  }

  function postJSON(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
        return d;
      });
    });
  }

  var toastTimer = 0;
  function toast(msg) {
    var t = $("toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, 1700);
  }

  function pad(n) { return n < 10 ? "0" + n : String(n); }

  function fmtTime(sec) {
    if (!sec) return "";
    var d = new Date(sec * 1000);
    return pad(d.getMonth() + 1) + "-" + pad(d.getDate()) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes());
  }

  function countText(counts) {
    var keys = Object.keys(counts || {});
    if (!keys.length) return "无内容";
    return keys.map(function (k) { return titleOf(k) + " " + counts[k]; }).join(" · ");
  }

  var TITLES = {
    choose: "听后选择",
    role: "听后回答",
    picture: "听后转述",
    read: "朗读短文",
    word: "词汇短文",
    repeat_essay: "背诵短文",
    repeat_dialogue: "背诵对话"
  };
  function titleOf(k) { return TITLES[k] || k; }

  function mediaURL(path) {
    if (!path || !state.current) return "";
    return "/api/media?id=" + encodeURIComponent(state.current) + "&path=" + encodeURIComponent(path);
  }

  /* ------------------------------------------------------------ 左栏 */

  function visiblePapers() {
    var f = state.filter.trim().toLowerCase();
    if (!f) return state.papers;
    return state.papers.filter(function (p) {
      return p.id.toLowerCase().indexOf(f) >= 0 ||
        countText(p.counts).toLowerCase().indexOf(f) >= 0;
    });
  }

  function renderList() {
    var box = $("paperList");
    box.textContent = "";
    var list = visiblePapers();
    $("paperCount").textContent = state.papers.length;

    if (!list.length) {
      var none = el("p", "p-meta");
      none.style.padding = "20px 24px";
      none.textContent = state.papers.length ? "没有匹配的试卷" : "这个目录里没有试卷";
      box.appendChild(none);
      return;
    }

    var newest = state.papers[0] && state.papers[0].id;
    list.forEach(function (p) {
      var b = el("button", "paper");
      b.type = "button";
      b.setAttribute("aria-current", p.id === state.current ? "true" : "false");

      var top = el("div", "p-top");
      var id = el("span", "p-id", p.id);
      if (p.id === newest) id.appendChild(el("span", "p-new", "NEW"));
      top.appendChild(id);
      top.appendChild(el("span", "p-date", fmtTime(p.mtime)));

      b.appendChild(top);
      b.appendChild(el("p", "p-meta", countText(p.counts)));

      b.addEventListener("click", function () { selectPaper(p.id); });
      box.appendChild(b);
    });
  }

  /* ------------------------------------------------------------ 主区 */

  function emptyDoc(msg, sub) {
    var d = $("doc");
    d.textContent = "";
    var wrap = el("div", "empty");
    wrap.appendChild(el("p", "big", msg));
    if (sub) wrap.appendChild(el("p", "small", sub));
    d.appendChild(wrap);
  }

  function docHead(data) {
    var head = el("div", "doc-head");
    var left = el("div");
    left.appendChild(el("h2", "doc-id", data.id));
    var meta = el("p", "doc-sub", countText(data.counts) + " · " + fmtTime(data.mtime));
    left.appendChild(meta);
    head.appendChild(left);

    var acts = el("div", "doc-acts");
    var b1 = el("button", "ghost", "复制答案");
    b1.type = "button";
    b1.addEventListener("click", function () { copyText(briefText(), "已复制全部答案"); });
    var b2 = el("button", "ghost", "下载 .txt");
    b2.id = "btnDown";
    b2.type = "button";
    b2.addEventListener("click", function () {
      download("ETS-" + data.id + ".txt", data.rawText || "");
    });
    acts.appendChild(b1);
    acts.appendChild(b2);
    head.appendChild(acts);
    return head;
  }

  function renderDoc() {
    var data = state.data;
    var d = $("doc");
    if (!data) { emptyDoc("选一套试卷", "← 左侧列表　·　↑↓ 切换　·　/ 搜索"); return; }
    d.textContent = "";
    d.appendChild(docHead(data));
    d.appendChild(el("div", "doc-rule"));

    if (state.mode === "brief") renderBrief(d, data);
    else renderFull(d, data);
  }

  /* ------------------------------------------------------------ 详细 */

  function renderFull(root, data) {
    var wrap = el("div", "full");
    // 同一段音频只画一次：以路径去重
    var seenAudio = {};

    (data.sections || []).forEach(function (s) {
      var sect = el("section", "sect");

      var head = el("div", "sect-head");
      head.appendChild(el("h3", "sect-title", s.title));
      head.appendChild(el("span", "sect-n", String(s.items.length) + (s.key === "choose" || s.key === "role" ? " 题" : " 篇")));
      var cp = el("button", "sect-copy", "复制本节");
      cp.type = "button";
      cp.addEventListener("click", function () { copyText(s.text || "", "已复制「" + s.title + "」"); });
      head.appendChild(cp);
      sect.appendChild(head);
      sect.appendChild(el("div", "sect-rule"));

      s.items.forEach(function (it, i) {
        sect.appendChild(itemFor(s.key, it, i, seenAudio));
      });

      wrap.appendChild(sect);
    });

    if (!wrap.childNodes.length) wrap.appendChild(el("p", "empty small", "这套试卷没有解析出内容"));
    root.appendChild(wrap);
  }

  function itemFor(key, it, i, seenAudio) {
    var box = el("div", "q");

    if (key === "choose") {
      var h = el("div", "q-head");
      h.appendChild(el("span", "q-n", it.n || String(i + 1)));
      h.appendChild(el("p", "q-text", it.q || "（题干缺失）"));
      box.appendChild(h);

      var ul = el("ul", "opts");
      (it.opts || []).forEach(function (o) {
        var li = el("li", "opt" + (o.ok ? " ok" : ""));
        li.appendChild(el("span", "k", o.k));
        li.appendChild(el("span", "t", o.t));
        ul.appendChild(li);
      });
      if (ul.childNodes.length) box.appendChild(ul);
      if (it.note) box.appendChild(el("p", "kw", it.note));
    }

    else if (key === "role") {
      var h2 = el("div", "q-head");
      h2.appendChild(el("span", "q-n", it.n || String(i + 1)));
      h2.appendChild(el("p", "q-text", it.q || ""));
      box.appendChild(h2);

      var ans = el("div", "ans");
      ans.appendChild(row("简答", it.a, "lead"));
      if (it.full && it.full !== it.a) ans.appendChild(row("完整", it.full));
      if (it.kw) ans.appendChild(row("关键词", it.kw, "kw"));
      box.appendChild(ans);
    }

    else if (key === "picture") {
      if (it.points && it.points.length) {
        box.appendChild(el("p", "q-text", "内容要点"));
        var ol = el("ol", "pts");
        it.points.forEach(function (p) { ol.appendChild(el("li", null, p[1])); });
        box.appendChild(ol);
      }
      if (it.a) {
        var a2 = el("div", "ans");
        var r = el("div", "ans-row");
        r.appendChild(el("span", "tag", "参考转述"));
        var v = el("div", "val");
        v.appendChild(prose(it.a));
        r.appendChild(v);
        a2.appendChild(r);
        box.appendChild(a2);
      }
    }

    else {
      if (it.title) box.appendChild(el("p", "q-text", it.title));
      var a3 = el("div", "ans");
      a3.appendChild(prose(it.a));
      if (it.tr) a3.appendChild(zhBlock(it.tr));
      box.appendChild(a3);
    }

    // 音频 / 配图（跟着题目走）
    var m = it.m || {};
    if (m.audio && !seenAudio[m.audio]) {
      seenAudio[m.audio] = 1;
      box.appendChild(audioRow(m.audio, key === "read" || key === "word" ? "范读" : "听力材料"));
    }
    if (m.image) box.appendChild(imageRow(m.image, "题目配图"));

    return box;
  }

  function row(tag, val, cls) {
    var r = el("div", "ans-row");
    r.appendChild(el("span", "tag", tag));
    r.appendChild(el("div", "val" + (cls ? " " + cls : ""), val));
    return r;
  }

  function audioRow(path, tag) {
    var wrap = el("div", "media");
    if (tag) wrap.appendChild(el("span", "tag", tag));

    var player = el("div", "player");
    var a = el("audio");
    a.preload = "metadata";
    a.className = "sr";
    a.src = mediaURL(path);

    var btn = el("button", "pl");
    btn.type = "button";
    btn.setAttribute("aria-label", "播放");
    btn.setAttribute("aria-pressed", "false");

    var time = el("span", "t", "0:00");
    var track = el("div", "track");
    var fill = el("div", "fill");
    track.appendChild(fill);
    var dur = el("span", "d", "--:--");

    btn.addEventListener("click", function () {
      if (a.paused) {
        Array.prototype.forEach.call(document.querySelectorAll("audio"), function (o) {
          if (o !== a && !o.paused) o.pause();
        });
        var p = a.play();
        if (p && p.catch) p.catch(function () {});
      } else {
        a.pause();
      }
    });
    a.addEventListener("play", function () {
      btn.setAttribute("aria-pressed", "true");
      btn.setAttribute("aria-label", "暂停");
    });
    a.addEventListener("pause", function () {
      btn.setAttribute("aria-pressed", "false");
      btn.setAttribute("aria-label", "播放");
    });
    a.addEventListener("loadedmetadata", function () { dur.textContent = clock(a.duration); });
    a.addEventListener("timeupdate", function () {
      time.textContent = clock(a.currentTime);
      fill.style.width = (a.duration ? (a.currentTime / a.duration) * 100 : 0) + "%";
    });
    a.addEventListener("ended", function () { fill.style.width = "0%"; });
    track.addEventListener("click", function (e) {
      if (!a.duration) return;
      var r = track.getBoundingClientRect();
      var ratio = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
      a.currentTime = ratio * a.duration;
    });

    player.appendChild(btn);
    player.appendChild(time);
    player.appendChild(track);
    player.appendChild(dur);
    player.appendChild(a);
    wrap.appendChild(player);
    return wrap;
  }

  function clock(sec) {
    if (!isFinite(sec) || sec <= 0) return "0:00";
    var m = Math.floor(sec / 60);
    var s = Math.floor(sec % 60);
    return m + ":" + (s < 10 ? "0" + s : s);
  }

  // 中英对照原文里英文已在上方展示，这里只留中文译文，避免重复
  function zhBlock(text) {
    var lines = String(text || "").split(/\n+/).filter(function (l) {
      return /[\u4e00-\u9fff]/.test(l);
    });
    var wrap = el("div", "tr");
    wrap.appendChild(el("span", "tr-tag", "参考译文"));
    if (!lines.length) {
      wrap.appendChild(prose(String(text || "")));
      return wrap;
    }
    wrap.appendChild(prose(lines.join("\n\n")));
    return wrap;
  }

  function imageRow(path, tag) {
    var wrap = el("div", "figure");
    var img = el("img");
    img.src = mediaURL(path);
    img.alt = tag || "题目配图";
    img.loading = "lazy";
    img.addEventListener("click", function () { openLightbox(img.src); });
    wrap.appendChild(img);
    return wrap;
  }

  function prose(text, cls) {
    var box = el("div", "prose" + (cls ? " " + cls : ""));
    String(text == null ? "" : text).split(/\n+/).forEach(function (para) {
      var p = para.trim();
      if (p) box.appendChild(el("p", null, p));
    });
    if (!box.childNodes.length) box.appendChild(el("p", null, "—"));
    return box;
  }

  /* ------------------------------------------------------------ 简介：只说答案 */

  function answerOf(key, it, i) {
    // 返回 {n, main, sub:[], points:[], quote, pre, ok}
    // 简洁 = 照着念就能拿满分的版本：role 给完整句，picture 给要点 + 参考转述
    if (key === "choose") {
      var hit = (it.opts || []).filter(function (o) { return o.ok; })[0];
      return {
        n: it.n || String(i + 1),
        letter: it.a || "",
        main: hit ? hit.t : (it.at || ""),
        sub: it.note ? [it.note] : [],
        ok: true
      };
    }
    if (key === "role") {
      var full = it.full || it.a || "";
      var sub = [];
      if (it.a && it.a !== full) sub.push("简答：" + it.a);
      if (it.kw) sub.push("关键词：" + it.kw);
      return { n: it.n || String(i + 1), main: full, sub: sub, ok: true };
    }
    if (key === "picture") {
      var pts = (it.points || []).map(function (p) { return p[1]; }).filter(function (t) { return t; });
      return {
        n: "转述",
        main: "",
        sub: [],
        points: pts,
        quote: it.a || "",
        quoteLabel: pts.length ? "参考转述（照着说可拿满分）" : "参考转述",
        ok: true
      };
    }
    // 朗读 / 词汇短文：直接给原文，方便照着读
    return {
      n: key === "word" ? "背诵" : "朗读",
      main: it.a || "",
      sub: [],
      pre: true,
      ok: true
    };
  }

  function renderBrief(root, data) {
    var wrap = el("div", "brief");

    (data.sections || []).forEach(function (s) {
      var g = el("div", "brief-group");
      g.appendChild(el("h3", null, s.title));
      g.appendChild(el("div", "sect-rule"));

      s.items.forEach(function (it, i) {
        var a = answerOf(s.key, it, i);
        var row = el("div", "brief-item" + (a.ok ? "" : " no-answer"));
        var isNum = /^\d+$/.test(String(a.n || ""));
        row.appendChild(el("span", isNum ? "n" : "n tag", a.n));
        var body = el("div", "bd");
        if (a.points && a.points.length) {
          var pl = el("div", "points");
          a.points.forEach(function (t) {
            var line = el("div", "pt");
            line.appendChild(el("span", "pk", "·"));
            line.appendChild(document.createTextNode(t));
            pl.appendChild(line);
          });
          body.appendChild(pl);
        } else {
          var main = el("div", "a" + (a.pre ? " pre" : ""));
          if (a.letter) main.appendChild(el("span", "letter", a.letter + "."));
          main.appendChild(document.createTextNode(a.main || "—"));
          body.appendChild(main);
        }
        (a.sub || []).forEach(function (t) {
          if (t) body.appendChild(el("div", "sub", t));
        });
        if (a.quote) {
          var q = el("div", "quote");
          q.appendChild(el("div", "qlabel", a.quoteLabel || "参考转述"));
          q.appendChild(el("div", "qtext", a.quote));
          body.appendChild(q);
        }
        row.appendChild(body);
        g.appendChild(row);
      });

      wrap.appendChild(g);
    });

    root.appendChild(wrap);
  }

  function briefText() {
    var data = state.data;
    if (!data) return "";
    var out = ["试卷 " + data.id];
    (data.sections || []).forEach(function (s) {
      out.push("");
      out.push("【" + s.title + "】");
      s.items.forEach(function (it, i) {
        var a = answerOf(s.key, it, i);
        if (a.points && a.points.length) {
          out.push(a.n + "  要点");
          a.points.forEach(function (t, k) { out.push("  " + (k + 1) + ". " + t); });
          if (a.quote) out.push("  参考转述：" + a.quote);
          return;
        }
        var line = a.n + "  " + (a.letter ? a.letter + ". " : "") + (a.main || "");
        out.push(line);
        (a.sub || []).forEach(function (t) { if (t) out.push("    " + t); });
      });
    });
    return out.join("\n");
  }

  /* ------------------------------------------------------------ 数据 */

  function loadPapers(keepSelection) {
    return getJSON("/api/papers").then(function (d) {
      state.dir = d.root || "";
      $("curDir").textContent = state.dir;
      $("curDir").title = state.dir;
      state.papers = d.papers || [];
      if (!d.rootExists) {
        emptyDoc("数据目录不存在", state.dir + "　·　点右上「更改目录」重选");
      }
      if (keepSelection && state.current) {
        var still = state.papers.some(function (p) { return p.id === state.current; });
        if (!still) state.current = "";
      }
      if (!state.current && state.papers.length) {
        var last = localStorage.getItem(LAST_KEY);
        var pick = state.papers.some(function (p) { return p.id === last; }) ? last : state.papers[0].id;
        state.current = pick;
      }
      renderList();
      if (state.current) return selectPaper(state.current);
      if ($("doc").childNodes.length === 0) emptyDoc("选一套试卷", "← 左侧列表　·　↑↓ 切换　·　/ 搜索");
    }).catch(function (e) {
      emptyDoc("读不到试卷列表", String(e.message || e));
    });
  }

  function selectPaper(id) {
    if (!id) return;
    state.current = id;
    localStorage.setItem(LAST_KEY, id);
    renderList();
    if (state.mode === "brief") setRail(false);
    $("doc").setAttribute("aria-busy", "true");
    return getJSON("/api/paper?id=" + encodeURIComponent(id)).then(function (d) {
      state.data = d;
      $("doc").removeAttribute("aria-busy");
      renderDoc();
      window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
    }).catch(function (e) {
      $("doc").removeAttribute("aria-busy");
      emptyDoc("这套读不出来", String(e.message || e));
    });
  }

  /* ------------------------------------------------------------ 模式切换 */

  function setMode(mode) {
    state.mode = mode === "brief" ? "brief" : "full";
    localStorage.setItem(MODE_KEY, state.mode);
    document.documentElement.setAttribute("data-mode", state.mode);
    document.querySelectorAll("#modeSwitch button").forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-mode") === state.mode ? "true" : "false");
    });
    if (state.mode === "full") setRail(false);
    if (state.data) renderDoc();
  }

  /* 简洁模式的左栏抽屉：默认收起 */
  function setRail(open) {
    document.documentElement.classList.toggle("rail-open", !!open);
    var b = $("btnRail");
    if (b) {
      b.setAttribute("aria-expanded", open ? "true" : "false");
      b.textContent = open ? "收起" : "目录";
    }
  }

  /* ------------------------------------------------------------ 复制 / 下载 */

  function copyText(text, okMsg) {
    function done() { toast(okMsg || "已复制"); }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); done(); } catch (e) { toast("复制失败"); }
    document.body.removeChild(ta);
  }

  function download(name, text) {
    var blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }

  /* ------------------------------------------------------------ 图片放大 */

  function openLightbox(src) {
    $("lbImg").src = src;
    $("lightbox").hidden = false;
  }
  $("lightbox").addEventListener("click", function () {
    $("lightbox").hidden = true;
    $("lbImg").src = "";
  });

  /* ------------------------------------------------------------ 目录弹窗 */

  var mState = { path: "", parent: "", picked: "" };

  function openDirModal() {
    $("veil").hidden = false;
    mState.picked = "";
    browse(state.dir);
  }

  function closeDirModal() {
    $("veil").hidden = true;
  }

  function joinPath(base, name) {
    if (!base) return name;
    return base.replace(/[\\/]+$/, "") + (base.indexOf("\\") >= 0 ? "\\" : "/") + name;
  }

  function browse(path) {
    var url = "/api/dirs" + (path ? "?path=" + encodeURIComponent(path) : "");
    return getJSON(url).then(function (d) {
      mState.path = d.path || "";
      mState.parent = d.parent || "";
      $("mCur").textContent = state.dir || "—";
      $("mInput").value = mState.path;
      var list = $("mList");
      list.textContent = "";

      var dirs = d.dirs || [];
      if (!dirs.length) {
        var li = el("li");
        li.appendChild(el("div", "none", "这里没有子文件夹，可以直接用这个目录。"));
        list.appendChild(li);
      }

      dirs.forEach(function (one) {
        var li = el("li");
        var b = el("button");
        b.type = "button";
        b.appendChild(el("span", "n", one.name));
        if (one.isRoot) b.appendChild(el("span", "badge root", "数据目录"));
        else if (one.hasContent) b.appendChild(el("span", "badge", "试卷"));
        b.addEventListener("click", function () {
          if (one.hasContent || one.isRoot) {
            // 试卷目录本身不是数据目录，取它的上一层
            browse(one.isRoot ? joinPath(mState.path, one.name) : mState.path);
          } else {
            browse(joinPath(mState.path, one.name));
          }
        });
        b.addEventListener("dblclick", function () {
          mState.picked = joinPath(mState.path, one.name);
          $("mInput").value = mState.picked;
          useDir();
        });
        li.appendChild(b);
        list.appendChild(li);
      });

      $("mHint").textContent = "共 " + dirs.length + " 个子目录";
      return d;
    }).catch(function (e) {
      toast("打不开：" + (e.message || e));
    });
  }

  function useDir() {
    var target = ($("mInput").value || mState.path || "").trim();
    postJSON("/api/set-dir", { path: target }).then(function (d) {
      closeDirModal();
      toast("已切换数据目录");
      state.current = "";
      state.data = null;
      return loadPapers(false);
    }).catch(function (e) {
      toast(String(e.message || e));
    });
  }

  function resetDir() {
    postJSON("/api/reset-dir", {}).then(function () {
      closeDirModal();
      toast("已恢复默认目录");
      state.current = "";
      state.data = null;
      return loadPapers(false);
    }).catch(function (e) { toast(String(e.message || e)); });
  }

  /* ------------------------------------------------------------ 绑定 */

  function bind() {
    $("modeSwitch").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-mode]");
      if (b) setMode(b.getAttribute("data-mode"));
    });

    $("btnRefresh").addEventListener("click", function () {
      loadPapers(true).then(function () { toast("已刷新"); });
    });
    $("btnRail").addEventListener("click", function () {
      setRail(!document.documentElement.classList.contains("rail-open"));
    });
    // 简洁抽屉：点正文就收起
    $("doc").addEventListener("click", function () {
      if (document.documentElement.classList.contains("rail-open")) setRail(false);
    });
    $("btnChangeDir").addEventListener("click", openDirModal);
    $("btnOpenDir").addEventListener("click", function () {
      postJSON("/api/open-dir", {}).then(function () { toast("已在资源管理器打开"); })
        .catch(function (e) { toast(String(e.message || e)); });
    });

    $("search").addEventListener("input", function (e) {
      state.filter = e.target.value;
      renderList();
    });

    $("mUp").addEventListener("click", function () {
      if (mState.parent) browse(mState.parent);
    });
    $("mGo").addEventListener("click", function () {
      browse(($("mInput").value || "").trim());
    });
    $("mInput").addEventListener("keydown", function (e) {
      if (e.key === "Enter") browse(($("mInput").value || "").trim());
    });
    $("mUse").addEventListener("click", useDir);
    $("mCancel").addEventListener("click", closeDirModal);
    $("mReset").addEventListener("click", resetDir);
    $("veil").addEventListener("click", function (e) {
      if (e.target === $("veil")) closeDirModal();
    });

    document.addEventListener("keydown", function (e) {
      var tag = (e.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea") {
        if (e.key === "Escape") e.target.blur();
        return;
      }
      if (e.key === "/") {
        e.preventDefault();
        $("search").focus();
      } else if (e.key === "Escape") {
        closeDirModal();
        $("lightbox").hidden = true;
      } else if (e.key === "r" || e.key === "R") {
        loadPapers(true);
      } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        var list = visiblePapers();
        if (!list.length) return;
        e.preventDefault();
        var idx = list.findIndex(function (p) { return p.id === state.current; });
        var next = e.key === "ArrowDown" ? idx + 1 : idx - 1;
        if (next < 0) next = 0;
        if (next > list.length - 1) next = list.length - 1;
        if (list[next] && list[next].id !== state.current) selectPaper(list[next].id);
      } else if (e.key === "b" || e.key === "B") {
        setMode(state.mode === "brief" ? "full" : "brief");
      }
    });
  }

  /* ------------------------------------------------------------ boot */

  function boot() {
    document.documentElement.setAttribute("data-mode", state.mode);
    document.querySelectorAll("#modeSwitch button").forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-mode") === state.mode ? "true" : "false");
    });
    bind();
    loadPapers(false);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
