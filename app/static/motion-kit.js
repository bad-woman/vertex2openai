/* =====================================================================
   agentplatform2api · Motion Kit Core Engine (100% Offline, Zero CDN)
   NumberFlow Digit Reel, Segmented Control Slider, FLIP Reorder,
   Three-State Micro-Interaction Buttons, Mobile-Safe Pointer Sortable
   & Desktop Liquid Glass Specular Micro-Light
   ===================================================================== */
(function (global) {
  "use strict";

  const reducedMotionMQ =
    typeof global.matchMedia === "function"
      ? global.matchMedia("(prefers-reduced-motion: reduce)")
      : null;

  /* ── 1. Global Animation Gate ── */
  function shouldAnimate() {
    if (reducedMotionMQ && reducedMotionMQ.matches) return false;
    const root = document.documentElement;
    if (root && root.getAttribute("data-fx-paused") === "1") return false;
    if (document.hidden) return false;
    return true;
  }

  /* ── 2. Pure-JS Cubic Bezier Solver (Newton-Raphson + Binary Subdivision) ── */
  function cubicBezier(x1, y1, x2, y2) {
    if (x1 === y1 && x2 === y2) {
      return function linearEase(t) {
        if (t <= 0) return 0;
        if (t >= 1) return 1;
        return t;
      };
    }

    const ax = 1 - 3 * x2 + 3 * x1;
    const bx = 3 * x2 - 6 * x1;
    const cx = 3 * x1;
    const ay = 1 - 3 * y2 + 3 * y1;
    const by = 3 * y2 - 6 * y1;
    const cy = 3 * y1;

    function sampleX(u) { return ((ax * u + bx) * u + cx) * u; }
    function sampleY(u) { return ((ay * u + by) * u + cy) * u; }
    function slopeX(u) { return (3 * ax * u + 2 * bx) * u + cx; }

    function solveCurveX(x) {
      let u = x;
      for (let i = 0; i < 6; i++) {
        const err = sampleX(u) - x;
        if (Math.abs(err) < 1e-7) return u;
        const slope = slopeX(u);
        if (Math.abs(slope) < 1e-6) break;
        u -= err / slope;
        if (u < 0 || u > 1) break;
      }
      let lo = 0;
      let hi = 1;
      u = x;
      for (let i = 0; i < 14; i++) {
        const err = sampleX(u) - x;
        if (Math.abs(err) < 1e-7 || hi - lo < 1e-7) break;
        if (err > 0) hi = u;
        else lo = u;
        u = 0.5 * (lo + hi);
      }
      return u;
    }

    return function bezierEase(t) {
      if (t <= 0) return 0;
      if (t >= 1) return 1;
      return sampleY(solveCurveX(t));
    };
  }

  /* ── Helpers ── */
  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* ── 3. NumberFlow-Style Rolling Digit Reel ── */
  let digitTemplateEl = null;

  function getDigitTemplate() {
    if (digitTemplateEl) return digitTemplateEl;
    const wrap = document.createElement("span");
    wrap.className = "nr-digit";
    const strip = document.createElement("span");
    strip.className = "nr-strip";
    for (let d = 0; d <= 9; d++) {
      const cell = document.createElement("span");
      cell.className = "nr-d";
      cell.textContent = String(d);
      strip.appendChild(cell);
    }
    wrap.appendChild(strip);
    digitTemplateEl = wrap;
    return digitTemplateEl;
  }

  function createDigitNode(digit, noTransition) {
    const node = getDigitTemplate().cloneNode(true);
    const strip = node.firstChild;
    if (noTransition) strip.style.transition = "none";
    strip.style.transform = "translate3d(0, " + (-digit * 10) + "%, 0)";
    strip.dataset.digit = String(digit);
    return node;
  }

  function createSepNode(ch) {
    const span = document.createElement("span");
    span.className = "nr-sep";
    span.textContent = ch === " " ? "\u00A0" : ch;
    return span;
  }

  function isDigitChar(ch) {
    const code = ch.charCodeAt(0);
    return code >= 48 && code <= 57;
  }

  function buildPattern(str) {
    let out = "";
    for (let i = 0; i < str.length; i++) {
      out += isDigitChar(str[i]) ? "#" : "S";
    }
    return out;
  }

  function extractDigits(str) {
    const out = [];
    if (!str) return out;
    for (let i = 0; i < str.length; i++) {
      if (isDigitChar(str[i])) out.push(str.charCodeAt(i) - 48);
    }
    return out;
  }

  function updateRollingNumber(el, nextText, opts) {
    if (!el) return;
    const text = String(nextText == null ? "" : nextText);
    const hasDigits = /\d/.test(text);
    const prevText = typeof el._nrText === "string" ? el._nrText : null;
    const existingRoot = el.querySelector(":scope > .nr-root") || el.querySelector(".nr-root");

    if (
      prevText === text &&
      el._nrRendered &&
      ((hasDigits && existingRoot) || (!hasDigits && el.textContent === text))
    ) {
      return;
    }

    if (el._nrRaf) {
      cancelAnimationFrame(el._nrRaf);
      el._nrRaf = 0;
    }

    el.setAttribute("aria-label", text);

    const hadSkeleton = Boolean(el.querySelector(".skel-val"));
    const prevHadDigits = Boolean(prevText && /\d/.test(prevText));
    const isInstant = Boolean(
      (opts && opts.instant) ||
        !shouldAnimate() ||
        !hasDigits ||
        prevText === null ||
        !prevHadDigits ||
        hadSkeleton ||
        text.length > 24
    );

    if (!hasDigits || text.length > 24) {
      el.textContent = text;
      el._nrText = text;
      el._nrPattern = null;
      el._nrRendered = true;
      return;
    }

    const nextPattern = buildPattern(text);

    /* Fast path: reuse existing DOM nodes when character pattern matches */
    if (
      existingRoot &&
      el._nrPattern === nextPattern &&
      existingRoot.children.length === text.length
    ) {
      const srNode = el.querySelector(":scope > .sr-only");
      if (srNode) srNode.textContent = text;

      const changedInstantStrips = [];
      for (let i = 0; i < text.length; i++) {
        const ch = text[i];
        const child = existingRoot.children[i];
        if (isDigitChar(ch)) {
          const d = ch.charCodeAt(0) - 48;
          const strip = child.firstChild;
          if (strip && strip.dataset.digit !== String(d)) {
            if (isInstant) {
              strip.style.transition = "none";
              changedInstantStrips.push(strip);
            }
            strip.style.transform = "translate3d(0, " + (-d * 10) + "%, 0)";
            strip.dataset.digit = String(d);
          }
        } else {
          const displayCh = ch === " " ? "\u00A0" : ch;
          if (child.textContent !== displayCh) child.textContent = displayCh;
        }
      }

      if (changedInstantStrips.length > 0) {
        void existingRoot.offsetWidth;
        for (let i = 0; i < changedInstantStrips.length; i++) {
          changedInstantStrips[i].style.transition = "";
        }
      }

      el._nrText = text;
      el._nrRendered = true;
      return;
    }

    /* Rebuild path: initial render or digit count / separator pattern changed */
    const prevDigits = extractDigits(prevText);
    const nextDigits = extractDigits(text);
    const root = document.createElement("span");
    root.className = "nr-root";
    root.setAttribute("aria-hidden", "true");

    const pendingMoves = [];
    let digitCursor = 0;

    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (isDigitChar(ch)) {
        const targetD = ch.charCodeAt(0) - 48;
        if (isInstant) {
          root.appendChild(createDigitNode(targetD, false));
        } else {
          const fromRight = nextDigits.length - 1 - digitCursor;
          const prevIdx = prevDigits.length - 1 - fromRight;
          const startD = prevIdx >= 0 ? prevDigits[prevIdx] : 0;
          const node = createDigitNode(startD, true);
          root.appendChild(node);
          if (startD !== targetD) {
            pendingMoves.push({ strip: node.firstChild, targetD });
          } else {
            node.firstChild.style.transition = "";
          }
        }
        digitCursor++;
      } else {
        root.appendChild(createSepNode(ch));
      }
    }

    const sr = document.createElement("span");
    sr.className = "sr-only";
    sr.textContent = text;

    el.textContent = "";
    el.appendChild(sr);
    el.appendChild(root);

    if (pendingMoves.length > 0) {
      /* Flush starting positions once, re-enable transitions, then roll on next frame */
      void root.offsetWidth;
      for (let i = 0; i < pendingMoves.length; i++) {
        pendingMoves[i].strip.style.transition = "";
      }
      el._nrRaf = requestAnimationFrame(function () {
        el._nrRaf = 0;
        for (let i = 0; i < pendingMoves.length; i++) {
          const move = pendingMoves[i];
          move.strip.style.transform = "translate3d(0, " + (-move.targetD * 10) + "%, 0)";
          move.strip.dataset.digit = String(move.targetD);
        }
      });
    }

    el._nrText = text;
    el._nrPattern = nextPattern;
    el._nrRendered = true;
  }

  /* ── 4. Segmented Control Sliding Pill ── */
  const observedSegs = new WeakSet();
  let segResizeObserver = null;
  let segWindowBound = false;
  let segResizeRaf = 0;

  function ensureSegResizeObserver() {
    if (!segResizeObserver && typeof global.ResizeObserver === "function") {
      segResizeObserver = new global.ResizeObserver(function (entries) {
        for (let i = 0; i < entries.length; i++) {
          const seg = entries[i].target;
          if (seg && seg.isConnected && seg.offsetWidth > 0) {
            syncSegmented(seg, { instant: !seg._segMeasured });
          }
        }
      });
    }
    if (!segWindowBound) {
      segWindowBound = true;
      const onViewportResize = function () {
        if (segResizeRaf) return;
        segResizeRaf = requestAnimationFrame(function () {
          segResizeRaf = 0;
          syncAllSegmented({ instant: true });
        });
      };
      global.addEventListener("resize", onViewportResize, { passive: true });
      global.addEventListener("orientationchange", onViewportResize, { passive: true });
      if (document.fonts && document.fonts.ready && typeof document.fonts.ready.then === "function") {
        document.fonts.ready.then(function () {
          syncAllSegmented({ instant: true });
        });
      }
    }
  }

  function ensureSegSlider(segEl) {
    let slider =
      segEl.firstElementChild && segEl.firstElementChild.classList.contains("seg-slider")
        ? segEl.firstElementChild
        : segEl.querySelector(":scope > .seg-slider");
    if (!slider) {
      slider = document.createElement("span");
      slider.className = "seg-slider";
      slider.setAttribute("aria-hidden", "true");
      segEl.insertBefore(slider, segEl.firstChild);
    }
    if (!segEl.classList.contains("has-slider")) {
      segEl.classList.add("has-slider");
    }
    ensureSegResizeObserver();
    if (segResizeObserver && !observedSegs.has(segEl)) {
      observedSegs.add(segEl);
      segResizeObserver.observe(segEl);
    }
    return slider;
  }

  function applySliderGeom(segEl, slider, x, y, w, h) {
    segEl.style.setProperty("--seg-x", x + "px");
    segEl.style.setProperty("--seg-y", y + "px");
    segEl.style.setProperty("--seg-w", w + "px");
    segEl.style.setProperty("--seg-h", h + "px");
    slider.style.transform = "translate3d(" + x + "px, " + y + "px, 0)";
    slider.style.width = w + "px";
    slider.style.height = h + "px";
    slider.style.opacity = "1";
  }

  function syncSegmented(segEl, opts) {
    if (!segEl || !(segEl instanceof Element)) return;
    const slider = ensureSegSlider(segEl);
    const activeBtn =
      segEl.querySelector(":scope > .seg-btn.active") ||
      segEl.querySelector(".seg-btn.active");

    if (!activeBtn) {
      slider.style.opacity = "0";
      return;
    }
    if (segEl.offsetWidth === 0 || activeBtn.offsetWidth === 0) {
      return;
    }

    let x, y, w, h;
    if (activeBtn.offsetParent === segEl) {
      x = activeBtn.offsetLeft;
      y = activeBtn.offsetTop;
      w = activeBtn.offsetWidth;
      h = activeBtn.offsetHeight;
    } else {
      const segRect = segEl.getBoundingClientRect();
      const btnRect = activeBtn.getBoundingClientRect();
      x = Math.round(btnRect.left - segRect.left - segEl.clientLeft);
      y = Math.round(btnRect.top - segRect.top - segEl.clientTop);
      w = Math.round(btnRect.width);
      h = Math.round(btnRect.height);
    }

    const instant = Boolean((opts && opts.instant) || !segEl._segMeasured || !shouldAnimate());

    if (segEl._segNoAnimRaf) {
      cancelAnimationFrame(segEl._segNoAnimRaf);
      segEl._segNoAnimRaf = 0;
    }

    if (instant) {
      slider.classList.add("no-anim");
      slider.style.transition = "none";
      applySliderGeom(segEl, slider, x, y, w, h);
      void slider.offsetWidth;
      segEl._segMeasured = true;
      segEl._segNoAnimRaf = requestAnimationFrame(function () {
        segEl._segNoAnimRaf = 0;
        slider.style.transition = "";
        slider.classList.remove("no-anim");
      });
    } else {
      slider.style.transition = "";
      slider.classList.remove("no-anim");
      applySliderGeom(segEl, slider, x, y, w, h);
      segEl._segMeasured = true;
    }
  }

  function initSegmentedControls(root) {
    const scope = root && typeof root.querySelectorAll === "function" ? root : document;
    ensureSegResizeObserver();
    const list = scope.querySelectorAll(".segmented");
    for (let i = 0; i < list.length; i++) {
      syncSegmented(list[i], { instant: true });
    }
  }

  function syncAllSegmented(opts) {
    const list = document.querySelectorAll(".segmented");
    for (let i = 0; i < list.length; i++) {
      syncSegmented(list[i], opts);
    }
  }

  /* ── 5. Lightweight GPU-Only FLIP Reorder ── */
  function flipReorder(containerEl, itemSelector, keyFn, mutateDomFn, opts) {
    if (typeof mutateDomFn !== "function") return;
    if (!containerEl || !shouldAnimate()) {
      mutateDomFn();
      return;
    }

    const maxItems = (opts && Number(opts.maxItems)) || 32;
    const dur = (opts && Number(opts.duration)) || 280;

    /* First: capture current visual top positions */
    const oldNodes = containerEl.querySelectorAll(itemSelector);
    const oldTops = new Map();
    const oldCount = Math.min(oldNodes.length, maxItems);
    for (let i = 0; i < oldCount; i++) {
      const el = oldNodes[i];
      const key = typeof keyFn === "function" ? keyFn(el) : null;
      if (key != null) {
        oldTops.set(String(key), el.getBoundingClientRect().top);
      }
    }

    /* Mutate DOM */
    mutateDomFn();

    if (oldTops.size === 0) return;

    /* Last: clean any interrupted FLIP on reused nodes, then measure new positions */
    const newNodes = containerEl.querySelectorAll(itemSelector);
    const newCount = Math.min(newNodes.length, maxItems);
    for (let i = 0; i < newCount; i++) {
      if (typeof newNodes[i]._flipCleanup === "function") {
        newNodes[i]._flipCleanup();
      }
    }

    const moving = [];
    for (let i = 0; i < newCount; i++) {
      const el = newNodes[i];
      const key = typeof keyFn === "function" ? keyFn(el) : null;
      if (key == null) continue;
      const oldTop = oldTops.get(String(key));
      if (oldTop == null) continue;
      const newTop = el.getBoundingClientRect().top;
      const dy = oldTop - newTop;
      if (Math.abs(dy) >= 1) {
        moving.push({ el, dy });
      }
    }

    if (moving.length === 0) return;

    /* Invert: batch-write starting transforms */
    for (let i = 0; i < moving.length; i++) {
      const item = moving[i];
      item.el.style.transition = "none";
      item.el.style.transform = "translate3d(0, " + item.dy.toFixed(2) + "px, 0)";
    }

    /* Single reflow, then Play */
    void containerEl.offsetHeight;
    const transitionValue =
      "transform " + dur + "ms var(--ease-spring, var(--ease-theme, cubic-bezier(0.22, 1, 0.36, 1)))";

    for (let i = 0; i < moving.length; i++) {
      const el = moving[i].el;
      let timerId = 0;
      const cleanup = function () {
        if (timerId) {
          clearTimeout(timerId);
          timerId = 0;
        }
        el.removeEventListener("transitionend", onEnd);
        el.style.transition = "";
        el.style.transform = "";
        if (el._flipCleanup === cleanup) el._flipCleanup = null;
      };
      const onEnd = function (ev) {
        if (ev.target === el && ev.propertyName === "transform") {
          cleanup();
        }
      };
      el._flipCleanup = cleanup;
      el.addEventListener("transitionend", onEnd);
      timerId = setTimeout(cleanup, dur + 80);
      el.style.transition = transitionValue;
      el.style.transform = "translate3d(0, 0, 0)";
    }
  }

  /* ── 5b. Collapsible Drawer Inert Sync (Closes Transition Focus-Leak Window) ── */
  function setDrawerInert(el, collapsed) {
    if (!el || !(el instanceof Element)) return;
    const isCollapsed = Boolean(collapsed);
    if (
      isCollapsed &&
      document.activeElement &&
      el.contains(document.activeElement) &&
      typeof document.activeElement.blur === "function"
    ) {
      try {
        document.activeElement.blur();
      } catch (_) {}
    }
    try {
      if ("inert" in el) {
        el.inert = isCollapsed;
      }
    } catch (_) {}
    if (isCollapsed) {
      el.setAttribute("inert", "");
    } else {
      el.removeAttribute("inert");
    }
  }

  /* ── 6. Three-State Micro-Interaction Buttons ── */
  const CHECK_SVG =
    '<svg class="btn-check-svg" aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path class="btn-check-path" d="M5 13l4 4L19 7"/></svg>';
  const ERR_SVG =
    '<svg class="btn-err-svg" aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>';

  function clearBtnStateNodes(btn) {
    const holder = btn._mkOrigHolder;
    if (holder && holder.parentNode === btn) {
      let node = btn.firstChild;
      while (node) {
        const next = node.nextSibling;
        if (node !== holder) btn.removeChild(node);
        node = next;
      }
    } else {
      btn.innerHTML = "";
    }
  }

  function appendBtnStateHtml(btn, html) {
    clearBtnStateNodes(btn);
    if (btn._mkOrigHolder && btn._mkOrigHolder.parentNode === btn) {
      btn.insertAdjacentHTML("beforeend", html);
    } else {
      btn.innerHTML = html;
    }
  }

  function setButtonState(btn, state, opts) {
    if (!btn || !(btn instanceof Element)) return;

    if (btn._mkTimer) {
      clearTimeout(btn._mkTimer);
      btn._mkTimer = 0;
    }

    const nextState = state || "idle";
    const isIconOnly = btn.classList.contains("btn-icon");

    if (nextState === "idle") {
      btn.classList.remove("btn-state-loading", "btn-state-done", "btn-state-error");
      btn.removeAttribute("aria-busy");
      if (btn._mkSaved) {
        if (btn._mkOrigHolder && btn._mkOrigHolder.parentNode === btn) {
          clearBtnStateNodes(btn);
          const frag = document.createDocumentFragment();
          while (btn._mkOrigHolder.firstChild) {
            frag.appendChild(btn._mkOrigHolder.firstChild);
          }
          btn.removeChild(btn._mkOrigHolder);
          btn.appendChild(frag);
          btn._mkOrigHolder = null;
        } else {
          btn.innerHTML = btn._mkOrigHtml;
        }
        if (btn._mkOrigAriaLabel === null) {
          btn.removeAttribute("aria-label");
        } else {
          btn.setAttribute("aria-label", btn._mkOrigAriaLabel);
        }
        btn.disabled = btn._mkOrigDisabled;
        btn.style.minWidth = btn._mkOrigMinWidth || "";
        btn._mkSaved = false;
        btn._mkWidthLocked = false;
      }
      return;
    }

    if (!btn._mkSaved) {
      btn._mkOrigHtml = btn.innerHTML;
      btn._mkOrigAriaLabel = btn.getAttribute("aria-label");
      btn._mkOrigDisabled = Boolean(btn.disabled);
      btn._mkOrigMinWidth = btn.style.minWidth;

      /* Lock width before mutating label so neighboring buttons never shift */
      if (!isIconOnly) {
        const rect = btn.getBoundingClientRect();
        if (rect.width > 0) {
          btn.style.minWidth = Math.ceil(rect.width) + "px";
          btn._mkWidthLocked = true;
        }
      }

      /* Preserve live child elements if any descendant carries an id (e.g. #btnScopeSaveText) */
      if (btn.querySelector("[id]")) {
        const holder = document.createElement("span");
        holder.className = "btn-mk-orig";
        holder.style.display = "none";
        holder.setAttribute("aria-hidden", "true");
        while (btn.firstChild) {
          holder.appendChild(btn.firstChild);
        }
        btn.appendChild(holder);
        btn._mkOrigHolder = holder;
      } else {
        btn._mkOrigHolder = null;
      }

      btn._mkSaved = true;
    }

    const labelText = opts && opts.label ? String(opts.label) : "";
    const labelHtml =
      !isIconOnly && labelText
        ? '<span class="btn-state-label">' + escHtml(labelText) + "</span>"
        : "";

    if (nextState === "loading") {
      btn.classList.remove("btn-state-done", "btn-state-error");
      btn.classList.add("btn-state-loading");
      btn.disabled = true;
      btn.setAttribute("aria-busy", "true");
      if (isIconOnly && labelText) btn.setAttribute("aria-label", labelText);
      appendBtnStateHtml(btn, '<span class="btn-spinner" aria-hidden="true"></span>' + labelHtml);
      return;
    }

    if (nextState === "done") {
      btn.classList.remove("btn-state-loading", "btn-state-error");
      btn.classList.add("btn-state-done");
      btn.removeAttribute("aria-busy");
      btn.disabled = false;
      if (isIconOnly && labelText) btn.setAttribute("aria-label", labelText);
      appendBtnStateHtml(btn, CHECK_SVG + labelHtml);
      const onRestore = opts && typeof opts.onRestore === "function" ? opts.onRestore : null;
      const duration =
        opts && typeof opts.duration === "number" && Number.isFinite(opts.duration)
          ? opts.duration
          : 1400;
      if (duration > 0) {
        btn._mkTimer = setTimeout(function () {
          btn._mkTimer = 0;
          setButtonState(btn, "idle");
          if (onRestore) {
            try {
              onRestore(btn);
            } catch (_) {}
          }
        }, duration);
      }
      return;
    }

    if (nextState === "error") {
      btn.classList.remove("btn-state-loading", "btn-state-done");
      btn.classList.add("btn-state-error");
      btn.removeAttribute("aria-busy");
      btn.disabled = false;
      if (isIconOnly && labelText) btn.setAttribute("aria-label", labelText);
      appendBtnStateHtml(btn, ERR_SVG + labelHtml);
      const onRestore = opts && typeof opts.onRestore === "function" ? opts.onRestore : null;
      const duration =
        opts && typeof opts.duration === "number" && Number.isFinite(opts.duration)
          ? opts.duration
          : 1800;
      if (duration > 0) {
        btn._mkTimer = setTimeout(function () {
          btn._mkTimer = 0;
          setButtonState(btn, "idle");
          if (onRestore) {
            try {
              onRestore(btn);
            } catch (_) {}
          }
        }, duration);
      }
    }
  }

  function flashButtonDone(btn, opts) {
    setButtonState(btn, "done", opts);
  }

  /* ── 7. Mobile-Safe Pointer Sortable List (Zero Scroll Hijack + Live FLIP) ── */
  const sortableRegistry = new WeakMap();

  function clearSiblingFlip(el) {
    if (el._sortFlipTimer) {
      clearTimeout(el._sortFlipTimer);
      el._sortFlipTimer = 0;
    }
    if (el._sortFlipEnd) {
      el.removeEventListener("transitionend", el._sortFlipEnd);
      el._sortFlipEnd = null;
    }
    el.classList.remove("sort-item-moving");
    el.style.transition = "";
    el.style.transform = "";
  }

  function bindSortableList(containerEl, opts) {
    if (!containerEl || !(containerEl instanceof Element) || !opts) return;

    const existing = sortableRegistry.get(containerEl);
    if (existing) {
      existing.opts = opts;
      return;
    }

    const record = {
      opts: opts,
      activeDrag: null,
      flushPendingSettle: null
    };

    function onPointerDown(e) {
      /* Primary button / primary touch only (still allows synthetic PointerEvents in tests) */
      if (e.isPrimary === false && e.isTrusted) return;
      if (e.pointerType === "mouse" && e.button !== 0) return;

      const curOpts = record.opts || {};
      const handleSelector = curOpts.handleSelector || ".drag-handle";
      const itemSelector = curOpts.itemSelector;
      if (!itemSelector) return;

      const target = e.target;
      if (!target || typeof target.closest !== "function") return;
      const handle = target.closest(handleSelector);
      if (!handle || !containerEl.contains(handle)) return;

      /* If previous drop is still settling, flush it synchronously before starting new drag */
      if (typeof record.flushPendingSettle === "function") {
        record.flushPendingSettle();
      }
      if (record.activeDrag) return;

      const items = Array.from(containerEl.querySelectorAll(itemSelector));
      if (items.length < 2) return;

      let draggedEl = null;
      let fromIdx = -1;
      for (let i = 0; i < items.length; i++) {
        if (items[i] === handle || items[i].contains(handle)) {
          draggedEl = items[i];
          fromIdx = i;
          break;
        }
      }
      if (!draggedEl || fromIdx < 0) return;

      /* Blur focused inputs so mobile soft keyboards close before drag starts */
      if (document.activeElement && document.activeElement.blur) {
        try {
          document.activeElement.blur();
        } catch (_) {}
      }

      /* Prevent touch scrolling / text selection ONLY once handle is gripped */
      e.preventDefault();
      try {
        handle.setPointerCapture(e.pointerId);
      } catch (_) {}

      const parent = draggedEl.parentNode;
      const origOrder = items.slice();
      const pointerId = e.pointerId;
      let pointerClientY = e.clientY;
      let currentIdx = fromIdx;
      let currentTranslateY = 0;
      let rafId = 0;
      let settled = false;

      function getScrollY() {
        return global.scrollY || document.documentElement.scrollTop || 0;
      }

      function measureSlots() {
        const sy = getScrollY();
        const out = [];
        for (let i = 0; i < items.length; i++) {
          const r = items[i].getBoundingClientRect();
          out.push({ el: items[i], natDocTop: r.top + sy, height: r.height });
        }
        return out;
      }

      /* Clean any stale transforms before taking baseline slot metrics */
      for (let i = 0; i < items.length; i++) {
        clearSiblingFlip(items[i]);
      }
      let slots = measureSlots();
      const grabOffsetY = pointerClientY - (slots[fromIdx].natDocTop - getScrollY());

      if (document.body) document.body.classList.add("mk-dragging");
      containerEl.classList.add("is-sorting");
      draggedEl.classList.add("is-dragging");
      draggedEl.style.willChange = "transform";

      function moveToSlot(targetIdx) {
        if (targetIdx === currentIdx || targetIdx < 0 || targetIdx >= items.length) return;

        /* First: snapshot current visual top of all siblings */
        const oldSiblingTops = new Map();
        for (let i = 0; i < items.length; i++) {
          if (items[i] !== draggedEl) {
            oldSiblingTops.set(items[i], items[i].getBoundingClientRect().top);
          }
        }

        /* Temporarily clear inline transforms to read true post-move natural rects */
        for (let i = 0; i < items.length; i++) {
          if (items[i] !== draggedEl) {
            clearSiblingFlip(items[i]);
          }
        }
        draggedEl.style.transform = "";

        /* Reorder draggedEl in DOM relative to matched sortable items */
        if (targetIdx < currentIdx) {
          parent.insertBefore(draggedEl, items[targetIdx]);
        } else {
          parent.insertBefore(draggedEl, items[targetIdx].nextSibling);
        }
        const movedItem = items.splice(currentIdx, 1)[0];
        items.splice(targetIdx, 0, movedItem);
        currentIdx = targetIdx;

        /* Refresh natural slot metrics */
        const sy = getScrollY();
        slots = measureSlots();

        /* Re-glue dragged item directly under pointer with zero jump */
        currentTranslateY = pointerClientY - grabOffsetY - (slots[currentIdx].natDocTop - sy);
        draggedEl.style.transform = "translate3d(0, " + currentTranslateY.toFixed(2) + "px, 0)";

        /* Invert + Play siblings via GPU-only FLIP */
        if (!shouldAnimate()) return;
        const flipList = [];
        for (let i = 0; i < items.length; i++) {
          const sib = items[i];
          if (sib === draggedEl) continue;
          const oldTop = oldSiblingTops.get(sib);
          if (oldTop == null) continue;
          const newTop = slots[i].natDocTop - sy;
          const sdy = oldTop - newTop;
          if (Math.abs(sdy) >= 0.5) {
            sib.style.transition = "none";
            sib.style.transform = "translate3d(0, " + sdy.toFixed(2) + "px, 0)";
            sib.classList.add("sort-item-moving");
            flipList.push(sib);
          }
        }

        if (flipList.length === 0) return;
        void containerEl.offsetHeight;
        const sibTrans =
          "transform 220ms var(--ease-spring, var(--ease-enter, cubic-bezier(0.22, 1, 0.36, 1)))";
        for (let i = 0; i < flipList.length; i++) {
          const sib = flipList[i];
          const onSibEnd = function (ev) {
            if (ev.target === sib && ev.propertyName === "transform") {
              clearSiblingFlip(sib);
            }
          };
          sib._sortFlipEnd = onSibEnd;
          sib.addEventListener("transitionend", onSibEnd);
          sib._sortFlipTimer = setTimeout(function () {
            clearSiblingFlip(sib);
          }, 280);
          sib.style.transition = sibTrans;
          sib.style.transform = "translate3d(0, 0, 0)";
        }
      }

      function applyDragPosition() {
        const sy = getScrollY();
        const desiredTop = pointerClientY - grabOffsetY;
        const draggedSlot = slots[currentIdx];
        currentTranslateY = desiredTop - (draggedSlot.natDocTop - sy);
        draggedEl.style.transform = "translate3d(0, " + currentTranslateY.toFixed(2) + "px, 0)";

        const visualCenterY = desiredTop + draggedSlot.height * 0.5;
        let targetIdx = currentIdx;

        /* Check downward swap */
        for (let i = currentIdx + 1; i < slots.length; i++) {
          const mid = slots[i].natDocTop - sy + slots[i].height * 0.5;
          if (visualCenterY > mid) {
            targetIdx = i;
          } else {
            break;
          }
        }
        /* Check upward swap */
        if (targetIdx === currentIdx) {
          for (let i = currentIdx - 1; i >= 0; i--) {
            const mid = slots[i].natDocTop - sy + slots[i].height * 0.5;
            if (visualCenterY < mid) {
              targetIdx = i;
            } else {
              break;
            }
          }
        }

        if (targetIdx !== currentIdx) {
          moveToSlot(targetIdx);
        }
      }

      function measureChromeInsets(vh) {
        let topInset = 0;
        let bottomInset = 0;
        const topBar = document.querySelector(".mobile-topbar");
        if (topBar) {
          const st = global.getComputedStyle(topBar);
          if (st.display !== "none" && st.visibility !== "hidden") {
            const r = topBar.getBoundingClientRect();
            if (r.height > 0 && r.bottom > 0 && r.top <= 4) {
              topInset = Math.max(topInset, Math.min(r.bottom, vh * 0.4));
            }
          }
        }
        const bottomSelectors = [".mobile-bottom-nav", ".dirty-bar-wrap.show"];
        for (let i = 0; i < bottomSelectors.length; i++) {
          const el = document.querySelector(bottomSelectors[i]);
          if (!el) continue;
          const st = global.getComputedStyle(el);
          if (
            st.display === "none" ||
            st.visibility === "hidden" ||
            parseFloat(st.opacity) === 0
          ) {
            continue;
          }
          const r = el.getBoundingClientRect();
          if (r.height > 0 && r.top < vh && r.bottom > 0) {
            const occupied = vh - r.top;
            if (occupied > 0) {
              bottomInset = Math.max(bottomInset, Math.min(occupied, vh * 0.45));
            }
          }
        }
        return { topInset: topInset, bottomInset: bottomInset };
      }

      function stepAutoScroll() {
        const vh = global.innerHeight || document.documentElement.clientHeight || 0;
        if (vh <= 0) return false;
        const insets = measureChromeInsets(vh);
        const usableH = Math.max(0, vh - insets.topInset - insets.bottomInset);
        const band = usableH > 0 ? Math.min(48, Math.max(16, Math.floor(usableH * 0.35))) : 48;
        const topZone = insets.topInset + band;
        const bottomZone = vh - insets.bottomInset - band;
        if (pointerClientY < topZone) {
          const sy = getScrollY();
          if (sy > 0) {
            const ratio = Math.min(1.5, Math.max(0.15, (topZone - pointerClientY) / band));
            const speed = Math.max(2, Math.ceil(ratio * 12));
            global.scrollBy(0, -speed);
            return true;
          }
        } else if (pointerClientY > bottomZone) {
          const maxScroll =
            Math.max(0, (document.documentElement.scrollHeight || 0) - vh);
          const sy = getScrollY();
          if (sy < maxScroll) {
            const ratio = Math.min(1.5, Math.max(0.15, (pointerClientY - bottomZone) / band));
            const speed = Math.max(2, Math.ceil(ratio * 12));
            global.scrollBy(0, speed);
            return true;
          }
        }
        return false;
      }

      function tick() {
        rafId = 0;
        if (settled) return;
        try {
          const scrolled = stepAutoScroll();
          applyDragPosition();
          if (scrolled) {
            rafId = requestAnimationFrame(tick);
          }
        } catch (_) {
          cancelDrag();
        }
      }

      function scheduleTick() {
        if (!rafId && !settled) {
          rafId = requestAnimationFrame(tick);
        }
      }

      function detachDragListeners() {
        if (rafId) {
          cancelAnimationFrame(rafId);
          rafId = 0;
        }
        global.removeEventListener("pointermove", onPointerMove);
        global.removeEventListener("pointerup", onPointerUp);
        global.removeEventListener("pointercancel", onPointerCancel);
        global.removeEventListener("keydown", onKeyDown);
        global.removeEventListener("blur", onWindowBlur);
        global.removeEventListener("touchmove", onActiveTouchMove);
        try {
          handle.releasePointerCapture(pointerId);
        } catch (_) {}
      }

      function cleanupStyles() {
        for (let i = 0; i < items.length; i++) {
          clearSiblingFlip(items[i]);
        }
        draggedEl.classList.remove("is-dragging");
        draggedEl.style.transition = "";
        draggedEl.style.transform = "";
        draggedEl.style.willChange = "";
        containerEl.classList.remove("is-sorting");
        if (document.body) document.body.classList.remove("mk-dragging");
      }

      function restoreOriginalOrder() {
        if (currentIdx === fromIdx || !parent) return;
        if (fromIdx === 0 && origOrder.length > 1 && origOrder[1].parentNode === parent) {
          parent.insertBefore(draggedEl, origOrder[1]);
        } else if (
          fromIdx > 0 &&
          origOrder[fromIdx - 1] &&
          origOrder[fromIdx - 1].parentNode === parent
        ) {
          parent.insertBefore(draggedEl, origOrder[fromIdx - 1].nextSibling);
        }
      }

      function cancelDrag() {
        if (settled) return;
        settled = true;
        record.activeDrag = null;
        detachDragListeners();
        cleanupStyles();
        restoreOriginalOrder();
      }

      function finishDrop() {
        if (settled) return;
        settled = true;
        detachDragListeners();

        const finalFrom = fromIdx;
        const finalTo = currentIdx;
        let settleDone = false;
        let settleTimer = 0;

        function finalize() {
          if (settleDone) return;
          settleDone = true;
          if (settleTimer) {
            clearTimeout(settleTimer);
            settleTimer = 0;
          }
          draggedEl.removeEventListener("transitionend", onSettleEnd);
          record.activeDrag = null;
          if (record.flushPendingSettle === finalize) {
            record.flushPendingSettle = null;
          }
          cleanupStyles();

          if (finalTo !== finalFrom) {
            const latestOpts = record.opts || {};
            if (typeof latestOpts.canCommit === "function") {
              let allowed = true;
              try {
                allowed = Boolean(latestOpts.canCommit(finalFrom, finalTo, draggedEl));
              } catch (_) {
                allowed = false;
              }
              if (!allowed) {
                restoreOriginalOrder();
                return;
              }
            }
            if (shouldAnimate() && navigator && typeof navigator.vibrate === "function") {
              try {
                navigator.vibrate(8);
              } catch (_) {}
            }
            if (typeof latestOpts.onReorder === "function") {
              latestOpts.onReorder(finalFrom, finalTo, draggedEl);
            }
          }
        }

        function onSettleEnd(ev) {
          if (ev.target === draggedEl && ev.propertyName === "transform") {
            finalize();
          }
        }

        record.flushPendingSettle = finalize;

        if (shouldAnimate() && Math.abs(currentTranslateY) >= 1) {
          void draggedEl.offsetWidth;
          draggedEl.addEventListener("transitionend", onSettleEnd);
          settleTimer = setTimeout(finalize, 240);
          draggedEl.style.transition =
            "transform 220ms var(--ease-spring, var(--ease-enter, cubic-bezier(0.22, 1, 0.36, 1)))";
          draggedEl.style.transform = "translate3d(0, 0, 0)";
        } else {
          finalize();
        }
      }

      function onPointerMove(ev) {
        if (ev.pointerId !== pointerId || settled) return;
        pointerClientY = ev.clientY;
        scheduleTick();
      }

      function onPointerUp(ev) {
        if (ev.pointerId !== pointerId || settled) return;
        pointerClientY = ev.clientY;
        try {
          /* Flush exact pointer position synchronously before dropping */
          applyDragPosition();
          finishDrop();
        } catch (_) {
          cancelDrag();
        }
      }

      function onPointerCancel(ev) {
        if (ev.pointerId !== pointerId || settled) return;
        cancelDrag();
      }

      function onKeyDown(ev) {
        if (ev.key === "Escape") {
          ev.preventDefault();
          cancelDrag();
        }
      }

      function onWindowBlur() {
        cancelDrag();
      }

      function onActiveTouchMove(ev) {
        /* Guard iOS Safari rubber-band scroll ONLY while dragging via .drag-handle */
        if (!settled && ev.cancelable) {
          ev.preventDefault();
        }
      }

      record.activeDrag = { cancel: cancelDrag };
      global.addEventListener("pointermove", onPointerMove, { passive: true });
      global.addEventListener("pointerup", onPointerUp);
      global.addEventListener("pointercancel", onPointerCancel);
      global.addEventListener("keydown", onKeyDown);
      global.addEventListener("blur", onWindowBlur);
      global.addEventListener("touchmove", onActiveTouchMove, { passive: false });
    }

    containerEl.addEventListener("pointerdown", onPointerDown);
    sortableRegistry.set(containerEl, record);
  }

  /* ── 8. Desktop-Only Liquid Glass Tier-1 Specular Micro-Light ── */
  let glassMicroLightBound = false;

  function initGlassMicroLight() {
    if (glassMicroLightBound) return;
    if (
      typeof global.matchMedia !== "function" ||
      !global.matchMedia("(hover: hover) and (pointer: fine)").matches
    ) {
      return;
    }

    glassMicroLightBound = true;
    const TARGET_SELECTOR = ".page-header.has-hero-stage, .dirty-bar";
    let rafId = 0;
    let pendingTarget = null;
    let pendingX = 0;
    let pendingY = 0;

    function flushLight() {
      rafId = 0;
      const el = pendingTarget;
      pendingTarget = null;
      if (!el || !el.isConnected || !shouldAnimate()) return;
      const theme = document.documentElement.getAttribute("data-theme");
      if (theme !== "glass-day" && theme !== "glass-night") return;

      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const mx = Math.max(0, Math.min(100, ((pendingX - rect.left) / rect.width) * 100));
      const my = Math.max(0, Math.min(100, ((pendingY - rect.top) / rect.height) * 100));
      el.style.setProperty("--lg-mx", mx.toFixed(1) + "%");
      el.style.setProperty("--lg-my", my.toFixed(1) + "%");
    }

    document.addEventListener(
      "pointermove",
      function (e) {
        if (e.pointerType === "touch") return;
        const theme = document.documentElement.getAttribute("data-theme");
        if (theme !== "glass-day" && theme !== "glass-night") return;
        if (!shouldAnimate()) return;

        const rawTarget = e.target;
        if (!rawTarget || typeof rawTarget.closest !== "function") return;
        const hit = rawTarget.closest(TARGET_SELECTOR);
        if (!hit) return;

        pendingTarget = hit;
        pendingX = e.clientX;
        pendingY = e.clientY;
        if (!rafId) {
          rafId = requestAnimationFrame(flushLight);
        }
      },
      { passive: true }
    );
  }

  /* ── Public Export ── */
  global.AP2A_MOTION = {
    shouldAnimate: shouldAnimate,
    cubicBezier: cubicBezier,
    updateRollingNumber: updateRollingNumber,
    initSegmentedControls: initSegmentedControls,
    syncSegmented: syncSegmented,
    syncAllSegmented: syncAllSegmented,
    flipReorder: flipReorder,
    setDrawerInert: setDrawerInert,
    setButtonState: setButtonState,
    flashButtonDone: flashButtonDone,
    bindSortableList: bindSortableList,
    initGlassMicroLight: initGlassMicroLight
  };
})(window);
