/* =====================================================================
   agentplatform2api · Production Console Frontend (100% Offline, Zero CDN)
   ===================================================================== */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const T = window.AP2A_THEMES;
  const getMotion = () => window.AP2A_MOTION || null;

  function setRollingText(el, text, opts) {
    if (!el) return;
    const s = String(text == null ? "" : text);
    const M = getMotion();
    if (M && typeof M.updateRollingNumber === "function") {
      M.updateRollingNumber(el, s, opts);
    } else {
      el.textContent = s;
    }
  }

  function syncSegFor(elOrChild, opts) {
    const M = getMotion();
    if (!M) return;
    const seg = elOrChild && elOrChild.classList && elOrChild.classList.contains("segmented")
      ? elOrChild
      : (elOrChild && elOrChild.closest ? elOrChild.closest(".segmented") : null);
    if (seg && typeof M.syncSegmented === "function") {
      M.syncSegmented(seg, opts);
    } else if (typeof M.syncAllSegmented === "function") {
      M.syncAllSegmented(opts);
    }
  }

  function syncAllSegs(opts) {
    const M = getMotion();
    if (M && typeof M.syncAllSegmented === "function") {
      M.syncAllSegmented(opts);
    }
  }

  function setBtnState(btn, state, opts) {
    if (!btn) return;
    const M = getMotion();
    if (M && typeof M.setButtonState === "function") {
      M.setButtonState(btn, state, opts);
    }
  }

  function flashBtnDone(btn, opts) {
    if (!btn) return;
    const M = getMotion();
    if (M && typeof M.flashButtonDone === "function") {
      M.flashButtonDone(btn, opts);
    }
  }

  function setElInert(el, isInert) {
    if (!el) return;
    const collapsed = Boolean(isInert);
    const M = getMotion();
    if (M && typeof M.setDrawerInert === "function") {
      M.setDrawerInert(el, collapsed);
    } else {
      el.inert = collapsed;
      if (collapsed) el.setAttribute("inert", "");
      else el.removeAttribute("inert");
    }
  }

  async function copyTextWithFallback(text) {
    const str = String(text == null ? "" : text);
    if (!str) return false;
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        await navigator.clipboard.writeText(str);
        return true;
      } catch (e) {}
    }
    const prevFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    let ta = null;
    try {
      ta = document.createElement("textarea");
      ta.value = str;
      ta.setAttribute("readonly", "");
      ta.setAttribute("aria-hidden", "true");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      ta.style.left = "-9999px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.focus({ preventScroll: true });
      ta.select();
      try { ta.setSelectionRange(0, str.length); } catch (e) {}
      return Boolean(document.execCommand && document.execCommand("copy"));
    } catch (e) {
      return false;
    } finally {
      if (ta && ta.parentNode) ta.parentNode.removeChild(ta);
      if (prevFocus && document.contains(prevFocus)) {
        try { prevFocus.focus({ preventScroll: true }); } catch (e) {}
      }
    }
  }

  const TAB_TITLES = {
    overview: "数据概览",
    channel: "通道与凭证",
    params: "模型参数",
    logs: "运行日志"
  };
  const TAB_ORDER = { overview: 0, channel: 1, params: 2, logs: 3 };

  let currentTab = "overview";
  let channelSubMode = "config";
  let paramsSubMode = "model";
  let logsSubMode = "terminal";

  function getCurrentSceneKey() {
    if (currentTab === "channel") return channelSubMode === "test" ? "channel-test" : "channel-config";
    if (currentTab === "params") return paramsSubMode === "global" ? "params-global" : "params-model";
    if (currentTab === "logs") return logsSubMode === "records" ? "logs-records" : "logs-terminal";
    return "overview";
  }

  const COMMON_ARS = [
    "1:1", "3:2", "2:3", "3:4", "4:3", "4:5", "5:4",
    "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1", "9:21"
  ];

  const PER_MODEL_KEYS = [
    "thinking_g3_level", "native_thinking_mode", "synthetic_sandbox_enabled",
    "prefill_mode", "prefill_suppress_thinking",
    "inject_system_instruction", "inject_prefill", "prefill_instruction",
    "image_size", "image_aspect_ratio", "image_system_instruction", "inject_prefill_for_image"
  ];

  const GLOBAL_KEYS = [
    "express_location", "express_location_fallback_enabled", "express_location_fallbacks",
    "retry_max", "retry_backoff_seconds", "cross_channel_fallback",
    "img_compress_enabled", "img_compress_max_dim", "img_compress_max_mb", "img_compress_quality",
    "fake_streaming", "fake_streaming_interval",
    "resumable_enabled", "resumable_ttl_seconds", "resumable_max_streams",
    "roundrobin", "safety_score", "debug_outbound"
  ];

  const GLOBAL_NUM_KEYS = new Set([
    "retry_max", "retry_backoff_seconds",
    "img_compress_max_dim", "img_compress_max_mb", "img_compress_quality",
    "fake_streaming_interval", "resumable_ttl_seconds", "resumable_max_streams"
  ]);

  const DATE_FMT = new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false
  });
  const NUM_FMT = new Intl.NumberFormat("zh-CN");

  const EYE_OPEN_SVG = `<svg aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
  const EYE_OFF_SVG = `<svg aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;
  const DRAG_HANDLE_SVG = `<svg aria-hidden="true" viewBox="0 0 16 16" width="14" height="14" fill="currentColor"><circle cx="5.5" cy="3.5" r="1.3"/><circle cx="10.5" cy="3.5" r="1.3"/><circle cx="5.5" cy="8" r="1.3"/><circle cx="10.5" cy="8" r="1.3"/><circle cx="5.5" cy="12.5" r="1.3"/><circle cx="10.5" cy="12.5" r="1.3"/></svg>`;

  /* ── Shared Utilities ── */
  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(n) {
    return NUM_FMT.format(Number(n || 0));
  }

  function fmtTok(n) {
    const v = Number(n || 0);
    if (v >= 1e6) return (v / 1e6).toFixed(2) + "M";
    if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
    return String(v);
  }

  /* Error toasts stay until dismissed (WCAG 2.2.1); info toasts auto-dismiss cleanly */
  function showToast(msg, opts) {
    const host = $("toastHost");
    if (!host) return;
    const isErr = Boolean(opts && opts.type === "error");
    const el = document.createElement("div");
    el.className = "toast" + (isErr ? " toast-error" : "");
    if (isErr) el.setAttribute("role", "alert");

    const text = document.createElement("span");
    text.textContent = String(msg || "");
    el.appendChild(text);

    const dismiss = () => {
      el.classList.add("is-leaving");
      setTimeout(() => el.remove(), 170);
    };

    if (isErr) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "toast-close";
      btn.setAttribute("aria-label", "关闭提示");
      btn.innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
      btn.addEventListener("click", dismiss);
      el.appendChild(btn);
    }

    host.appendChild(el);
    if (!isErr) {
      setTimeout(dismiss, 2400);
    }
  }

  /* Network Status Banner */
  let consecutiveNetErrors = 0;
  function markNetOk() {
    consecutiveNetErrors = 0;
    const b = $("netStatusBanner");
    if (b) b.classList.add("is-hidden");
  }
  function markNetFail(detail) {
    consecutiveNetErrors++;
    if (consecutiveNetErrors < 2) return;
    const b = $("netStatusBanner");
    const txt = $("netStatusText");
    if (txt) txt.textContent = detail || "连接后台服务失败，请检查服务进程与网络后重试。";
    if (b) b.classList.remove("is-hidden");
  }

  async function apiFetch(url, opts) {
    try {
      const r = await fetch(url, opts || {});
      if (r.status === 401) {
        location.href = "/";
        throw new Error("unauthorized");
      }
      markNetOk();
      return r;
    } catch (e) {
      if (!e || (e.name !== "AbortError" && e.message !== "unauthorized")) {
        markNetFail("无法连接后台接口，请确认服务正在运行后点击重试。");
      }
      throw e;
    }
  }

  window.retryAllFetches = function () {
    markNetOk();
    recordsDirty = true;
    modelDetailCache = {};
    fetchStats();
    fetchLive();
    if (currentTab === "logs" && logsSubMode === "records") {
      fetchRecords({ reset: true });
    }
    loadRuntime();
    loadExpressKeysQuiet();
    loadParamsAndCaps();
  };

  /* ── Reusable Destructive Confirm Dialog (Focus Restoration Included) ── */
  let confirmCallback = null;
  let confirmTriggerEl = null;

  function openConfirmModal(opts) {
    const dlg = $("confirmModal");
    if (!dlg) return;
    confirmTriggerEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    confirmCallback = typeof opts.onConfirm === "function" ? opts.onConfirm : null;
    if ($("confirmModalTitle")) $("confirmModalTitle").textContent = opts.title || "确认操作";
    if ($("confirmModalDesc")) $("confirmModalDesc").textContent = opts.desc || "";
    if ($("confirmOkBtn")) $("confirmOkBtn").textContent = opts.confirmLabel || "确认执行";
    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.classList.add("open");
    }
    if ($("confirmCancelBtn")) $("confirmCancelBtn").focus();
  }

  window.closeConfirmModal = function () {
    confirmCallback = null;
    const dlg = $("confirmModal");
    if (dlg) {
      if (typeof dlg.close === "function" && dlg.open) dlg.close();
      dlg.classList.remove("open");
    }
    if (confirmTriggerEl && document.contains(confirmTriggerEl)) {
      confirmTriggerEl.focus();
    }
    confirmTriggerEl = null;
  };

  window.runConfirmModalAction = async function () {
    const fn = confirmCallback;
    window.closeConfirmModal();
    if (fn) await fn();
  };

  if ($("confirmModal")) {
    $("confirmModal").addEventListener("close", () => {
      confirmCallback = null;
      if (confirmTriggerEl && document.contains(confirmTriggerEl)) {
        confirmTriggerEl.focus();
      }
      confirmTriggerEl = null;
    });
  }

  /* =====================================================================
     1. THEME SYSTEM, AMBIENT FX PAUSE & OPTIONAL SFX
     ===================================================================== */
  let currentTheme = T.normalizeTheme(document.documentElement.getAttribute("data-theme") || T.resolveInitialTheme());
  document.documentElement.setAttribute("data-theme", currentTheme);
  T.syncThemeColorMeta(currentTheme);

  let fxPaused = T.isFxPaused();
  function syncFxUi() {
    const pauseIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M10 9v6m4-6v6"/></svg>`;
    const playIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polygon points="10 8 16 12 10 16 10 8"/></svg>`;
    const sBtn = $("sideFxBtn");
    if (sBtn) {
      sBtn.classList.toggle("sfx-on", fxPaused);
      sBtn.setAttribute("aria-pressed", fxPaused ? "true" : "false");
      sBtn.innerHTML = `${fxPaused ? playIcon : pauseIcon}<span id="sideFxText">氛围动效：${fxPaused ? "关" : "开"}</span>`;
    }
    const mSheetBtn = $("mobSheetFxBtn");
    if (mSheetBtn) {
      const fxOn = !fxPaused;
      mSheetBtn.classList.toggle("is-on", fxOn);
      mSheetBtn.setAttribute("aria-pressed", fxPaused ? "true" : "false");
      mSheetBtn.innerHTML = `${fxPaused ? playIcon : pauseIcon}<span id="mobSheetFxText">氛围动效：${fxPaused ? "关" : "开"}</span>`;
    }
  }

  window.toggleFxPaused = function () {
    fxPaused = T.applyFxPaused(!fxPaused);
    syncFxUi();
  };

  function renderThemePickers() {
    const sideEl = $("sideThemeGrid");
    if (sideEl) sideEl.innerHTML = T.renderThemePickerHtml(currentTheme, { layout: "sidebar" });
    const mobEl = $("mobThemeGrid");
    if (mobEl) mobEl.innerHTML = T.renderThemePickerHtml(currentTheme, { layout: "sheet" });
    const active = T.getThemeMeta(currentTheme);
    if ($("mobThemeName") && active) {
      $("mobThemeName").textContent = active.eyecare ? `${active.name} · 护眼` : active.name;
    }
    if ($("mobThemeShort") && active) $("mobThemeShort").textContent = active.short || active.name.slice(0, 2);
    if ($("mobThemeOrb") && active) $("mobThemeOrb").className = `theme-swatch ${active.swatch} mob-theme-orb`;
    if ($("sideThemeDesc") && active) $("sideThemeDesc").textContent = active.desc;
    const ecPills = document.querySelectorAll("[data-eyecare-pill]");
    const ecText = currentTheme === "paper-day" ? "白天护眼" : (currentTheme === "vinyl-night" ? "低蓝光护眼" : "");
    for (let i = 0; i < ecPills.length; i++) {
      const p = ecPills[i];
      p.textContent = ecText;
      p.classList.toggle("is-hidden", !ecText);
    }
    if (window.AP2A_ICONS) window.AP2A_ICONS.applyThemeIcons(currentTheme);
    if (T.renderHeroStages) T.renderHeroStages(currentTheme);
    T.renderThemeFx(currentTheme, { tab: getCurrentSceneKey() });
    updateTerminalTelemetry();
  }

  let mobSheetOpen = false;
  let mobSheetTriggerEl = null;

  function setMobileSheetBackgroundInert(isInert) {
    const targets = [
      document.querySelector(".app-shell"),
      document.querySelector(".mobile-topbar"),
      document.querySelector(".mobile-bottom-nav"),
      document.querySelector(".skip-link")
    ];
    targets.forEach((el) => setElInert(el, isInert));
    const dirtyWrap = $("dirtyBarWrap");
    if (dirtyWrap) {
      setElInert(dirtyWrap, isInert ? true : !dirtyWrap.classList.contains("show"));
    }
  }

  window.openMobileThemeSheet = function () {
    const sheet = $("mobileThemeSheet");
    const scrim = $("mobSheetScrim");
    const btn = $("mobThemeBtn");
    if (!sheet) return;
    const ae = document.activeElement;
    mobSheetTriggerEl = (ae instanceof HTMLElement && ae !== document.body && ae !== document.documentElement) ? ae : btn;
    mobSheetOpen = true;
    setElInert(sheet, false);
    sheet.classList.add("open");
    sheet.setAttribute("aria-hidden", "false");
    if (scrim) scrim.classList.add("open");
    if (btn) btn.setAttribute("aria-expanded", "true");
    document.body.classList.add("mob-sheet-open");
    setMobileSheetBackgroundInert(true);
    void sheet.offsetWidth;
    const closeBtn = $("mobSheetCloseBtn");
    if (closeBtn) {
      closeBtn.focus();
      requestAnimationFrame(() => {
        if (mobSheetOpen && !sheet.contains(document.activeElement)) closeBtn.focus();
      });
    }
  };

  window.closeMobileThemeSheet = function () {
    const sheet = $("mobileThemeSheet");
    const scrim = $("mobSheetScrim");
    const btn = $("mobThemeBtn");
    if (!sheet) return;
    const wasOpen = mobSheetOpen;
    mobSheetOpen = false;
    sheet.classList.remove("open");
    sheet.setAttribute("aria-hidden", "true");
    setElInert(sheet, true);
    if (scrim) scrim.classList.remove("open");
    if (btn) btn.setAttribute("aria-expanded", "false");
    document.body.classList.remove("mob-sheet-open");
    setMobileSheetBackgroundInert(false);
    if (wasOpen) {
      const restoreEl = (mobSheetTriggerEl && document.contains(mobSheetTriggerEl)) ? mobSheetTriggerEl : btn;
      mobSheetTriggerEl = null;
      if (restoreEl && typeof restoreEl.focus === "function") {
        restoreEl.focus();
      }
    } else {
      mobSheetTriggerEl = null;
    }
  };

  window.toggleMobileThemeSheet = function () {
    if (mobSheetOpen) window.closeMobileThemeSheet();
    else window.openMobileThemeSheet();
  };

  function closeMobileThemePopover() {
    window.closeMobileThemeSheet();
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && mobSheetOpen) {
      e.preventDefault();
      window.closeMobileThemeSheet();
    }
  });

  /* ── Studio-Grade Zero-Asset Web Audio Foley & Acoustic SFX (Default OFF) ── */
  let sfxEnabled = false;
  try { sfxEnabled = localStorage.getItem("ap2a_sfx") === "1"; } catch (e) {}
  let audioCtx = null;
  let audioMaster = null;
  let noiseBuf = null;

  function ensureAudioGraph() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    if (!audioCtx) {
      audioCtx = new AC();
      const comp = audioCtx.createDynamicsCompressor();
      comp.threshold.value = -16;
      comp.knee.value = 18;
      comp.ratio.value = 4;
      comp.attack.value = 0.003;
      comp.release.value = 0.12;
      const gain = audioCtx.createGain();
      gain.gain.value = 0.85;
      comp.connect(gain);
      gain.connect(audioCtx.destination);
      audioMaster = comp;

      const len = Math.floor(audioCtx.sampleRate * 0.25);
      noiseBuf = audioCtx.createBuffer(1, len, audioCtx.sampleRate);
      const data = noiseBuf.getChannelData(0);
      for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
    }
    return true;
  }

  function syncSfxUi() {
    const onIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>`;
    const offIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>`;
    const sBtn = $("sideSfxBtn");
    if (sBtn) {
      sBtn.classList.toggle("sfx-on", sfxEnabled);
      sBtn.setAttribute("aria-pressed", sfxEnabled ? "true" : "false");
      sBtn.innerHTML = `${sfxEnabled ? onIcon : offIcon}<span id="sideSfxText">触控音效：${sfxEnabled ? "开" : "关"}</span>`;
    }
    const mSheetSfx = $("mobSheetSfxBtn");
    if (mSheetSfx) {
      mSheetSfx.classList.toggle("is-on", sfxEnabled);
      mSheetSfx.setAttribute("aria-pressed", sfxEnabled ? "true" : "false");
      mSheetSfx.innerHTML = `${sfxEnabled ? onIcon : offIcon}<span id="mobSheetSfxText">触控音效：${sfxEnabled ? "开" : "关"}</span>`;
    }
  }

  function playThemeSfx(themeId, kind) {
    if (!sfxEnabled) return;
    if (!ensureAudioGraph()) return;
    try {
      const emit = () => {
        const now = audioCtx.currentTime;
        const th = themeId || currentTheme;
        const k = kind || "light";

        const tone = (type, f0, f1, dur, vol, delay, lpHz) => {
          const osc = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          const t0 = now + (delay || 0);
          osc.type = type;
          osc.frequency.setValueAtTime(f0, t0);
          if (f1 !== f0) osc.frequency.exponentialRampToValueAtTime(Math.max(36, f1), t0 + dur);
          g.gain.setValueAtTime(0.0001, t0);
          g.gain.linearRampToValueAtTime(vol, t0 + 0.004);
          g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
          if (lpHz) {
            const flt = audioCtx.createBiquadFilter();
            flt.type = "lowpass";
            flt.frequency.setValueAtTime(lpHz, t0);
            osc.connect(flt);
            flt.connect(g);
          } else {
            osc.connect(g);
          }
          g.connect(audioMaster);
          osc.start(t0);
          osc.stop(t0 + dur + 0.015);
        };

        const noise = (dur, vol, delay, fType, f0, f1, q) => {
          if (!noiseBuf) return;
          const src = audioCtx.createBufferSource();
          src.buffer = noiseBuf;
          const flt = audioCtx.createBiquadFilter();
          const g = audioCtx.createGain();
          const t0 = now + (delay || 0);
          flt.type = fType || "bandpass";
          flt.Q.value = q || 2.0;
          flt.frequency.setValueAtTime(f0 || 1600, t0);
          if (f1 && f1 !== f0) flt.frequency.exponentialRampToValueAtTime(Math.max(80, f1), t0 + dur);
          g.gain.setValueAtTime(0.0001, t0);
          g.gain.linearRampToValueAtTime(vol, t0 + Math.min(0.008, dur * 0.25));
          g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
          src.connect(flt);
          flt.connect(g);
          g.connect(audioMaster);
          src.start(t0, Math.random() * 0.08, dur + 0.01);
        };

        /* 1) 晴空汽水: Ramune bubble pop, glass marble clink & sunlit fizz */
        if (th === "sky-day") {
          if (k === "theme") {
            tone("sine", 1046.5, 1080, 0.14, 0.048, 0);
            tone("sine", 1318.5, 1340, 0.15, 0.042, 0.055);
            tone("sine", 1568, 1620, 0.18, 0.046, 0.11);
            noise(0.09, 0.018, 0.06, "highpass", 4800, 7200, 0.8);
          } else if (k === "tab") {
            /* Glass marble double clink */
            tone("sine", 1760, 1740, 0.075, 0.040, 0);
            tone("sine", 2637, 2610, 0.065, 0.022, 0.016);
            noise(0.022, 0.012, 0, "highpass", 5200, 6400, 1.2);
          } else if (k === "main") {
            tone("sine", 784, 1568, 0.075, 0.052, 0);
            tone("sine", 1568, 1568, 0.13, 0.036, 0.045);
            noise(0.04, 0.016, 0.02, "highpass", 5400, 6800, 1.0);
          } else {
            /* Effervescent bubble pop */
            const base = k === "toggle" ? 640 : 540;
            tone("sine", base, base * 2.05, 0.052, 0.046, 0);
            noise(0.018, 0.012, 0.008, "highpass", 5000, 6600, 1.0);
          }
          return;
        }

        /* 2) 宣纸茶寮: Bamboo/teacup tap, Xuan-paper brush & Guzheng pentatonic pluck */
        if (th === "paper-day") {
          if (k === "theme") {
            tone("triangle", 587.3, 585, 0.22, 0.052, 0, 2200);
            tone("sine", 1174.6, 1174.6, 0.14, 0.018, 0);
            tone("triangle", 659.3, 657, 0.22, 0.046, 0.065, 2200);
            tone("triangle", 880, 878, 0.28, 0.052, 0.13, 2400);
          } else if (k === "tab") {
            /* Whisper-soft Xuan paper page brush + subtle wood tap */
            noise(0.072, 0.030, 0, "bandpass", 920, 2600, 1.4);
            tone("triangle", 360, 240, 0.042, 0.034, 0.012, 1600);
          } else if (k === "main") {
            /* Warm Guqin/Guzheng harmonic pluck */
            tone("triangle", 587.3, 584, 0.19, 0.055, 0, 2100);
            tone("sine", 1174.6, 1170, 0.12, 0.020, 0);
            noise(0.014, 0.016, 0, "bandpass", 1800, 1200, 2.2);
          } else {
            /* Hollow bamboo woodblock / porcelain lid tap */
            const f = k === "toggle" ? 440 : 370;
            tone("triangle", f, f * 0.68, 0.044, 0.052, 0, 1500);
            noise(0.016, 0.022, 0, "bandpass", 1350, 950, 2.6);
          }
          return;
        }

        /* 3) 潮玩波普: Arcade micro-switch, retro coin blip & comic synth pop */
        if (th === "pop-day") {
          if (k === "theme") {
            tone("square", 523.3, 523.3, 0.055, 0.028, 0, 2600);
            tone("square", 659.3, 659.3, 0.055, 0.028, 0.036, 2600);
            tone("square", 784, 784, 0.060, 0.028, 0.072, 2800);
            tone("square", 1046.5, 1046.5, 0.11, 0.032, 0.108, 3000);
          } else if (k === "toggle") {
            /* Retro 2-step power-up coin blip */
            tone("square", 987.8, 987.8, 0.034, 0.026, 0, 2800);
            tone("square", 1318.5, 1318.5, 0.068, 0.028, 0.032, 2800);
          } else if (k === "tab") {
            tone("triangle", 440, 880, 0.052, 0.044, 0, 2600);
            noise(0.010, 0.018, 0, "highpass", 2800, 3400, 1.2);
          } else if (k === "main") {
            tone("square", 523.3, 523.3, 0.048, 0.030, 0, 2400);
            tone("square", 784, 784, 0.088, 0.032, 0.038, 2800);
          } else {
            /* Snappy arcade micro-switch click */
            tone("square", 720, 300, 0.028, 0.026, 0, 2400);
            noise(0.009, 0.020, 0, "highpass", 2600, 3600, 1.4);
          }
          return;
        }

        /* 4) 极夜星图: Crystalline celesta ice-bells & observatory sonar ping */
        if (th === "star-night") {
          if (k === "theme") {
            tone("sine", 740, 740, 0.24, 0.042, 0);
            tone("sine", 1108.7, 1108.7, 0.26, 0.038, 0.06);
            tone("sine", 1661.2, 1661.2, 0.30, 0.032, 0.125);
            tone("sine", 2217.5, 2217.5, 0.20, 0.014, 0.13);
          } else if (k === "tab") {
            /* Observatory telemetry radar ping + faint echo */
            tone("sine", 987.8, 987.8, 0.12, 0.038, 0);
            tone("sine", 1480, 1480, 0.11, 0.020, 0.052);
          } else if (k === "main") {
            tone("sine", 740, 740, 0.16, 0.044, 0);
            tone("sine", 1108.7, 1108.7, 0.19, 0.034, 0.032);
          } else {
            const f = k === "toggle" ? 1480 : 1318.5;
            tone("sine", f, f, 0.105, 0.034, 0);
            tone("sine", f * 2, f * 2, 0.07, 0.012, 0.008);
          }
          return;
        }

        /* 5) 黑漆绯金: Lacquer box click, folding-fan flick & bronze rin temple bell */
        if (th === "lacquer-night") {
          if (k === "theme") {
            /* Authentic bronze rin bell partials (1 : 2.756 : 5.404) */
            tone("sine", 396, 395, 0.38, 0.052, 0);
            tone("sine", 1091.4, 1090, 0.24, 0.022, 0.003);
            tone("sine", 2140, 2138, 0.14, 0.010, 0.004);
            noise(0.015, 0.016, 0, "bandpass", 1500, 900, 2.2);
          } else if (k === "tab") {
            /* Silk folding fan flick + bamboo rib snap */
            noise(0.068, 0.028, 0, "bandpass", 650, 1950, 1.6);
            tone("triangle", 290, 175, 0.045, 0.038, 0.008, 1200);
          } else if (k === "main") {
            tone("sine", 440, 439, 0.26, 0.048, 0);
            tone("sine", 1212.6, 1211, 0.16, 0.018, 0.003);
          } else {
            /* Dampened urushi lacquer wood-box click */
            const f = k === "toggle" ? 285 : 245;
            tone("triangle", f, f * 0.62, 0.048, 0.052, 0, 1100);
            noise(0.014, 0.018, 0, "bandpass", 920, 620, 2.4);
          }
          return;
        }

        /* 6b) 冰川琉璃: High-purity borosilicate crystal glass tap & harmonic droplet chime */
        if (th === "glass-day") {
          if (k === "theme") {
            tone("sine", 1046.5, 1052, 0.24, 0.046, 0, 5200);
            tone("sine", 1568.0, 1574, 0.26, 0.038, 0.036, 5600);
            tone("sine", 2093.0, 2100, 0.30, 0.028, 0.074, 6200);
            tone("sine", 3136.0, 3140, 0.22, 0.015, 0.108, 6800);
          } else if (k === "toggle") {
            tone("sine", 1318.5, 1661.2, 0.072, 0.044, 0, 5200);
            tone("sine", 2637.0, 2640, 0.058, 0.018, 0.014, 6400);
          } else if (k === "tab") {
            tone("sine", 987.8, 1318.5, 0.090, 0.044, 0, 4800);
            tone("sine", 1975.5, 1980, 0.074, 0.020, 0.018, 6000);
          } else if (k === "main") {
            tone("sine", 1174.7, 1568.0, 0.15, 0.046, 0, 5400);
            tone("sine", 2349.3, 2354, 0.17, 0.024, 0.024, 6400);
          } else {
            /* Delicate crystal rim tap */
            tone("sine", 1760, 1480, 0.046, 0.038, 0, 5600);
            noise(0.006, 0.016, 0, "highpass", 4200, 5400, 1.4);
          }
          return;
        }

        /* 6c) 曜石流光: Resonant obsidian crystal harmonic ping & damped titanium chime */
        if (th === "glass-night") {
          if (k === "theme") {
            tone("triangle", 392.0, 393, 0.30, 0.046, 0, 2400);
            tone("sine", 587.3, 589, 0.32, 0.040, 0.038, 3200);
            tone("sine", 880.0, 882, 0.34, 0.030, 0.076, 3800);
            tone("sine", 1174.7, 1176, 0.28, 0.018, 0.112, 4400);
          } else if (k === "toggle") {
            tone("sine", 659.3, 880.0, 0.080, 0.044, 0, 3200);
            tone("triangle", 1318.5, 1320, 0.060, 0.018, 0.016, 4000);
          } else if (k === "tab") {
            tone("triangle", 523.3, 659.3, 0.095, 0.044, 0, 2600);
            tone("sine", 1046.5, 1048, 0.080, 0.020, 0.020, 3600);
          } else if (k === "main") {
            tone("triangle", 587.3, 784.0, 0.17, 0.048, 0, 3000);
            tone("sine", 1174.7, 1176, 0.19, 0.024, 0.026, 4000);
          } else {
            /* Smoked obsidian glass touch */
            tone("sine", 740, 587.3, 0.052, 0.038, 0, 3000);
            noise(0.007, 0.016, 0, "bandpass", 2800, 2200, 1.8);
          }
          return;
        }

        /* 6) 午夜黑胶: Hi-Fi toggle clunk, rotary detent & vinyl needle drop warm chord */
        if (k === "theme") {
          /* Vinyl crackle dust + warm low-passed Rhodes jazz chord (Amaj7) */
          noise(0.042, 0.024, 0, "bandpass", 2400, 1400, 1.5);
          tone("triangle", 220, 220, 0.32, 0.042, 0.022, 1150);
          tone("triangle", 277.2, 277.2, 0.30, 0.032, 0.034, 1150);
          tone("triangle", 329.6, 329.6, 0.30, 0.030, 0.048, 1150);
          tone("sine", 415.3, 415.3, 0.28, 0.022, 0.062, 1200);
        } else if (k === "toggle") {
          /* Dual-stage rotary amplifier detent click */
          noise(0.007, 0.032, 0, "highpass", 2800, 3400, 1.2);
          tone("triangle", 168, 72, 0.032, 0.054, 0, 900);
          noise(0.006, 0.022, 0.015, "highpass", 3200, 3800, 1.4);
        } else if (k === "tab") {
          /* Analog cassette transport engage thunk + latch */
          tone("triangle", 136, 62, 0.055, 0.060, 0, 750);
          noise(0.014, 0.024, 0.012, "bandpass", 1800, 1100, 2.0);
        } else if (k === "main") {
          tone("triangle", 220, 218, 0.16, 0.046, 0, 1100);
          tone("triangle", 329.6, 328, 0.18, 0.034, 0.026, 1150);
          noise(0.008, 0.022, 0, "highpass", 2900, 3500, 1.2);
        } else {
          /* Heavy Hi-Fi aluminum switch mechanical clunk */
          noise(0.007, 0.030, 0, "highpass", 3100, 3800, 1.2);
          tone("triangle", 155, 58, 0.038, 0.058, 0, 820);
        }
      };
      if (audioCtx.state === "suspended") audioCtx.resume().then(emit).catch(() => {});
      else emit();
    } catch (e) {}
  }

  window.toggleSfx = function () {
    sfxEnabled = !sfxEnabled;
    try { localStorage.setItem("ap2a_sfx", sfxEnabled ? "1" : "0"); } catch (e) {}
    syncSfxUi();
    if (sfxEnabled) playThemeSfx(currentTheme, "theme");
  };

  /* Audio tactile feedback + Theme Tap Feedback (Dual-Wave Liquid Glass Ripple/Jelly/Glint & M3 Tonal Ripple) */
  const SFX_CLICK_SEL = "button, summary.record-head, .channel-choice, .log-line, [role='tab']";
  const LG_PRESS_SEL = "button, .channel-choice, .kpi-card, .theme-card-4, .seg-btn, .mob-tab, .mob-theme-pill-btn, .mob-sheet-toggle-btn";
  const LG_GLINT_SEL = ".btn, .kpi-card, .theme-card-4, .channel-choice, .mob-theme-pill-btn, .mob-sheet-toggle-btn";
  let lgTapHost = null;
  function spawnThemeTapEffect(x, y, themeId, targetEl) {
    if (document.documentElement.getAttribute("data-fx-paused") === "1") return;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (typeof x !== "number" || typeof y !== "number" || (!x && !y)) return;
    if (!lgTapHost) {
      lgTapHost = document.createElement("div");
      lgTapHost.className = "lg-tap-host";
      lgTapHost.setAttribute("aria-hidden", "true");
      document.body.appendChild(lgTapHost);
    }
    /* Cap concurrent ripples to keep low-end phones at locked 60fps even during rapid multi-tap */
    while (lgTapHost.childElementCount >= 6) {
      lgTapHost.firstElementChild.remove();
    }
    const isGlass = themeId === "glass-day" || themeId === "glass-night";
    if (isGlass) {
      const modeCls = themeId === "glass-day" ? "is-day" : "is-night";
      const ring = document.createElement("span");
      ring.className = "lg-tap-ring " + modeCls;
      ring.style.left = x.toFixed(1) + "px";
      ring.style.top = y.toFixed(1) + "px";
      lgTapHost.appendChild(ring);
      setTimeout(() => ring.remove(), 600);

      const wave = document.createElement("span");
      wave.className = "lg-tap-wave " + modeCls;
      wave.style.left = x.toFixed(1) + "px";
      wave.style.top = y.toFixed(1) + "px";
      lgTapHost.appendChild(wave);
      setTimeout(() => wave.remove(), 800);

      /* Elastic liquid-jelly rebound + diagonal specular sheen on tapped glass surface */
      if (targetEl && targetEl.classList) {
        if (targetEl.matches && targetEl.matches(LG_PRESS_SEL)) {
          targetEl.classList.remove("lg-liquid-press");
          void targetEl.offsetWidth;
          targetEl.classList.add("lg-liquid-press");
          clearTimeout(targetEl._lgPressTimer);
          targetEl._lgPressTimer = setTimeout(() => targetEl.classList.remove("lg-liquid-press"), 460);
        }
        if (targetEl.matches && targetEl.matches(LG_GLINT_SEL)) {
          const oldGlint = targetEl.querySelector(":scope > .lg-glint-sweep");
          if (oldGlint) oldGlint.remove();
          const glint = document.createElement("span");
          glint.className = "lg-glint-sweep";
          glint.setAttribute("aria-hidden", "true");
          targetEl.appendChild(glint);
          setTimeout(() => glint.remove(), 540);
        }
      }
      return;
    }
    const el = document.createElement("span");
    el.className = "m3-tap-ripple";
    el.style.left = x.toFixed(1) + "px";
    el.style.top = y.toFixed(1) + "px";
    lgTapHost.appendChild(el);
    setTimeout(() => el.remove(), 400);
  }
  document.addEventListener("pointerdown", (e) => {
    if (e.target && e.target.closest && e.target.closest(".drag-handle")) return;
    const isGlass = currentTheme === "glass-day" || currentTheme === "glass-night";
    const el = e.target && e.target.closest
      ? e.target.closest(isGlass ? (SFX_CLICK_SEL + ", .kpi-card, .glass-card, .page-header") : SFX_CLICK_SEL)
      : null;
    if (!el || el.disabled) return;
    spawnThemeTapEffect(e.clientX, e.clientY, currentTheme, el);
  }, { passive: true });
  document.addEventListener("click", (e) => {
    const el = e.target && e.target.closest ? e.target.closest(SFX_CLICK_SEL) : null;
    if (!el || el.disabled) return;
    if (el.id === "sideSfxBtn" || el.id === "mobSfxBtn" || el.id === "mobSheetSfxBtn" || el.classList.contains("theme-chip") || el.classList.contains("theme-card-3")) return;
    const kind = el.hasAttribute("data-tab")
      ? "tab"
      : (el.classList.contains("btn-primary") ? "main" : "light");
    playThemeSfx(currentTheme, kind);
  });
  document.addEventListener("change", (e) => {
    if (e.target && e.target.matches && e.target.matches(".switch input[type='checkbox'], select.field-select")) {
      playThemeSfx(currentTheme, "toggle");
    }
  });

  window.setTheme = function (id, ev) {
    const norm = T.normalizeTheme(id);
    if (norm === currentTheme && document.documentElement.getAttribute("data-theme") === norm) {
      closeMobileThemePopover();
      return;
    }
    playThemeSfx(norm, "theme");
    T.transitionTheme(norm, ev, (applied) => {
      currentTheme = applied;
      renderThemePickers();
      if (lastStatsPayload) renderOverview(lastStatsPayload);
      updateTerminalTelemetry();
      syncAllSegs({ instant: true });
      requestAnimationFrame(() => syncAllSegs({ instant: true }));
      closeMobileThemePopover();
    });
  };

  /* =====================================================================
     2. OVERVIEW & LIVE STREAM X-RAY PULSE (6 DISTINCT DATA VIZ STYLES)
     ===================================================================== */
  let currentRange = "today";
  let modelSort = "calls";
  let showAllModels = false;
  let expandedModelName = "";
  let modelDetailCache = {};
  let modelDetailInFlight = {};
  let modelPulseSelected = {};
  let lastStatsPayload = null;
  let lastStatsSig = "";
  let overviewDirty = false;
  let lastRecordsVersion = -1;
  let lastLiveCount = 0;

  window.setRange = function (range, skipUrl) {
    currentRange = (range === "7d" || range === "all") ? range : "today";
    lastStatsSig = "";
    modelDetailCache = {};
    document.querySelectorAll("[data-range]").forEach((b) => {
      const on = b.dataset.range === currentRange;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    syncSegFor(document.querySelector("[data-range]"));
    if (!skipUrl) syncUrlHash();
    fetchStats();
    if (expandedModelName && currentTab === "overview") {
      fetchModelDetail(expandedModelName);
    }
  };

  window.setModelSort = function (sort) {
    modelSort = sort === "tokens" ? "tokens" : "calls";
    document.querySelectorAll("[data-sort]").forEach((b) => {
      const on = b.dataset.sort === modelSort;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    syncSegFor(document.querySelector("[data-sort]"));
    if (lastStatsPayload) {
      const models = lastStatsPayload.models || [];
      const listEl = $("modelStatsList");
      const M = getMotion();
      if (M && typeof M.flipReorder === "function" && listEl && listEl.querySelector(".model-entry")) {
        M.flipReorder(listEl, ".model-entry", (el) => el.dataset.modelEntry, () => {
          renderModelStats(models);
        });
      } else {
        renderModelStats(models);
      }
    }
  };

  window.toggleShowAllModels = function () {
    showAllModels = !showAllModels;
    if (lastStatsPayload) renderModelStats(lastStatsPayload.models || []);
  };

  async function fetchStats() {
    try {
      const r = await apiFetch("/api/stats?range=" + encodeURIComponent(currentRange));
      if (!r.ok) return;
      const d = await r.json();
      lastStatsPayload = d;
      const uptimeH = (Number(d.uptime || 0) / 3600).toFixed(1);
      if ($("sideUptimeText")) $("sideUptimeText").textContent = `已运行 ${uptimeH} h`;
      if ($("mobUptimeText")) $("mobUptimeText").textContent = `服务已运行 ${uptimeH} h · ${activeMode === "web_proxy" ? "Cookie" : "Express"} 主用`;
      if ($("navRecBadge") && typeof d.records_count === "number") {
        $("navRecBadge").textContent = String(d.records_count);
      }

      const verChanged = (typeof d.records_version === "number" && d.records_version !== lastRecordsVersion);
      if (verChanged) {
        lastRecordsVersion = d.records_version;
        recordsDirty = true;
        modelDetailCache = {};
      }

      const sig = JSON.stringify([
        currentRange, d.total, d.success, d.retries, d.error,
        d.prompt_tokens, d.cached_tokens, d.completion_tokens,
        d.thought_tokens, d.output_tokens, d.records_version,
        d.models ? d.models.length : 0
      ]);
      if (sig !== lastStatsSig) {
        lastStatsSig = sig;
        if (currentTab === "overview") {
          renderOverview(d);
          overviewDirty = false;
        } else {
          overviewDirty = true;
        }
      }
      if (verChanged) {
        if (currentTab === "logs" && logsSubMode === "records") {
          fetchRecords({ reset: true });
        } else if (currentTab === "overview" && expandedModelName) {
          fetchModelDetail(expandedModelName, { silent: true });
        }
      }
    } catch (e) {}
  }

  function renderOverview(d) {
    const total = Number(d.total || 0);
    const ok = Number(d.success || 0);
    const retry = Number(d.retries || 0);
    const err = Number(d.error || 0);
    const exReq = Number(d.express_requests || 0);
    const ckReq = Number(d.cookie_requests || 0);
    const uptimeH = (Number(d.uptime || 0) / 3600).toFixed(1);

    if ($("sideUptimeText")) $("sideUptimeText").textContent = `已运行 ${uptimeH} h`;
    if ($("mobUptimeText")) $("mobUptimeText").textContent = `服务已运行 ${uptimeH} h · ${activeMode === "web_proxy" ? "Cookie" : "Express"} 主用`;

    const doneTotal = ok + err;
    const okRateNum = doneTotal > 0 ? (ok / doneTotal) * 100 : null;
    const okRateStr = okRateNum != null ? okRateNum.toFixed(1) : "—";

    setRollingText($("kpiTotal"), fmtNum(total));
    if (total > 0) {
      const exPct = Math.round((exReq / total) * 100);
      const ckPct = Math.max(0, 100 - exPct);
      $("kpiTotalSub").textContent = `Express ${exPct}% / Cookie ${ckPct}%`;
    } else {
      $("kpiTotalSub").textContent = "等待发起请求";
    }
    setRollingText($("kpiOk"), fmtNum(ok));
    $("kpiOkSub").textContent = okRateNum != null ? `成功率 ${okRateStr}%` : "待命";
    setRollingText($("kpiRetry"), fmtNum(retry));
    setRollingText($("kpiErr"), fmtNum(err));
    const retryCard = $("kpiRetry") ? $("kpiRetry").closest(".kpi-card") : null;
    const errCard = $("kpiErr") ? $("kpiErr").closest(".kpi-card") : null;
    if (retryCard) retryCard.classList.toggle("is-zero-quiet", retry === 0);
    if (errCard) errCard.classList.toggle("is-zero-quiet", err === 0);

    /* Health Donut SVG — Persistent DOM Reuse per Theme for Smooth Arc Transitions */
    const cx = 64, cy = 64, r = 50, circ = 2 * Math.PI * r;
    const circStr = circ.toFixed(2);
    const donutSvg = $("healthDonutSvg");
    donutSvg.setAttribute("aria-label", okRateNum != null
      ? `服务成功率 ${okRateStr}%，正常 ${ok} 次，重试 ${retry} 次，异常 ${err} 次`
      : "服务待命，暂无请求统计");

    if (donutSvg.dataset.theme !== currentTheme || !donutSvg.querySelector(".donut-arcs-layer")) {
      let donutDecor = "";
      let donutOuter = "";
      if (currentTheme === "star-night") {
        /* Pure cool silver + ice-cyan astrolabe reticle dial (ZERO gold) */
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="60.5" fill="none" stroke="#c8dcf4" stroke-opacity="0.38" stroke-width="0.9" stroke-dasharray="2 5"/>
          <path d="M64 1v6M64 121v6M1 64h6M121 64h6" stroke="#7cd0ff" stroke-width="1.3" opacity="0.82"/>
          <circle cx="${cx}" cy="${cy}" r="39" fill="none" stroke="#7cd0ff" stroke-opacity="0.36" stroke-width="0.9" stroke-dasharray="1.5 4"/>
        `;
      } else if (currentTheme === "pop-day") {
        donutOuter = `
          <circle cx="${cx}" cy="${cy}" r="56" fill="none" stroke="#1c192b" stroke-width="2"/>
          <circle cx="${cx}" cy="${cy}" r="44" fill="none" stroke="#1c192b" stroke-width="2"/>
        `;
      } else if (currentTheme === "vinyl-night") {
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="59.5" fill="none" stroke="#cca059" stroke-opacity="0.34" stroke-width="1"/>
          <circle cx="${cx}" cy="${cy}" r="56.5" fill="none" stroke="#ddd5c7" stroke-opacity="0.16" stroke-width="0.7"/>
          <circle cx="${cx}" cy="${cy}" r="41" fill="none" stroke="#cca059" stroke-opacity="0.28" stroke-width="0.9"/>
          <circle cx="${cx}" cy="${cy}" r="38" fill="none" stroke="#6ba892" stroke-opacity="0.32" stroke-width="0.8" stroke-dasharray="2 3"/>
          <circle cx="64" cy="4.5" r="2.2" fill="#cca059"/>
        `;
      } else if (currentTheme === "paper-day") {
        /* Eye-care Xuan-paper scholar compass ring & softened vermilion north dot */
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="58.5" fill="none" stroke="#7c6d58" stroke-opacity="0.45" stroke-width="0.9"/>
          <circle cx="${cx}" cy="${cy}" r="40" fill="none" stroke="#2a6652" stroke-opacity="0.34" stroke-width="0.9" stroke-dasharray="2 3.5"/>
          <circle cx="64" cy="5.5" r="2.2" fill="#ad4a41"/>
        `;
      } else if (currentTheme === "lacquer-night") {
        /* Authentic Chinese urushi double gold-filigree filament + crimson inner halo */
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="59" fill="none" stroke="#d4af70" stroke-opacity="0.48" stroke-width="0.9"/>
          <circle cx="${cx}" cy="${cy}" r="56.5" fill="none" stroke="#d85d87" stroke-opacity="0.30" stroke-width="0.7"/>
          <circle cx="${cx}" cy="${cy}" r="39.5" fill="none" stroke="#d4af70" stroke-opacity="0.38" stroke-width="0.8"/>
        `;
      } else if (currentTheme === "glass-day") {
        /* Minimalist optical crystal specular outer & inner refraction hairlines */
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="58.5" fill="none" stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.1"/>
          <circle cx="${cx}" cy="${cy}" r="40" fill="none" stroke="#647c96" stroke-opacity="0.22" stroke-width="0.9"/>
        `;
      } else if (currentTheme === "glass-night") {
        /* Minimalist smoked-obsidian titanium specular lens rings */
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="58.5" fill="none" stroke="#e2e8f0" stroke-opacity="0.24" stroke-width="1"/>
          <circle cx="${cx}" cy="${cy}" r="40" fill="none" stroke="#94a3b8" stroke-opacity="0.18" stroke-width="0.85"/>
        `;
      } else {
        donutDecor = `
          <circle cx="${cx}" cy="${cy}" r="58" fill="none" stroke="#38bdf8" stroke-opacity="0.28" stroke-width="1.4"/>
          <circle cx="${cx}" cy="${cy}" r="39.5" fill="none" stroke="#0068b8" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 4"/>
        `;
      }
      donutSvg.innerHTML = `
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--track-bg)" stroke-width="10.5"/>
        <g class="donut-decor-layer">${donutDecor}</g>
        <g class="donut-arcs-layer">
          <circle class="donut-arc" data-seg="ok" cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--success)" stroke-width="10.5" stroke-linecap="butt" transform="rotate(-90 ${cx} ${cy})" stroke-dasharray="0 ${circStr}" stroke-dashoffset="0" opacity="0"/>
          <circle class="donut-arc" data-seg="retry" cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--warning)" stroke-width="10.5" stroke-linecap="butt" transform="rotate(-90 ${cx} ${cy})" stroke-dasharray="0 ${circStr}" stroke-dashoffset="0" opacity="0"/>
          <circle class="donut-arc" data-seg="err" cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--danger)" stroke-width="10.5" stroke-linecap="butt" transform="rotate(-90 ${cx} ${cy})" stroke-dasharray="0 ${circStr}" stroke-dashoffset="0" opacity="0"/>
        </g>
        <g class="donut-outer-layer">${donutOuter}</g>
      `;
      donutSvg.dataset.theme = currentTheme;
    }

    const activeSegs = [
      { key: "ok", val: ok },
      { key: "retry", val: retry },
      { key: "err", val: err }
    ].filter((s) => s.val > 0);

    const segMap = {
      ok: { len: 0, offset: 0, vis: false },
      retry: { len: 0, offset: 0, vis: false },
      err: { len: 0, offset: 0, vis: false }
    };

    if (activeSegs.length > 0) {
      const sumVal = activeSegs.reduce((a, b) => a + b.val, 0);
      const gap = activeSegs.length > 1 ? 4 : 0;
      const usable = Math.max(10, circ - gap * activeSegs.length);
      const minArc = 10;
      let rawLens = activeSegs.map((s) => Math.max(minArc, (s.val / sumVal) * usable));
      const lenTotal = rawLens.reduce((a, b) => a + b, 0);
      rawLens = rawLens.map((l) => (l / lenTotal) * usable);

      let offset = 0;
      activeSegs.forEach((s, idx) => {
        const len = rawLens[idx];
        const dashOffset = -(offset + gap / 2);
        offset += len + gap;
        segMap[s.key] = { len, offset: dashOffset, vis: true };
      });
    }

    ["ok", "retry", "err"].forEach((k) => {
      const arcEl = donutSvg.querySelector(`.donut-arc[data-seg="${k}"]`);
      if (!arcEl) return;
      const info = segMap[k];
      const da = `${info.len.toFixed(2)} ${circStr}`;
      const op = info.vis ? "1" : "0";
      arcEl.setAttribute("stroke-dasharray", da);
      arcEl.setAttribute("opacity", op);
      arcEl.style.strokeDasharray = da;
      arcEl.style.opacity = op;
      if (info.vis) {
        const doff = info.offset.toFixed(2);
        arcEl.setAttribute("stroke-dashoffset", doff);
        arcEl.style.strokeDashoffset = doff;
      }
    });

    const hp = $("healthStatusPill");
    if (okRateNum == null) {
      setRollingText($("donutPct"), "—");
      $("donutSub").textContent = "待命";
      if (hp) { hp.textContent = "待命"; hp.className = "pill primary num"; }
    } else {
      setRollingText($("donutPct"), `${okRateStr}%`);
      $("donutSub").textContent = "成功率";
      if (hp) {
        hp.textContent = (okRateNum >= 95 ? "健康 " : "波动 ") + okRateStr + "%";
        hp.className = okRateNum >= 95 ? "pill success num" : "pill warning num";
      }
    }

    $("donutLegend").innerHTML = `
      <div class="donut-stat-cell">
        <span class="donut-stat-lbl"><i class="swatch-dot" style="background:var(--success)" aria-hidden="true"></i>正常</span>
        <strong class="donut-stat-val num">${fmtNum(ok)}</strong>
      </div>
      <div class="donut-stat-cell">
        <span class="donut-stat-lbl"><i class="swatch-dot" style="background:var(--warning)" aria-hidden="true"></i>重试</span>
        <strong class="donut-stat-val num">${fmtNum(retry)}</strong>
      </div>
      <div class="donut-stat-cell">
        <span class="donut-stat-lbl"><i class="swatch-dot" style="background:var(--danger)" aria-hidden="true"></i>异常</span>
        <strong class="donut-stat-val num">${fmtNum(err)}</strong>
      </div>
    `;

    /* 7-Day Trend SVG — 6 COMPLETELY DISTINCT VISUAL LANGUAGES */
    const spArr = Array.isArray(d.sparkline_7d) && d.sparkline_7d.length === 7
      ? d.sparkline_7d
      : [0, 0, 0, 0, 0, 0, 0].map((v, i) => ({ label: `D-${6 - i}`, total: v }));
    const pts = spArr.map((x) => Number(x.total || 0));
    const peak = Math.max(...pts);
    const padX = 12, w = 320, padTop = 9, padBot = 8, h = 64;

    let coords;
    if (peak <= 0) {
      coords = pts.map((_, i) => [padX + (i / (pts.length - 1)) * (w - padX * 2), h - padBot - 4]);
    } else {
      const minP = Math.min(...pts) * 0.72;
      const maxP = peak * 1.12;
      const spanP = Math.max(1, maxP - minP);
      coords = pts.map((v, i) => [
        padX + (i / (pts.length - 1)) * (w - padX * 2),
        (h - padBot) - ((v - minP) / spanP) * (h - padTop - padBot)
      ]);
    }

    function smoothPath(p) {
      let dStr = `M${p[0][0].toFixed(1)},${p[0][1].toFixed(1)}`;
      for (let i = 0; i < p.length - 1; i++) {
        const p0 = p[Math.max(0, i - 1)];
        const p1 = p[i];
        const p2 = p[i + 1];
        const p3 = p[Math.min(p.length - 1, i + 2)];
        const cp1x = p1[0] + (p2[0] - p0[0]) / 6;
        const cp1y = Math.min(h - padBot, Math.max(padTop, p1[1] + (p2[1] - p0[1]) / 6));
        const cp2x = p2[0] - (p3[0] - p1[0]) / 6;
        const cp2y = Math.min(h - padBot, Math.max(padTop, p2[1] - (p3[1] - p1[1]) / 6));
        dStr += ` C${cp1x.toFixed(1)},${cp1y.toFixed(1)} ${cp2x.toFixed(1)},${cp2y.toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
      }
      return dStr;
    }

    const linePath = smoothPath(coords);
    const areaPath = `${linePath} L${coords[coords.length - 1][0].toFixed(1)},${h - 2} L${coords[0][0].toFixed(1)},${h - 2} Z`;
    $("sparkSummary").textContent = `峰值 ${fmtNum(peak)} / 日`;

    const sparkEl = $("sparkSvg");
    sparkEl.setAttribute("aria-label", `近 7 天请求趋势，单日峰值 ${fmtNum(peak)} 次，今日 ${fmtNum(pts[6] || 0)} 次`);

    if (currentTheme === "vinyl-night") {
      /* 1) Eye-Care Hi-Fi Analog Equalizer LED Bricks (Low-blue-light sage + warm amber) */
      const colW = 24, gapX = (w - padX * 2 - colW * pts.length) / (pts.length - 1);
      const maxBricks = 9, brickH = 4.2, brickGap = 1.8;
      let eqSvg = `<line x1="${padX}" y1="${h - 4}" x2="${w - padX}" y2="${h - 4}" stroke="#cca059" stroke-opacity="0.24" stroke-width="1"/>`;
      pts.forEach((v, i) => {
        const bx = padX + i * (colW + gapX);
        const lit = peak > 0 ? Math.max(1, Math.round((v / peak) * maxBricks)) : 0;
        const title = `${escHtml(spArr[i].label || "")}：${fmtNum(v)} 次请求`;
        eqSvg += `<g><title>${title}</title>`;
        for (let b = 0; b < maxBricks; b++) {
          const by = h - 6 - (b + 1) * (brickH + brickGap);
          const isLit = b < lit;
          const fill = !isLit ? "rgba(204,160,89,0.08)" : (b >= maxBricks - 2 ? "#cca059" : (b >= maxBricks - 4 ? "#a3a86b" : "#6ba892"));
          eqSvg += `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${colW}" height="${brickH}" rx="1" fill="${fill}"/>`;
        }
        eqSvg += `</g>`;
      });
      sparkEl.innerHTML = eqSvg;
    } else if (currentTheme === "pop-day") {
      /* 2) Comic Hard-Outline Bar Chart with Offset Drop Shadow & Halftone Stripe on Peak */
      const barW = 22, gapX = (w - padX * 2 - barW * pts.length) / (pts.length - 1);
      let popSvg = `<defs><pattern id="popPeakHatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#ffd43b"/><line x1="0" y1="0" x2="0" y2="6" stroke="#1a1726" stroke-width="2.2"/></pattern></defs>
        <line x1="${padX}" y1="${h - 5}" x2="${w - padX}" y2="${h - 5}" stroke="#1a1726" stroke-width="2"/>`;
      pts.forEach((v, i) => {
        const bx = padX + i * (barW + gapX);
        const bh = peak > 0 ? Math.max(9, (v / peak) * (h - 16)) : 7;
        const by = h - 5 - bh;
        const isLast = i === pts.length - 1;
        const isPeak = peak > 0 && v === peak;
        const fill = isPeak ? "url(#popPeakHatch)" : (isLast ? "#ffd43b" : (i % 2 === 0 ? "#2450e3" : "#0c8f59"));
        const title = `${escHtml(spArr[i].label || "")}：${fmtNum(v)} 次请求`;
        popSvg += `<g><title>${title}</title>
          <rect x="${(bx + 2.5).toFixed(1)}" y="${(by + 2).toFixed(1)}" width="${barW}" height="${bh.toFixed(1)}" rx="3" fill="#1a1726"/>
          <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW}" height="${bh.toFixed(1)}" rx="3" fill="${fill}" stroke="#1a1726" stroke-width="2"/>
        </g>`;
      });
      sparkEl.innerHTML = popSvg;
    } else if (currentTheme === "paper-day") {
      /* 3) Eye-Care Xuan-Paper Bamboo-Slip Pillars + Muted Cinnabar Seal Cap */
      const barW = 14, gapX = (w - padX * 2 - barW * pts.length) / (pts.length - 1);
      let scSvg = `<defs><linearGradient id="slipGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2a6652" stop-opacity="0.82"/><stop offset="100%" stop-color="#2a6652" stop-opacity="0.22"/></linearGradient></defs>
        <line x1="${padX}" y1="${h - 5}" x2="${w - padX}" y2="${h - 5}" stroke="#7c6d58" stroke-width="1"/>`;
      pts.forEach((v, i) => {
        const bx = padX + i * (barW + gapX);
        const bh = peak > 0 ? Math.max(8, (v / peak) * (h - 15)) : 6;
        const by = h - 5 - bh;
        const title = `${escHtml(spArr[i].label || "")}：${fmtNum(v)} 次请求`;
        scSvg += `<g><title>${title}</title>
          <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW}" height="${bh.toFixed(1)}" rx="1.5" fill="url(#slipGrad)"/>
          <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW}" height="3" rx="1" fill="${i === pts.length - 1 ? "#ad4a41" : "#2a6652"}"/>
        </g>`;
      });
      sparkEl.innerHTML = scSvg;
    } else if (currentTheme === "lacquer-night") {
      /* 4) Authentic Chinese Urushi Lacquer Gilded Curve + Crimson Glaze Wash */
      sparkEl.innerHTML = `
        <defs>
          <linearGradient id="lacqWash" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#d85d87" stop-opacity="0.34"/>
            <stop offset="100%" stop-color="#d4af70" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        <line x1="${padX}" y1="${h - 4}" x2="${w - padX}" y2="${h - 4}" stroke="#d4af70" stroke-opacity="0.28" stroke-width="1"/>
        <path d="${areaPath}" fill="url(#lacqWash)"/>
        <path d="${linePath}" fill="none" stroke="#d4af70" stroke-width="2" stroke-linecap="round"/>
        ${coords.map((p, i) => {
          const isLast = i === coords.length - 1;
          const title = `${escHtml(spArr[i].label || "")}：${fmtNum(pts[i])} 次请求`;
          return isLast
            ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="6" fill="rgba(216,93,135,0.28)"/>
               <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.4" fill="#d85d87" stroke="#d4af70" stroke-width="1.3"><title>${title}</title></circle>`
            : `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="2.4" fill="#1a1014" stroke="#d4af70" stroke-width="1.3"><title>${title}</title></circle>`;
        }).join("")}
      `;
    } else if (currentTheme === "star-night") {
      /* 5) Pure Cool Silver & Ice-Cyan Constellation Polyline (ZERO Gold) */
      const polyPts = coords.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      sparkEl.innerHTML = `
        <line x1="${padX}" y1="${(h / 2).toFixed(1)}" x2="${w - padX}" y2="${(h / 2).toFixed(1)}" stroke="#c8dcf4" stroke-opacity="0.16" stroke-width="1" stroke-dasharray="2 5"/>
        <polyline points="${polyPts}" fill="none" stroke="#a3e0ff" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.78"/>
        ${coords.map((p, i) => {
          const isLast = i === coords.length - 1;
          const title = `${escHtml(spArr[i].label || "")}：${fmtNum(pts[i])} 次请求`;
          const col = i % 2 ? "#5eead4" : "#7cd0ff";
          return isLast
            ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="8" fill="rgba(124,208,255,0.20)"/>
               <path d="M${p[0].toFixed(1)} ${(p[1] - 7).toFixed(1)}v14M${(p[0] - 7).toFixed(1)} ${p[1].toFixed(1)}h14" stroke="#e2eeff" stroke-width="1.1"/>
               <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.1" fill="#edf4ff"><title>${title}</title></circle>`
            : `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="5" fill="${col}" opacity="0.18"/>
               <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="2.4" fill="${col}"><title>${title}</title></circle>`;
        }).join("")}
      `;
    } else if (currentTheme === "glass-day" || currentTheme === "glass-night") {
      /* 7) Optical Liquid Glass Luminous Hairline Spline + Crystal Lens Focal Node */
      const isNightGlass = currentTheme === "glass-night";
      const lineStroke = isNightGlass ? "#dce4f0" : "#1e4b6e";
      const glowFill = isNightGlass ? "#cbd5e1" : "#3b6b94";
      const dotCore = isNightGlass ? "#0f1217" : "#ffffff";
      sparkEl.innerHTML = `
        <defs>
          <linearGradient id="lgSparkWash" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${glowFill}" stop-opacity="${isNightGlass ? "0.24" : "0.22"}"/>
            <stop offset="100%" stop-color="${glowFill}" stop-opacity="0.0"/>
          </linearGradient>
        </defs>
        <line x1="${padX}" y1="${(h - 5).toFixed(1)}" x2="${w - padX}" y2="${(h - 5).toFixed(1)}" stroke="var(--border)" stroke-width="1"/>
        <path d="${areaPath}" fill="url(#lgSparkWash)"/>
        <path d="${linePath}" fill="none" stroke="${lineStroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        ${coords.map((p, i) => {
          const isLast = i === coords.length - 1;
          const title = `${escHtml(spArr[i].label || "")}：${fmtNum(pts[i])} 次请求`;
          return isLast
            ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="7" fill="${glowFill}" fill-opacity="0.22"/>
               <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.4" fill="${lineStroke}" stroke="#ffffff" stroke-opacity="${isNightGlass ? "0.85" : "0.95"}" stroke-width="1.3"><title>${title}</title></circle>`
            : `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="2.4" fill="${dotCore}" stroke="${lineStroke}" stroke-opacity="0.72" stroke-width="1.3"><title>${title}</title></circle>`;
        }).join("")}
      `;
    } else {
      /* 6) Sky-Day: Glossy Soda Wave + Specular Bubble Nodes */
      sparkEl.innerHTML = `
        <defs>
          <linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#0088cc" stop-opacity="0.30"/>
            <stop offset="100%" stop-color="#0a9e80" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        <line x1="${padX}" y1="${(h / 2).toFixed(1)}" x2="${w - padX}" y2="${(h / 2).toFixed(1)}" stroke="var(--border)" stroke-width="1" stroke-dasharray="3 4"/>
        <path d="${areaPath}" fill="url(#sparkGrad)"/>
        <path d="${linePath}" fill="none" stroke="var(--primary)" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>
        ${coords.map((p, i) => {
          const isLast = i === coords.length - 1;
          const title = `${escHtml(spArr[i].label || "")}：${fmtNum(pts[i])} 次请求`;
          return isLast
            ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="6.5" fill="rgba(0,136,204,0.22)"/>
               <circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.8" fill="#0068b8" stroke="#ffffff" stroke-width="1.6"><title>${title}</title></circle>
               <circle cx="${(p[0] - 1.2).toFixed(1)}" cy="${(p[1] - 1.2).toFixed(1)}" r="1" fill="#ffffff"/>`
            : `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.2" fill="#e6f7ff" stroke="#0068b8" stroke-width="1.6"><title>${title}</title></circle>`;
        }).join("")}
      `;
    }

    /* Token & Implicit Prefix Cache Radar (GPU transform: scaleX) */
    const promptTk = Number(d.prompt_tokens || 0);
    const cachedTk = Number(d.cached_tokens || 0);
    const thoughtTk = Number(d.thought_tokens || 0);
    const outputTk = Number(d.output_tokens != null ? d.output_tokens : Math.max(0, Number(d.completion_tokens || 0) - thoughtTk));
    const grandTotal = promptTk + thoughtTk + outputTk;
    const cacheRate = promptTk > 0 ? ((cachedTk / promptTk) * 100).toFixed(1) : "0.0";

    $("cacheHitBadge").innerHTML = `
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
      隐式缓存命中 ${cacheRate}%
    `;
    setRollingText($("tokenGrandTotal"), fmtTok(grandTotal));
    $("tokenCacheSaveHint").textContent = grandTotal > 0
      ? (cachedTk > 0 ? `隐式前缀缓存已命中 ${fmtTok(cachedTk)} 输入算力（占总输入 ${cacheRate}%）` : "当前周期暂未命中隐式前缀缓存")
      : "暂无算力消耗记录";

    const meters = [
      { key: "prompt", name: "输入 Prompt 总量", val: fmtTok(promptTk), pct: grandTotal > 0 ? (promptTk / grandTotal) * 100 : 0, color: "var(--primary)", dotColor: "var(--primary)", extra: grandTotal > 0 ? `占比 ${((promptTk / grandTotal) * 100).toFixed(1)}%` : "0%" },
      { key: "cached", name: "隐式前缀缓存命中", val: fmtTok(cachedTk), pct: promptTk > 0 ? (cachedTk / promptTk) * 100 : 0, color: "linear-gradient(90deg, var(--cache), var(--cache-glow))", isGradient: true, dotColor: "var(--cache)", extra: `命中输入 ${cacheRate}%` },
      { key: "thought", name: "思考消耗（含隐性思考）", val: fmtTok(thoughtTk), pct: grandTotal > 0 ? (thoughtTk / grandTotal) * 100 : 0, color: "var(--think)", dotColor: "var(--think)", extra: grandTotal > 0 ? `占比 ${((thoughtTk / grandTotal) * 100).toFixed(1)}%` : "0%" },
      { key: "output", name: "可见正文输出", val: fmtTok(outputTk), pct: grandTotal > 0 ? (outputTk / grandTotal) * 100 : 0, color: "var(--accent)", dotColor: "var(--accent)", extra: grandTotal > 0 ? `占比 ${((outputTk / grandTotal) * 100).toFixed(1)}%` : "0%" }
    ];
    const radarBox = $("tokenRadarList");
    if (radarBox) {
      if (!radarBox.querySelector(".meter-item")) {
        radarBox.innerHTML = meters.map((m) => `
          <div class="meter-item" data-meter="${m.key}">
            <div class="meter-top">
              <span class="meter-name">
                <i class="swatch-dot" style="background:${m.dotColor}" aria-hidden="true"></i>
                ${m.name}
              </span>
              <span class="meter-val num">
                <span class="meter-val-num"></span>
                <span class="meter-extra"></span>
              </span>
            </div>
            <div class="meter-track">
              <div class="meter-fill" style="transform:scaleX(0);${m.isGradient ? `background:${m.color}` : `background-color:${m.color}`};"></div>
            </div>
          </div>
        `).join("");
      }
      meters.forEach((m) => {
        const row = radarBox.querySelector(`.meter-item[data-meter="${m.key}"]`);
        if (!row) return;
        const valEl = row.querySelector(".meter-val-num");
        const extraEl = row.querySelector(".meter-extra");
        const fillEl = row.querySelector(".meter-fill");
        const ratio = m.pct > 0 ? Math.min(1, Math.max(0.03, m.pct / 100)).toFixed(3) : "0";
        if (valEl) setRollingText(valEl, m.val);
        if (extraEl) extraEl.textContent = m.extra;
        if (fillEl) fillEl.style.transform = `scaleX(${ratio})`;
      });
    }

    renderModelStats(d.models || []);
  }

  function modelDetailKey(modelName) {
    return `${currentRange}::${modelName}`;
  }

  function buildModelPulseReadoutHtml(c) {
    if (!c) return `<span class="muted-note">暂无近期单次脉搏样本</span>`;
    const totalT = Number(c.total_time || 0);
    const ttftTxt = c.ttft != null ? `首字 ${Number(c.ttft).toFixed(2)}s` : "";
    const tpsTxt = c.tps != null ? `${c.tps_approx ? "≈" : ""}${Number(c.tps).toFixed(1)} tok/s` : "";
    const perfParts = [`耗时 ${totalT.toFixed(2)}s`, ttftTxt, tpsTxt].filter(Boolean).join(" · ");
    let tokTxt = "—";
    if (c.has_usage) {
      const cachePart = c.cached_tk > 0 ? `(缓 ${Number(c.cache_pct || 0).toFixed(0)}%)` : "";
      tokTxt = `入 ${fmtTok(c.p_tk)}${cachePart} / 思 ${fmtTok(c.th_tk)} / 正 ${fmtTok(c.out_tk)}`;
    } else if (c.out_chars > 0) {
      tokTxt = `${fmtNum(c.out_chars)} 字`;
    }
    const tags = [];
    if (c.sandbox) tags.push("抗截断");
    if (c.prefill) tags.push("预填充");
    if (c.search) tags.push("联网");
    if (c.tool_calls) tags.push("工具");
    const tagStr = tags.length ? tags.map((t) => `<span class="mini-tag">${t}</span>`).join("") : "";
    return `
      <div class="mi-readout-left">
        <span class="mono muted-note" title="${escHtml(c.full_time || "")}">${escHtml(c.time || "")}</span>
        ${renderRecordFinishPill(c)}
        <span class="pill">${escHtml(c.cred || "—")}</span>
        ${c.mode ? `<span class="muted-note">${escHtml(c.mode)}</span>` : ""}
        ${c.thinking && c.thinking !== "—" ? `<span class="muted-note">思考 ${escHtml(c.thinking)}</span>` : ""}
        ${tagStr}
      </div>
      <div class="mi-readout-right num">
        <span>${escHtml(perfParts)}</span>
        <span class="muted-note">·</span>
        <span>${escHtml(tokTxt)}</span>
      </div>
    `;
  }

  function renderModelInsightHtml(modelName) {
    const key = modelDetailKey(modelName);
    const det = modelDetailCache[key];
    if (!det) {
      return `<div class="mi-loading">正在读取模型性能画像…</div>`;
    }
    const calls = Number(det.calls || 0);
    const ok = Number(det.ok || 0);
    const err = Number(det.err || 0);
    const retries = Number(det.retries || 0);
    const trunc = Number(det.trunc || 0);
    const exCalls = Number(det.express_calls || 0);
    const ckCalls = Number(det.cookie_calls || 0);
    const exPct = calls > 0 ? Math.round((exCalls / calls) * 100) : 0;
    const ckPct = calls > 0 ? Math.max(0, 100 - exPct) : 0;

    const avgTotTk = Number(det.avg_total_tk || 0);
    const avgPTk = Number(det.avg_prompt_tk || 0);
    const avgCTk = Number(det.avg_cached_tk || 0);
    const avgThTk = Number(det.avg_thought_tk || 0);
    const avgOTk = Number(det.avg_output_tk || 0);

    const avgTotT = det.avg_total_time != null ? Number(det.avg_total_time) : null;
    const avgConnT = det.avg_conn_time != null ? Number(det.avg_conn_time) : 0;
    const avgThinkT = det.avg_think_time != null ? Number(det.avg_think_time) : 0;
    const avgBodyT = det.avg_body_time != null ? Number(det.avg_body_time) : 0;
    const tSum = Math.max(0.01, avgConnT + avgThinkT + avgBodyT);

    const spreadTxt = det.p50_time != null
      ? `快 ${Number(det.min_time).toFixed(2)}s · 中位 ${Number(det.p50_time).toFixed(2)}s · 慢 ${Number(det.max_time).toFixed(2)}s`
      : "暂无近期波动样本";

    const modeTop = Array.isArray(det.mode_dist) && det.mode_dist.length
      ? det.mode_dist.slice(0, 2).map((x) => `${x.label} ${Math.round(x.pct)}%`).join(" / ")
      : "暂无模式样本";
    const thinkTop = Array.isArray(det.thinking_dist) && det.thinking_dist.length
      ? det.thinking_dist.slice(0, 2).map((x) => `${x.label} ${Math.round(x.pct)}%`).join(" / ")
      : "—";

    const recent = Array.isArray(det.recent_calls) ? det.recent_calls : [];
    const maxBarT = recent.reduce((mx, x) => Math.max(mx, Number(x.total_time || 0)), 0.1);
    let selIdx = modelPulseSelected[key];
    if (typeof selIdx !== "number" || selIdx < 0 || selIdx >= recent.length) {
      selIdx = Math.max(0, recent.length - 1);
      modelPulseSelected[key] = selIdx;
    }

    const timingHtml = avgTotT != null
      ? `
        <div class="mi-timing">
          <div class="timing-head">
            <span>平均耗时结构（三段均摊）</span>
            <span class="num">均总耗时 ${avgTotT.toFixed(2)}s${det.avg_tps != null ? ` · 均速 ${Number(det.avg_tps).toFixed(1)} tok/s` : ""}</span>
          </div>
          <div class="timing-bar">
            <div class="t-conn" style="width:${((avgConnT / tSum) * 100).toFixed(1)}%"></div>
            ${avgThinkT > 0 ? `<div class="t-think" style="width:${((avgThinkT / tSum) * 100).toFixed(1)}%"></div>` : ""}
            ${avgBodyT > 0 ? `<div class="t-gen" style="width:${((avgBodyT / tSum) * 100).toFixed(1)}%"></div>` : ""}
          </div>
          <div class="timing-legend num">
            <span><i class="swatch-dot" style="background:var(--warning)" aria-hidden="true"></i> 连接/首字 ${avgConnT.toFixed(2)}s</span>
            <span><i class="swatch-dot" style="background:var(--think)" aria-hidden="true"></i> 思考 ${avgThinkT.toFixed(2)}s</span>
            <span><i class="swatch-dot" style="background:var(--accent)" aria-hidden="true"></i> 吐字 ${avgBodyT.toFixed(2)}s</span>
          </div>
        </div>
      `
      : "";

    const barsHtml = recent.length
      ? `
        <div class="mi-bars" role="list" aria-label="最近 ${recent.length} 次调用耗时脉搏">
          ${recent.map((c, idx) => {
            const hPct = Math.round(Math.max(20, Math.min(100, (Number(c.total_time || 0.1) / maxBarT) * 100)));
            const cls = c.group === "err"
              ? "is-err"
              : (c.group === "cancel" ? "is-cancel" : ((c.badge_type === "retry_ok" || c.badge_type === "trunc") ? "is-warn" : "is-ok"));
            const active = idx === selIdx ? " is-active" : "";
            return `<button type="button" class="mi-bar ${cls}${active}" style="--bar-h:${hPct}%" data-model="${escHtml(modelName)}" data-idx="${idx}" onmouseenter="selectModelPulse(this.dataset.model, ${idx})" onfocus="selectModelPulse(this.dataset.model, ${idx})" onclick="selectModelPulse(this.dataset.model, ${idx})" aria-label="${escHtml(c.time || "")}，耗时 ${Number(c.total_time || 0).toFixed(2)} 秒，${c.group === "ok" ? "成功" : (c.group === "cancel" ? "已取消" : "失败")}"></button>`;
          }).join("")}
        </div>
        <div class="mi-readout" data-mi-readout="${escHtml(modelName)}">
          ${buildModelPulseReadoutHtml(recent[selIdx])}
        </div>
      `
      : `<div class="muted-note">当前时间范围内暂无保留在最近 500 条中的单次脉搏样本。</div>`;

    return `
      <div class="mi-grid">
        <div class="mi-cell">
          <div class="mi-label">成败与重试细账</div>
          <div class="mi-val num">成功 ${fmtNum(ok)} · 失败 ${fmtNum(err)}</div>
          <div class="mi-sub num">重试 ${fmtNum(retries)} 次${trunc > 0 ? ` · 截断 ${fmtNum(trunc)} 次` : " · 无截断"}</div>
        </div>
        <div class="mi-cell">
          <div class="mi-label">单次平均 Token</div>
          <div class="mi-val num">${avgTotTk > 0 ? fmtTok(avgTotTk) + " / 次" : "—"}</div>
          <div class="mi-sub num">入 ${fmtTok(avgPTk)} · 缓 ${fmtTok(avgCTk)} · 思 ${fmtTok(avgThTk)} · 正 ${fmtTok(avgOTk)}</div>
        </div>
        <div class="mi-cell">
          <div class="mi-label">耗时均值与波动</div>
          <div class="mi-val num">${avgTotT != null ? `均 ${avgTotT.toFixed(2)}s` : "—"}${det.avg_ttft != null ? ` · 首字 ${Number(det.avg_ttft).toFixed(2)}s` : ""}</div>
          <div class="mi-sub num">${escHtml(spreadTxt)}</div>
        </div>
        <div class="mi-cell">
          <div class="mi-label">通道与调用习惯</div>
          <div class="mi-val num">Express ${exPct}% / Cookie ${ckPct}%</div>
          <div class="mi-sub">${escHtml(modeTop)} · 思考 ${escHtml(thinkTop)}</div>
        </div>
      </div>
      ${timingHtml}
      <div class="mi-pulse">
        <div class="mi-pulse-head">
          <span class="mi-pulse-title">近期调用脉搏（最近 ${recent.length} 次 · 左旧右新，悬停或轻点查看单次指标）</span>
          <button type="button" class="btn btn-ghost btn-sm" data-model="${escHtml(modelName)}" onclick="jumpToModelRecords(this.dataset.model)">去调用记录查看明细 →</button>
        </div>
        ${barsHtml}
      </div>
    `;
  }

  function updateExpandedModelInsightDom(modelName) {
    if (!modelName || expandedModelName !== modelName) return;
    const box = $("modelStatsList");
    if (!box) return;
    const panels = box.querySelectorAll("[data-model-insight]");
    for (let i = 0; i < panels.length; i++) {
      if (panels[i].dataset.modelInsight === modelName) {
        panels[i].innerHTML = renderModelInsightHtml(modelName);
        break;
      }
    }
  }

  async function fetchModelDetail(modelName, opts) {
    if (!modelName) return;
    const key = modelDetailKey(modelName);
    if (modelDetailInFlight[key]) return;
    modelDetailInFlight[key] = true;
    try {
      const r = await apiFetch(
        "/api/stats/model/" + encodeURIComponent(modelName) + "?range=" + encodeURIComponent(currentRange)
      );
      if (!r.ok) return;
      const d = await r.json();
      modelDetailCache[key] = d;
      if (expandedModelName === modelName) {
        updateExpandedModelInsightDom(modelName);
      }
    } catch (e) {
      if (!(opts && opts.silent) && expandedModelName === modelName) {
        const box = $("modelStatsList");
        if (box) {
          box.querySelectorAll("[data-model-insight]").forEach((p) => {
            if (p.dataset.modelInsight === modelName) {
              p.innerHTML = `<div class="mi-loading">模型画像加载失败，请稍后重试。</div>`;
            }
          });
        }
      }
    } finally {
      delete modelDetailInFlight[key];
    }
  }

  window.toggleModelInsight = function (modelName) {
    if (!modelName) return;
    expandedModelName = (expandedModelName === modelName) ? "" : modelName;
    const box = $("modelStatsList");
    const entries = box ? box.querySelectorAll(".model-entry") : null;
    if (entries && entries.length) {
      entries.forEach((entry) => {
        const mName = entry.dataset.modelEntry;
        const isOpen = mName === expandedModelName;
        entry.classList.toggle("is-open", isOpen);
        const rowBtn = entry.querySelector(".model-row");
        if (rowBtn) rowBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
        const wrap = entry.querySelector(".model-insight-wrap");
        if (wrap) {
          wrap.classList.toggle("is-open", isOpen);
          wrap.setAttribute("aria-hidden", isOpen ? "false" : "true");
          setElInert(wrap, !isOpen);
        }
        if (isOpen) {
          const panel = entry.querySelector("[data-model-insight]");
          if (panel) panel.innerHTML = renderModelInsightHtml(mName);
        }
      });
    } else if (lastStatsPayload) {
      renderModelStats(lastStatsPayload.models || []);
    }
    if (expandedModelName && !modelDetailCache[modelDetailKey(expandedModelName)]) {
      fetchModelDetail(expandedModelName);
    }
  };

  window.selectModelPulse = function (modelName, idx) {
    const key = modelDetailKey(modelName);
    const det = modelDetailCache[key];
    if (!det || !Array.isArray(det.recent_calls)) return;
    const numIdx = Number(idx);
    if (numIdx < 0 || numIdx >= det.recent_calls.length) return;
    modelPulseSelected[key] = numIdx;
    const box = $("modelStatsList");
    if (!box) return;
    let panel = null;
    box.querySelectorAll("[data-model-insight]").forEach((p) => {
      if (p.dataset.modelInsight === modelName) panel = p;
    });
    if (!panel) return;
    panel.querySelectorAll(".mi-bar").forEach((b) => {
      b.classList.toggle("is-active", Number(b.dataset.idx) === numIdx);
    });
    const readout = panel.querySelector("[data-mi-readout]");
    if (readout) {
      readout.innerHTML = buildModelPulseReadoutHtml(det.recent_calls[numIdx]);
    }
  };

  window.jumpToModelRecords = function (modelName) {
    recModelFilter = String(modelName || "").trim();
    recFilter = "all";
    document.querySelectorAll("[data-recfilter]").forEach((b) => {
      const on = b.dataset.recfilter === "all";
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    recordsDirty = true;
    logsSubMode = "records";
    applyTab("logs");
    window.setLogsSub("records");
    syncSegFor($("fltRecAll"), { instant: true });
  };

  function renderModelStats(rawList) {
    const list = Array.isArray(rawList) ? rawList.slice() : [];
    const box = $("modelStatsList");
    const expandWrap = $("modelExpandWrap");
    if (!list.length) {
      expandedModelName = "";
      box.innerHTML = `<div class="empty-state" data-empty="models">
        <p>当前时间范围内暂无模型调用记录。发一次连通实测或接入客户端后，此处将自动展示各模型调用量、缓存占比与响应速度。</p>
        <button type="button" class="btn btn-ghost btn-sm" onclick="jumpToModelTest()">前往连通实测</button>
      </div>`;
      expandWrap.innerHTML = "";
      return;
    }
    list.sort((a, b) => {
      if (modelSort === "calls") return (b.calls - a.calls) || (b.total_tk - a.total_tk);
      return (b.total_tk - a.total_tk) || (b.calls - a.calls);
    });
    const visible = showAllModels ? list : list.slice(0, 6);
    if (expandedModelName && !visible.some((x) => x.model === expandedModelName)) {
      expandedModelName = "";
    }
    box.innerHTML = visible.map((m) => {
      const pTk = Number(m.prompt_tk || 0);
      const cTk = Number(m.cached_tk || 0);
      const thTk = Number(m.thought_tk || 0);
      const oTk = Number(m.output_tk || 0);
      const total = Math.max(0, Number(m.total_tk || (pTk + thTk + oTk)));
      const rateNum = m.calls > 0 ? (m.ok / m.calls) * 100 : 0;
      const rate = rateNum.toFixed(1);
      const rateCls = rateNum >= 97 ? "success" : (rateNum >= 90 ? "warning" : "danger");
      const inPct = total > 0 ? (pTk / total) * 100 : 0;
      const cacheInPromptPct = pTk > 0 ? (cTk / pTk) * 100 : 0;
      const thinkPct = total > 0 ? (thTk / total) * 100 : 0;
      const outPct = total > 0 ? (oTk / total) * 100 : 0;
      const ttftTxt = m.avg_ttft != null ? `${Number(m.avg_ttft).toFixed(2)}s` : "—";
      const tpsTxt = m.avg_tps != null ? `${Number(m.avg_tps).toFixed(1)} tok/s` : "—";
      const isOpen = expandedModelName === m.model;
      return `
        <div class="model-entry${isOpen ? " is-open" : ""}" data-model-entry="${escHtml(m.model)}">
          <button type="button" class="model-row" data-model="${escHtml(m.model)}" aria-expanded="${isOpen ? "true" : "false"}" onclick="toggleModelInsight(this.dataset.model)">
            <div class="model-id">
              <div class="model-name mono" translate="no" title="${escHtml(m.model)}">${escHtml(m.model)}</div>
              <div class="model-sub">${escHtml(m.channel || "Express")} 通道 · 缓存 ${cacheInPromptPct.toFixed(0)}%</div>
            </div>
            <div class="model-calls num">
              <strong>${fmtNum(m.calls)} 次</strong>
              <span class="pill ${rateCls}">${rate}%</span>
            </div>
            <div class="stacked-bar-wrap">
              <div class="stacked-bar" title="输入 ${fmtTok(pTk)} (含缓存 ${fmtTok(cTk)}) / 思考 ${fmtTok(thTk)} / 正文 ${fmtTok(oTk)}">
                <div class="seg-in" style="width:${inPct.toFixed(1)}%">
                  <div class="seg-cache-overlay" style="width:${cacheInPromptPct.toFixed(1)}%"></div>
                </div>
                <div class="seg-think" style="width:${thinkPct.toFixed(1)}%"></div>
                <div class="seg-out" style="width:${outPct.toFixed(1)}%"></div>
              </div>
              <div class="stacked-caption num">
                <span>入 ${fmtTok(pTk)}</span>
                <span class="text-primary-val">缓 ${fmtTok(cTk)}</span>
                <span>思 ${fmtTok(thTk)}</span>
                <span>出 ${fmtTok(oTk)}</span>
              </div>
            </div>
            <div class="model-perf num">
              <span class="perf-chip">首字 <strong>${ttftTxt}</strong></span>
              <span class="perf-chip">速度 <strong>${tpsTxt}</strong></span>
            </div>
            <div class="model-total num">
              <span>${total > 0 ? fmtTok(total) : "—"}</span>
              <svg aria-hidden="true" class="model-chevron" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
            </div>
          </button>
          <div class="model-insight-wrap${isOpen ? " is-open" : ""}" aria-hidden="${isOpen ? "false" : "true"}"${isOpen ? "" : " inert"}>
            <div class="collapse-inner">
              <div class="model-insight" data-model-insight="${escHtml(m.model)}">
                ${isOpen ? renderModelInsightHtml(m.model) : ""}
              </div>
            </div>
          </div>
        </div>
      `;
    }).join("");

    if (list.length > 6) {
      expandWrap.innerHTML = `<button type="button" class="btn btn-ghost btn-sm" onclick="toggleShowAllModels()">${showAllModels ? "收起至前 6 项" : `展开全部 ${list.length} 个已调用模型`}</button>`;
    } else {
      expandWrap.innerHTML = "";
    }
  }

  /* ── Real Live Stream X-Ray Polling & Abort ── */
  function updateAvatarMood(activeList) {
    const list = Array.isArray(activeList) ? activeList : [];
    const hasWarnOrErr = list.some((it) => (Number(it.retries || 0) > 0) || it.status === "error" || it.status === "trunc");
    const hasRunning = list.some((it) => !it.finished);
    let mood = "idle";
    let label = "429 娘 · 待命守护中";
    if (hasWarnOrErr) { mood = "warn"; label = "429 娘 · 检测到重试或异常波动"; }
    else if (hasRunning) { mood = "streaming"; label = "429 娘 · 正在实时流式推理中"; }
    if (document.body) document.body.setAttribute("data-avatar-mood", mood);
    document.querySelectorAll(".avatar-ring").forEach((el) => el.setAttribute("title", label));
  }

  async function fetchLive() {
    try {
      const r = await apiFetch("/api/live");
      if (!r.ok) return;
      const d = await r.json();
      const active = Array.isArray(d.active) ? d.active : [];
      updateAvatarMood(active);
      renderLivePulse(active);
      const runningNow = active.filter((it) => !it.finished).length;
      if (lastLiveCount > 0 && runningNow === 0) {
        recordsDirty = true;
        modelDetailCache = {};
        fetchStats();
        if (currentTab === "logs" && logsSubMode === "records") {
          fetchRecords({ reset: true });
        }
        loadExpressKeysQuiet();
        loadRuntime();
      }
      lastLiveCount = runningNow;
    } catch (e) {}
  }

  function renderLivePulse(active) {
    const wrap = $("pulseWrapper");
    const stack = $("pulseStack");
    const liveWave = $("mobLiveWave");
    const hasRunning = Array.isArray(active) && active.some((it) => !it.finished);
    if (liveWave) liveWave.classList.toggle("is-hidden", !hasRunning);
    if (!wrap || !stack) return;
    if (!active.length) {
      wrap.classList.remove("open");
      return;
    }
    stack.innerHTML = active.map((it) => {
      const isFin = Boolean(it.finished);
      const st = it.status || (isFin ? "ok" : "running");
      const ph = it.phase || "connecting";

      let s0Cls, s1Cls, s2Cls, s3Cls;
      if (isFin) {
        s0Cls = "done";
        s1Cls = it.think_sec != null ? "done" : "";
        s2Cls = (st === "ok" || st === "trunc" || it.chars > 0) ? "done" : "";
        s3Cls = st === "error" ? "err" : (st === "trunc" || st === "cancelled" ? "warn" : "done");
      } else {
        s0Cls = ph === "connecting" || ph === "retrying" ? "active" : "done";
        s1Cls = ph === "thinking" ? "active" : (ph === "streaming" || ph === "finishing" ? "done" : "");
        s2Cls = ph === "streaming" ? "active" : (ph === "finishing" ? "done" : "");
        s3Cls = ph === "finishing" ? "active" : "";
      }

      const s0Txt = (!isFin && ph === "retrying")
        ? escHtml(it.note || `重试第 ${it.retries} 次`)
        : (it.conn_sec != null ? `${Number(it.conn_sec).toFixed(2)}s 完成` : (isFin ? "已完成握手" : `连接中（${escHtml(it.cred_label)}）`));
      const s1Txt = it.think_sec != null
        ? `${(!isFin && ph === "thinking") ? "推理中" : "完成"} ${Number(it.think_sec).toFixed(1)}s`
        : (isFin || ph === "streaming" ? "无显式思考" : "等待中");
      const s2Txt = it.chars > 0
        ? `${fmtNum(it.chars)} 字${it.tps_est ? ` · ≈${it.tps_est} tok/s` : ""}`
        : (isFin ? (st === "error" ? "未产出正文" : "已结束") : (it.is_stream ? "等待正文首字" : "整包生成中"));

      let s3Title = "4. 通道守护";
      let s3Txt = it.sandbox_active ? "compose_reply 尾窗守护" : "原生直出";
      const rawPulseFr = String(it.finish_reason || "").toUpperCase();
      const isPulseMalformed = rawPulseFr.includes("MALFORMED") || rawPulseFr.includes("UNEXPECTED");
      if (isFin) {
        s3Title = "4. 完成状态";
        if (st === "error") {
          const errCodeTxt = escHtml(it.finish_reason || "失败");
          s3Txt = it.note ? `${errCodeTxt} (${escHtml(it.note)})` : errCodeTxt;
        } else if (st === "cancelled") {
          s3Txt = escHtml(it.note || "请求已中止");
        } else {
          const frHuman = st === "trunc"
            ? (isPulseMalformed ? `格式中断 · ${escHtml(rawPulseFr)}` : "达上限截断")
            : (rawPulseFr === "TOOL_CALLS" ? "工具调用完成" : "正常完成");
          const extras = [];
          if (it.cache_pct != null && Number(it.cache_pct) > 0) extras.push(`缓存 ${Number(it.cache_pct).toFixed(0)}%`);
          else if (it.sandbox_active) extras.push("尾窗守护");
          s3Txt = extras.length ? `${frHuman} (${extras.join(", ")})` : frHuman;
        }
      }

      const credText = it.project_id ? `${it.cred_label} (${it.project_id})` : it.cred_label;
      let cardCls = "pulse-card";
      let headTitle = it.is_stream ? "正在处理流式请求" : "正在处理非流式请求";
      let statusBadge = it.sandbox_active ? `<span class="pill success">抗截断守护中</span>` : "";
      if (isFin) {
        cardCls += " finished";
        const pulseRetries = Number(it.retries || 0);
        if (st === "error") { cardCls += " finished-err"; headTitle = "请求失败"; statusBadge = `<span class="pill danger" translate="no">${escHtml(it.finish_reason || "失败")}</span>`; }
        else if (st === "cancelled") { cardCls += " finished-warn"; headTitle = "请求已中止"; statusBadge = `<span class="pill warning">已中止</span>`; }
        else if (st === "trunc") { cardCls += " finished-warn"; headTitle = "请求已结束"; statusBadge = `<span class="pill ${isPulseMalformed ? "danger" : "warning"}">${isPulseMalformed ? "格式中断" : "截断（达上限）"}</span>`; }
        else { headTitle = "请求已完成"; statusBadge = pulseRetries > 0 ? `<span class="pill warning">成功（重试×${pulseRetries}）</span>` : `<span class="pill success">成功</span>`; }
      }

      const canRetry = !isFin && !it.aborted && (it.can_retry !== undefined ? Boolean(it.can_retry) : Number(it.chars || 0) === 0);
      const retryTip = canRetry
        ? "保持前端不断连，立即取消当前卡顿上游并换钥重新发起"
        : "已开始输出正文，无法无痕重发；如需停止请点中止";

      const rightCtrl = isFin
        ? `<span class="num secondary-note">总耗时 ${Number(it.elapsed_sec || 0).toFixed(1)}s</span>
           <span class="pill num" title="无新请求将自动收起">${Number(it.linger_remain || 5)}s 后收起</span>
           <button type="button" class="btn-icon pulse-dismiss-btn" onclick="dismissLivePulse()" aria-label="收起脉冲卡片" title="立即收起">
             <svg aria-hidden="true" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
           </button>`
        : `<span class="num secondary-note pulse-elapsed">已耗时 ${Number(it.elapsed_sec || 0).toFixed(1)}s</span>
           <span class="pulse-btn-group">
             <button type="button" class="btn btn-ghost btn-sm pulse-retry-btn" ${canRetry ? "" : "disabled"} onclick="retryLiveReq('${escHtml(it.req_id)}', this)" title="${retryTip}">
               <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
               重发
             </button>
             <button type="button" class="btn btn-danger-soft btn-sm pulse-abort-btn" ${it.aborted ? "disabled" : ""} onclick="abortLiveReq('${escHtml(it.req_id)}', this)">
               <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
               ${it.aborted ? "中止中…" : "中止"}
             </button>
           </span>`;

      return `
        <div class="${cardCls}">
          <div class="pulse-top">
            <div class="pulse-id">
              <span class="live-dot" aria-hidden="true"></span>
              <span class="pulse-head-title">${headTitle}</span>
              <span class="pill primary mono" translate="no">${escHtml(it.model)}</span>
              <span class="pill pulse-cred-pill">${escHtml(credText)}</span>
              ${statusBadge}
              ${it.retries > 0 ? `<span class="pill warning">重试 ×${it.retries}</span>` : ""}
            </div>
            <div class="flex-row pulse-ctrl-row">${rightCtrl}</div>
          </div>
          <div class="pulse-steps">
            <div class="pulse-step ${s0Cls}">
              <div class="pulse-step-title">1. 选钥建连</div>
              <div class="pulse-step-meta num">${s0Txt}</div>
            </div>
            <div class="pulse-step ${s1Cls}">
              <div class="pulse-step-title">2. 深度思考</div>
              <div class="pulse-step-meta num">${s1Txt}</div>
            </div>
            <div class="pulse-step ${s2Cls}">
              <div class="pulse-step-title">3. 正文吐字</div>
              <div class="pulse-step-meta num">${s2Txt}</div>
            </div>
            <div class="pulse-step ${s3Cls}">
              <div class="pulse-step-title">${s3Title}</div>
              <div class="pulse-step-meta num">${s3Txt}</div>
            </div>
          </div>
        </div>
      `;
    }).join("");
    wrap.classList.add("open");
  }

  window.retryLiveReq = async function (reqId, btnEl) {
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = "重发中…";
    }
    try {
      const r = await apiFetch("/api/live/" + encodeURIComponent(reqId) + "/retry", { method: "POST" });
      const d = await r.json().catch(() => ({}));
      if (r.ok) showToast("已触发手动重发（前端保持不断连）");
      else showToast(d.error || "当前状态无法无痕重发", { type: r.status === 409 ? "error" : "info" });
      await fetchLive();
      setTimeout(() => fetchLive(), 220);
      setTimeout(() => fetchLive(), 600);
    } catch (e) {
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = "重发";
      }
      showToast("发送重发指令失败，请检查网络连接后重试。", { type: "error" });
    }
  };

  window.abortLiveReq = async function (reqId, btnEl) {
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = "中止中…";
    }
    try {
      const r = await apiFetch("/api/live/" + encodeURIComponent(reqId) + "/abort", { method: "POST" });
      if (r.ok) showToast("已触发即时中止，正在关闭上游连接");
      else showToast("该请求已结束或无需中止");
      await fetchLive();
      setTimeout(() => fetchLive(), 220);
      setTimeout(() => fetchLive(), 600);
    } catch (e) {
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = "中止请求";
      }
      showToast("发送中止信号失败，请检查网络连接后重试。", { type: "error" });
    }
  };

  window.dismissLivePulse = async function () {
    try { await apiFetch("/api/live/dismiss", { method: "POST" }); } catch (e) {}
    fetchLive();
  };

  /* =====================================================================
     3. CHANNEL, EXPRESS KEY POOL & COOKIE
     ===================================================================== */
  let KEYS = [];
  let activeMode = "api_key";
  let cookieConfigured = false;
  let cookieProjectId = "";

  const SUPPORTS_TEXT_SECURITY = Boolean(
    typeof CSS !== "undefined" &&
    CSS.supports &&
    (CSS.supports("-webkit-text-security", "disc") || CSS.supports("text-security", "disc"))
  );

  function maskKeyVisual(key) {
    const s = String(key || "");
    if (!s) return "";
    if (s.length <= 8) return "•".repeat(s.length);
    return s.slice(0, 4) + "••••••••••••" + s.slice(-4);
  }

  let keyRowUidSeq = 0;
  let keysMutationSeq = 0;
  let keysSaveInFlight = 0;
  let keysSaveChain = Promise.resolve();
  let keysProbeRefreshTimer = null;

  function ensureKeyUid(rec) { if (!rec._uid) rec._uid = ++keyRowUidSeq; return rec._uid; }
  function findKeyIndexByUid(uid) { return KEYS.findIndex((k) => k._uid === uid); }
  function findKeyByUid(uid) { const idx = findKeyIndexByUid(uid); return idx >= 0 ? KEYS[idx] : null; }

  window.setChannelSub = function (sub, skipUrl) {
    channelSubMode = sub === "test" ? "test" : "config";
    const isTest = channelSubMode === "test";
    $("subChanConfigBtn").classList.toggle("active", !isTest);
    $("subChanTestBtn").classList.toggle("active", isTest);
    $("subChanConfigBtn").setAttribute("aria-selected", !isTest ? "true" : "false");
    $("subChanTestBtn").setAttribute("aria-selected", isTest ? "true" : "false");
    $("channelSubConfig").classList.toggle("is-hidden", isTest);
    $("channelSubTest").classList.toggle("is-hidden", !isTest);
    syncSegFor($("subChanConfigBtn"));
    if (currentTab === "channel" && typeof T.setSceneTab === "function") T.setSceneTab(getCurrentSceneKey());
    if (!skipUrl) syncUrlHash();
    if (isTest) {
      syncLabTargetOptions();
      scheduleLabInspect();
      syncSegFor($("labStreamYes"), { instant: true });
      syncSegFor(document.querySelector("[data-labview]"), { instant: true });
      requestAnimationFrame(() => {
        syncSegFor($("labStreamYes"), { instant: true });
        syncSegFor(document.querySelector("[data-labview]"), { instant: true });
      });
    }
  };

  function applyChannelHighlight(mode) {
    activeMode = mode;
    const isWeb = mode === "web_proxy";
    $("chExpress").classList.toggle("active", !isWeb);
    $("chCookie").classList.toggle("active", isWeb);
    $("chExpress").setAttribute("aria-checked", !isWeb ? "true" : "false");
    $("chCookie").setAttribute("aria-checked", isWeb ? "true" : "false");
    $("badgeExpressActive").textContent = isWeb ? "热备通道" : "当前主用";
    $("badgeExpressActive").className = isWeb ? "pill" : "pill primary";
    $("badgeCookieActive").textContent = isWeb ? "当前主用" : "热备通道";
    $("badgeCookieActive").className = isWeb ? "pill primary" : "pill";
    $("sidebarChannelStatus").textContent = isWeb ? "在线 · Cookie 主用" : "在线 · Express 主用";
    if ($("mobChannelText")) $("mobChannelText").textContent = isWeb ? "Cookie" : "Express";
  }

  window.selectChannel = async function (mode) {
    const prev = activeMode;
    applyChannelHighlight(mode);
    try {
      const r = await apiFetch("/api/settings/mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode })
      });
      if (r.ok) {
        scheduleLabInspect();
      } else {
        applyChannelHighlight(prev);
        showToast("切换主通道失败，已恢复原通道，请稍后重试。", { type: "error" });
      }
    } catch (e) {
      applyChannelHighlight(prev);
      showToast("无法连接服务器，切换主通道未生效，请检查网络后重试。", { type: "error" });
    }
  };

  async function loadRuntime() {
    try {
      const r = await apiFetch("/api/settings/runtime");
      if (!r.ok) return;
      const s = await r.json();
      cookieConfigured = Boolean(s.google_cookie_configured);
      cookieProjectId = s.google_project_id || "";
      applyChannelHighlight(s.use_web_proxy ? "web_proxy" : "api_key");
      const ckOk = Number(s.cookie_ok != null ? s.cookie_ok : (s.cookie_hits || 0));
      const ckErr = Number(s.cookie_err || 0);
      const ckLegacy = Number(s.cookie_legacy_hits || 0);
      const ckTot = ckOk + ckErr;
      const ckTipParts = [`成功 ${fmtNum(ckOk)} 次`, `失败 ${fmtNum(ckErr)} 次`];
      if (ckTot > 0) ckTipParts.push(`成功率 ${((ckOk / ckTot) * 100).toFixed(1)}%`);
      if (ckLegacy > 0) ckTipParts.push(`升级前历史尝试 ${fmtNum(ckLegacy)} 次`);
      const ckTip = ckTipParts.join(" · ");
      const ckErrChip = ckErr > 0 ? `<span class="hit-err-chip">失 ${fmtNum(ckErr)}</span>` : "";
      $("cookieHitsPill").innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>成功 ${fmtNum(ckOk)} 次${ckErrChip}`;
      $("cookieHitsPill").title = ckTip;
      $("cookieCardHitsPill").textContent = `Cookie 累计成功 ${fmtNum(ckOk)} 次`;
      $("cookieCardHitsPill").title = ckTip;
      const ci = $("cookieInput");
      if (ci && !ci.value) {
        if (s.google_cookie_configured) {
          const rawCk = String(s.google_cookie || "").trim();
          const ckDesc = /^已配置/.test(rawCk) ? rawCk : (rawCk ? `已配置：${rawCk}` : "已配置");
          ci.placeholder = `${ckDesc}（留空保持不变，需更新时粘贴新 Cookie…）`;
        } else {
          ci.placeholder = "粘贴 console.cloud.google.com 的完整 Cookie…";
        }
      }
      const sp = $("cookieStatePill");
      if (sp) {
        sp.textContent = s.google_cookie_configured ? "已配置" : "未配置";
        sp.className = s.google_cookie_configured ? "pill success" : "pill";
      }
      if (s.google_project_id && $("cookieProj") && !$("cookieProj").value) {
        $("cookieProj").value = s.google_project_id;
      }
      syncLabTargetOptions();
    } catch (e) {}
  }

  function parseCookies(str) {
    const s = (str || "").trim();
    if (s.startsWith("[") && s.endsWith("]")) {
      try {
        const arr = JSON.parse(s);
        if (Array.isArray(arr)) {
          return arr.map((c) => {
            const n = c.name || c.key, v = c.value;
            return (n && v) ? `${n}=${v}` : "";
          }).filter(Boolean).join("; ");
        }
      } catch (e) {}
    }
    return s;
  }

  function extractProjectIdFromInput(raw) {
    const pid = (raw || "").trim();
    const m = pid.match(/[?&]project=([^&]+)/) || pid.match(/\/projects\/([^/]+)/);
    return m ? m[1] : pid;
  }

  if ($("cookieProj")) {
    $("cookieProj").addEventListener("input", (e) => {
      const cleaned = extractProjectIdFromInput(e.target.value);
      if (cleaned !== e.target.value.trim()) e.target.value = cleaned;
    });
  }

  window.saveCookie = async function (btnEl) {
    const ck = parseCookies($("cookieInput").value);
    const pid = extractProjectIdFromInput($("cookieProj").value);
    $("cookieInput").value = ck;
    $("cookieProj").value = pid;
    if (!pid) {
      showToast("请先填写 Google Cloud Project ID 后再保存。", { type: "error" });
      $("cookieProj").focus();
      return;
    }
    const btn = (btnEl instanceof HTMLElement) ? btnEl : $("btnSaveCookie");
    if (btn) setBtnState(btn, "loading", { label: "保存中…" });
    try {
      const r = await apiFetch("/api/cookie", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cookie: ck, project_id: pid })
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok) {
        $("cookieInput").value = "";
        if (btn) flashBtnDone(btn, { label: "已保存" });
        showToast(d.message || "Studio Cookie 凭证已保存");
        loadRuntime();
        scheduleLabInspect();
      } else {
        if (btn) setBtnState(btn, "idle");
        showToast(d.error || "保存 Cookie 失败，请核对 Cookie 格式与 Project ID 后重试。", { type: "error" });
      }
    } catch (e) {
      if (btn) setBtnState(btn, "idle");
      showToast("无法连接服务器，Cookie 未保存，请检查网络后重试。", { type: "error" });
    }
  };

  function keySrcPill(rec) {
    if (rec.project_source === "auto") return `<span class="pill success">自动探测</span>`;
    if (rec.project_source === "manual") return `<span class="pill primary">手动指定</span>`;
    return `<span class="pill warning">待探测</span>`;
  }

  function renderKeys() {
    const validKeys = KEYS.filter((k) => k.key);
    const enabledCount = validKeys.filter((k) => k.enabled !== false).length;
    const totalOk = validKeys.reduce((s, k) => s + Number(k.ok_count != null ? k.ok_count : (k.hits || 0)), 0);
    const totalErr = validKeys.reduce((s, k) => s + Number(k.err_count || 0), 0);
    const totalLegacy = validKeys.reduce((s, k) => s + Number(k.legacy_hits || 0), 0);
    $("navKeyBadge").textContent = String(enabledCount);
    if ($("mobKeyCount")) $("mobKeyCount").textContent = enabledCount > 0 ? String(enabledCount) : "";
    $("keyPoolSub").textContent = `已启用 ${enabledCount} / ${validKeys.length} 把 · 成功次数按指纹长久留存`;
    const poolTipParts = [`成功 ${fmtNum(totalOk)} 次`, `失败 ${fmtNum(totalErr)} 次`];
    if (totalOk + totalErr > 0) poolTipParts.push(`成功率 ${((totalOk / (totalOk + totalErr)) * 100).toFixed(1)}%`);
    if (totalLegacy > 0) poolTipParts.push(`升级前历史尝试 ${fmtNum(totalLegacy)} 次`);
    $("expressTotalHitsPill").textContent = `池内累计成功 ${fmtNum(totalOk)} 次`;
    $("expressTotalHitsPill").title = poolTipParts.join(" · ");

    const box = $("keyPoolList");
    if (!KEYS.length) {
      box.innerHTML = `<div class="empty-state" data-empty="keys">
        <p>当前尚未配置 Express API Key。添加后将自动保存并在后台探测归属的 GCP Project ID。</p>
        <button type="button" class="btn btn-primary btn-sm" onclick="addKeyRow()">添加第一把 Key</button>
      </div>`;
      syncLabTargetOptions();
      return;
    }

    box.innerHTML = KEYS.map((rec, i) => {
      const uid = ensureKeyUid(rec);
      const enabled = rec.enabled !== false;
      const detStr = rec.detected_at ? `探测于 ${DATE_FMT.format(new Date(rec.detected_at * 1000))}` : "";
      const okCnt = Number(rec.ok_count != null ? rec.ok_count : (rec.hits || 0));
      const errCnt = Number(rec.err_count || 0);
      const legacyCnt = Number(rec.legacy_hits || 0);
      const tipParts = [`成功 ${fmtNum(okCnt)} 次`, `失败 ${fmtNum(errCnt)} 次`];
      if (okCnt + errCnt > 0) tipParts.push(`成功率 ${((okCnt / (okCnt + errCnt)) * 100).toFixed(1)}%`);
      if (legacyCnt > 0) tipParts.push(`升级前历史尝试 ${fmtNum(legacyCnt)} 次`);
      tipParts.push(rec.key_fp ? `指纹 ${rec.key_fp}…` : "尚未保存");
      const fpHint = tipParts.join(" · ");
      const errChipHtml = errCnt > 0 ? `<span class="hit-err-chip">失 ${fmtNum(errCnt)}</span>` : "";
      const msgHtml = rec._msg
        ? `<div class="key-probe-msg ${rec._msg_ok === false ? "key-probe-err" : "key-probe-ok"}">${escHtml(rec._msg)}</div>`
        : "";

      const isHidden = !rec._show && Boolean(rec.key);
      const useCssMask = isHidden && SUPPORTS_TEXT_SECURITY;
      const useFallbackMask = isHidden && !SUPPORTS_TEXT_SECURITY;
      const keyDisplayVal = useFallbackMask ? maskKeyVisual(rec.key) : (rec.key || "");
      const antiFillAttrs = `autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true" data-bwignore="true" data-form-type="other"`;

      return `
        <div class="key-row ${enabled ? "" : "disabled"}" data-key-uid="${uid}">
          <div class="key-row-top">
            <div class="key-main-group">
              <span class="drag-handle" role="button" tabindex="0" aria-label="拖动排序 Express Key #${i + 1}" title="按住上下拖动调序" onkeydown="onKeyHandleKeydown(event, ${uid})">${DRAG_HANDLE_SVG}</span>
              <span class="pill primary num key-index-pill">#${i + 1}</span>
              <div class="key-input-wrap">
                <input class="field-input k-key${useCssMask ? " k-key-masked" : ""}" type="text" name="ap2a_ek_${uid}" aria-label="Express API Key #${i + 1}" ${antiFillAttrs} value="${escHtml(keyDisplayVal)}"${useFallbackMask ? ` readonly data-masked="1" onclick="revealAndEditKey(${uid})" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();revealAndEditKey(${uid});}" title="按回车或点击以明文编辑此 Key"` : ` onkeydown="if(event.key==='Enter'&&!event.isComposing&&event.keyCode!==229){event.preventDefault();this.blur();}"`} placeholder="粘贴 Express API Key…" onchange="onKeyFieldChange(${uid})" />
                <button class="key-eye" type="button" onclick="toggleKeyVis(${uid})" aria-pressed="${rec._show ? "true" : "false"}" aria-label="${rec._show ? `隐藏 Key #${i + 1}` : `显示 Key #${i + 1}`}">
                  ${rec._show ? EYE_OFF_SVG : EYE_OPEN_SVG}
                </button>
              </div>
            </div>
            <div class="key-actions-group">
              <span class="switch" title="启用或停用此 Key">
                <input type="checkbox" class="k-enabled" aria-label="启用 Express Key #${i + 1}" ${enabled ? "checked" : ""} onchange="onKeyFieldChange(${uid})" />
                <span class="switch-track" aria-hidden="true"></span>
              </span>
              <button class="btn-icon key-move-btn" type="button" data-move-dir="up" onclick="moveKeyRow(${uid}, -1)" ${i === 0 ? "disabled" : ""} aria-label="上移 Express Key #${i + 1}" title="上移">↑</button>
              <button class="btn-icon key-move-btn" type="button" data-move-dir="down" onclick="moveKeyRow(${uid}, 1)" ${i === KEYS.length - 1 ? "disabled" : ""} aria-label="下移 Express Key #${i + 1}" title="下移">↓</button>
              <button class="btn btn-ghost btn-sm" type="button" data-probe-btn="1" onclick="probeOneKey(${uid}, this)">
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                探测
              </button>
              <button class="btn btn-ghost btn-sm" type="button" onclick="testKeyDirect(${uid})" title="跳转到连通实测并锁定此 Key 单发验活">
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                实测
              </button>
              <button class="btn-icon btn-icon-danger" type="button" onclick="removeKeyRow(${uid})" aria-label="删除 Express Key #${i + 1}" title="删除此凭证">
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6m4-6v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
              </button>
            </div>
          </div>
          <div class="key-row-bottom">
            <div class="key-main-group">
              <label class="key-proj-label" for="key_proj_${uid}" translate="no">Project ID</label>
              <input id="key_proj_${uid}" class="field-input mono k-project key-proj-input" type="text" name="ap2a_ep_${uid}" ${antiFillAttrs} value="${escHtml(rec.project_id || "")}" placeholder="留空自动探测…" onchange="onKeyFieldChange(${uid})" onkeydown="if(event.key==='Enter'&&!event.isComposing&&event.keyCode!==229){event.preventDefault();this.blur();}" />
            </div>
            <div class="key-actions-group">
              ${keySrcPill(rec)}
              ${detStr ? `<span class="muted-note num">${escHtml(detStr)}</span>` : ""}
              <span class="hit-pill num" title="${escHtml(fpHint)}">
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
                成功 ${fmtNum(okCnt)} 次${errChipHtml}
              </span>
            </div>
          </div>
          ${msgHtml}
        </div>
      `;
    }).join("");
    const M = getMotion();
    if (M && typeof M.bindSortableList === "function") {
      M.bindSortableList(box, {
        itemSelector: ".key-row",
        handleSelector: ".drag-handle",
        getItemKey: (el) => el.dataset.keyUid || "",
        onReorder: (fromIdx, toIdx, draggedEl) => {
          let actualFrom = fromIdx;
          if (draggedEl && draggedEl.dataset && draggedEl.dataset.keyUid) {
            const uidIdx = findKeyIndexByUid(Number(draggedEl.dataset.keyUid));
            if (uidIdx >= 0) actualFrom = uidIdx;
          }
          reorderKeyRows(actualFrom, toIdx, { flip: false });
        }
      });
    }
    syncLabTargetOptions();
  }

  function getSavedKeyOrderSig(list) {
    return (list || [])
      .filter((k) => k && String(k.key || "").trim())
      .map((k) => `${k._uid}:${String(k.key).trim()}`)
      .join("|");
  }

  function reorderKeyRows(fromIdx, toIdx, opts) {
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= KEYS.length || toIdx >= KEYS.length) return false;
    const movingRec = KEYS[fromIdx];
    const isMovingEmpty = !movingRec || !String(movingRec.key || "").trim();
    const beforeSavedSig = getSavedKeyOrderSig(KEYS);
    const nextList = KEYS.slice();
    const [moved] = nextList.splice(fromIdx, 1);
    nextList.splice(toIdx, 0, moved);
    const afterSavedSig = getSavedKeyOrderSig(nextList);
    const savedOrderChanged = !isMovingEmpty && beforeSavedSig !== afterSavedSig;

    const applyMove = () => {
      KEYS = nextList;
      renderKeys();
    };

    const box = $("keyPoolList");
    const M = getMotion();
    if (opts && opts.flip && M && typeof M.flipReorder === "function" && box && box.querySelector(".key-row")) {
      M.flipReorder(box, ".key-row", (el) => el.dataset.keyUid || "", applyMove);
    } else {
      applyMove();
    }

    if (opts && opts.focusSelector) {
      const targetEl = document.querySelector(opts.focusSelector);
      if (targetEl && !targetEl.disabled) {
        targetEl.focus();
      } else if (opts.fallbackFocusSelector) {
        const fbEl = document.querySelector(opts.fallbackFocusSelector);
        if (fbEl && !fbEl.disabled) fbEl.focus();
      }
    }

    if (savedOrderChanged) {
      autoSaveExpressKeys("已调整 Key 顺序", { skipSync: true });
    }
    return true;
  }

  window.moveKeyRow = function (uid, delta) {
    const fromIdx = findKeyIndexByUid(uid);
    const step = delta < 0 ? -1 : 1;
    const toIdx = fromIdx + step;
    if (fromIdx < 0 || toIdx < 0 || toIdx >= KEYS.length) return;
    const listEl = $("keyPoolList");
    const keepFocus = Boolean(document.activeElement && listEl && listEl.contains(document.activeElement));
    const dir = step < 0 ? "up" : "down";
    const opp = step < 0 ? "down" : "up";
    reorderKeyRows(fromIdx, toIdx, {
      flip: true,
      focusSelector: keepFocus ? `#keyPoolList [data-key-uid="${uid}"] .key-move-btn[data-move-dir="${dir}"]` : "",
      fallbackFocusSelector: keepFocus ? `#keyPoolList [data-key-uid="${uid}"] .key-move-btn[data-move-dir="${opp}"]` : ""
    });
  };

  window.onKeyHandleKeydown = function (ev, uid) {
    if (!ev || (ev.key !== "ArrowUp" && ev.key !== "ArrowDown")) return;
    const fromIdx = findKeyIndexByUid(uid);
    const toIdx = fromIdx + (ev.key === "ArrowUp" ? -1 : 1);
    if (fromIdx < 0 || toIdx < 0 || toIdx >= KEYS.length) return;
    ev.preventDefault();
    reorderKeyRows(fromIdx, toIdx, {
      flip: true,
      focusSelector: `#keyPoolList [data-key-uid="${uid}"] .drag-handle`
    });
  };

  function syncKeysFromDom() {
    document.querySelectorAll("#keyPoolList [data-key-uid]").forEach((row) => {
      const uid = Number(row.dataset.keyUid);
      const rec = findKeyByUid(uid);
      if (!rec) return;
      const keyInp = row.querySelector(".k-key");
      if (keyInp && keyInp.dataset.masked !== "1") rec.key = keyInp.value.trim();
      const projInp = row.querySelector(".k-project");
      if (projInp) {
        const pid = projInp.value.trim();
        if (pid !== (rec.project_id || "")) {
          rec.project_id = pid;
          rec.project_source = pid ? "manual" : "";
        }
      }
      const enInp = row.querySelector(".k-enabled");
      if (enInp) rec.enabled = enInp.checked;
    });
  }

  function cleanKeyPayload(list) {
    return list.filter((r) => r.key).map((r) => ({
      key: r.key,
      project_id: r.project_id || "",
      project_source: r.project_source || "",
      detected_at: r.detected_at || 0,
      note: r.note || "",
      enabled: r.enabled !== false
    }));
  }

  function mergeServerKeys(serverKeys, emptyRows) {
    const uiMap = {};
    KEYS.forEach((k) => {
      if (k.key) uiMap[k.key] = { _uid: k._uid, _show: Boolean(k._show), _msg: k._msg, _msg_ok: k._msg_ok };
    });
    const merged = (serverKeys || []).map((x) => {
      const item = Object.assign({}, x);
      const prev = uiMap[item.key];
      if (prev) {
        if (prev._uid) item._uid = prev._uid;
        item._show = prev._show;
        if (prev._msg) { item._msg = prev._msg; item._msg_ok = prev._msg_ok; }
      } else {
        item._show = false;
      }
      ensureKeyUid(item);
      return item;
    });
    (emptyRows || []).forEach((r) => ensureKeyUid(r));
    KEYS = merged.concat(emptyRows || []);
    renderKeys();
  }

  async function autoSaveExpressKeys(customMsg, opts) {
    if (!(opts && opts.skipSync)) syncKeysFromDom();
    const payload = cleanKeyPayload(KEYS);
    const mySeq = ++keysMutationSeq;
    if (keysProbeRefreshTimer) { clearTimeout(keysProbeRefreshTimer); keysProbeRefreshTimer = null; }
    const run = async () => {
      keysSaveInFlight++;
      try {
        const r = await apiFetch("/api/express-keys", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ keys: payload })
        });
        const d = await r.json().catch(() => ({}));
        if (r.ok) {
          if (mySeq === keysMutationSeq) {
            const emptyRows = KEYS.filter((item) => !item.key);
            mergeServerKeys(d.keys || [], emptyRows);
            showToast(customMsg || `已自动保存（共 ${payload.length} 把有效 Key）`);
            scheduleLabInspect();
            if (payload.some((k) => !k.project_id)) {
              keysProbeRefreshTimer = setTimeout(() => {
                keysProbeRefreshTimer = null;
                loadExpressKeysQuiet();
              }, 2400);
            }
          }
        } else if (mySeq === keysMutationSeq) {
          showToast(d.error || "自动保存 Key 失败，请稍后重试。", { type: "error" });
        }
      } catch (e) {
        if (mySeq === keysMutationSeq) showToast("无法连接服务器，Key 修改尚未落盘，请检查网络后重试。", { type: "error" });
      } finally {
        keysSaveInFlight--;
      }
    };
    const chained = keysSaveChain.then(run, run);
    keysSaveChain = chained.catch(() => {});
    return chained;
  }

  async function loadExpressKeys() {
    try {
      const listEl = $("keyPoolList");
      if (listEl && listEl.classList.contains("is-sorting")) return;
      const seqBefore = keysMutationSeq;
      const r = await apiFetch("/api/express-keys");
      if (!r.ok) return;
      const d = await r.json();
      if (seqBefore !== keysMutationSeq || keysSaveInFlight > 0) return;
      if (listEl && listEl.classList.contains("is-sorting")) return;
      mergeServerKeys(d.keys || [], []);
    } catch (e) {}
  }

  async function loadExpressKeysQuiet() {
    try {
      if (keysSaveInFlight > 0) return;
      const listEl = $("keyPoolList");
      if (listEl && listEl.classList.contains("is-sorting")) return;
      const ae = document.activeElement;
      if (ae && listEl && listEl.contains(ae)) return;
      const seqBefore = keysMutationSeq;
      syncKeysFromDom();
      const emptyRows = KEYS.filter((r) => !r.key);
      const r = await apiFetch("/api/express-keys");
      if (!r.ok) return;
      const d = await r.json();
      if (seqBefore !== keysMutationSeq || keysSaveInFlight > 0) return;
      if (listEl && listEl.classList.contains("is-sorting")) return;
      const aeAfter = document.activeElement;
      if (aeAfter && listEl && listEl.contains(aeAfter)) return;
      mergeServerKeys(d.keys || [], emptyRows);
    } catch (e) {}
  }

  window.revealAndEditKey = function (uid) {
    syncKeysFromDom();
    const rec = findKeyByUid(uid);
    if (!rec) return;
    rec._show = true;
    renderKeys();
    const inp = document.querySelector(`#keyPoolList [data-key-uid="${uid}"] .k-key`);
    if (inp) {
      inp.focus();
      try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (e) {}
    }
  };

  window.toggleKeyVis = function (uid) {
    syncKeysFromDom();
    const rec = findKeyByUid(uid);
    if (rec) { rec._show = !rec._show; renderKeys(); }
  };

  window.onKeyFieldChange = async function (uid) {
    syncKeysFromDom();
    const rec = findKeyByUid(uid);
    if (!rec || !rec.key) return;
    await autoSaveExpressKeys(undefined, { skipSync: true });
  };

  window.addKeyRow = function () {
    syncKeysFromDom();
    const newUid = ++keyRowUidSeq;
    KEYS.push({ _uid: newUid, key: "", project_id: "", project_source: "", enabled: true, hits: 0, _show: true });
    renderKeys();
    const inp = document.querySelector(`#keyPoolList [data-key-uid="${newUid}"] .k-key`);
    if (inp) inp.focus();
  };

  window.removeKeyRow = function (uid) {
    syncKeysFromDom();
    const idx = findKeyIndexByUid(uid);
    if (idx < 0) return;
    const rec = KEYS[idx];
    if (!rec || (!rec.key && !rec.key_fp)) {
      KEYS.splice(idx, 1);
      renderKeys();
      return;
    }
    const label = rec.project_id ? `Express Key #${idx + 1}（${rec.project_id}）` : `Express Key #${idx + 1}`;
    openConfirmModal({
      title: `删除 ${label}？`,
      desc: "删除后将立即从凭证池保存移除且无法找回原密钥字符串（历史命中次数仍保留在指纹库中）。",
      confirmLabel: `删除 Key #${idx + 1}`,
      onConfirm: async () => {
        const curIdx = findKeyIndexByUid(uid);
        if (curIdx < 0) return;
        KEYS.splice(curIdx, 1);
        renderKeys();
        await autoSaveExpressKeys(`已删除 ${label}`, { skipSync: true });
      }
    });
  };

  window.probeOneKey = async function (uid, btnEl) {
    syncKeysFromDom();
    const rec = findKeyByUid(uid);
    if (!rec || !rec.key) { showToast("请先在该行填入 Express API Key。", { type: "error" }); return; }
    const btn = (btnEl instanceof HTMLElement)
      ? btnEl
      : document.querySelector(`#keyPoolList [data-key-uid="${uid}"] [data-probe-btn]`);
    const targetKey = rec.key;
    const payload = cleanKeyPayload(KEYS);
    const mySeq = ++keysMutationSeq;
    if (keysProbeRefreshTimer) { clearTimeout(keysProbeRefreshTimer); keysProbeRefreshTimer = null; }
    if (btn) setBtnState(btn, "loading", { label: "探测中…" });
    showToast("正在保存并探测归属项目…");
    const run = async () => {
      keysSaveInFlight++;
      try {
        const r = await apiFetch("/api/express-keys/probe", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ key: targetKey, force: true, keys: payload })
        });
        const d = await r.json().catch(() => ({}));
        if (mySeq !== keysMutationSeq) {
          if (btn && document.contains(btn)) setBtnState(btn, "idle");
          return;
        }
        if (!r.ok) {
          const errBtn = (btn && document.contains(btn))
            ? btn
            : document.querySelector(`#keyPoolList [data-key-uid="${uid}"] [data-probe-btn]`);
          if (errBtn) setBtnState(errBtn, "error", { label: "探测失败", duration: 1800 });
          showToast(d.error || "探测失败，请稍后重试。", { type: "error" });
          return;
        }
        const res = (d.results || [])[0] || {};
        const emptyRows = KEYS.filter((item) => !item.key);
        mergeServerKeys(d.keys || [], emptyRows);
        const hit = KEYS.find((x) => x.key === targetKey);
        if (hit) { hit._msg = res.message || ""; hit._msg_ok = Boolean(res.ok); }
        renderKeys();
        const hitUid = (hit && hit._uid) ? hit._uid : uid;
        const liveBtn = document.querySelector(`#keyPoolList [data-key-uid="${hitUid}"] [data-probe-btn]`);
        if (res.ok) {
          if (liveBtn) flashBtnDone(liveBtn, { label: "已探测" });
          showToast(`探测完成：${res.project_id || "已识别"}`);
        } else {
          if (liveBtn) setBtnState(liveBtn, "error", { label: "探测失败", duration: 1800 });
          showToast(`Key 已保存，但自动探测未识别项目：${res.message || "请手动填写 Project ID"}`, { type: "error" });
        }
      } catch (e) {
        const errBtn = (btn && document.contains(btn))
          ? btn
          : document.querySelector(`#keyPoolList [data-key-uid="${uid}"] [data-probe-btn]`);
        if (errBtn) {
          if (mySeq === keysMutationSeq) setBtnState(errBtn, "error", { label: "探测失败", duration: 1800 });
          else setBtnState(errBtn, "idle");
        }
        if (mySeq === keysMutationSeq) showToast("无法连接服务器，探测未完成，请检查网络后重试。", { type: "error" });
      } finally {
        keysSaveInFlight--;
      }
    };
    const chained = keysSaveChain.then(run, run);
    keysSaveChain = chained.catch(() => {});
    return chained;
  };

  window.probeAllKeys = async function (btnEl) {
    syncKeysFromDom();
    const payload = cleanKeyPayload(KEYS);
    if (!payload.length) { showToast("请先至少添加一把 Express API Key。", { type: "error" }); return; }
    const btn = (btnEl instanceof HTMLElement) ? btnEl : $("btnProbeAllKeys");
    const mySeq = ++keysMutationSeq;
    if (keysProbeRefreshTimer) { clearTimeout(keysProbeRefreshTimer); keysProbeRefreshTimer = null; }
    if (btn) setBtnState(btn, "loading", { label: "探测中…" });
    showToast("正在保存并探测全部 Key…");
    const run = async () => {
      keysSaveInFlight++;
      try {
        const r = await apiFetch("/api/express-keys/probe", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ all: true, force: true, keys: payload })
        });
        const d = await r.json().catch(() => ({}));
        if (mySeq !== keysMutationSeq) {
          if (btn) setBtnState(btn, "idle");
          return;
        }
        if (!r.ok) {
          if (btn) setBtnState(btn, "error", { label: "探测失败", duration: 1800 });
          showToast(d.error || "批量探测失败，请稍后重试。", { type: "error" });
          return;
        }
        const results = d.results || [];
        const emptyRows = KEYS.filter((item) => !item.key);
        mergeServerKeys(d.keys || [], emptyRows);
        results.forEach((res) => {
          const hit = KEYS.find((x) => x.key === res.key);
          if (hit) { hit._msg = res.message || ""; hit._msg_ok = Boolean(res.ok); }
        });
        renderKeys();
        const okCount = results.filter((x) => x.ok).length;
        if (btn) {
          if (okCount > 0) flashBtnDone(btn, { label: "已探测" });
          else setBtnState(btn, "error", { label: "探测失败", duration: 1800 });
        }
        showToast(`已完成探测：成功 ${okCount} / ${results.length}`);
      } catch (e) {
        if (btn) {
          if (mySeq === keysMutationSeq) setBtnState(btn, "error", { label: "探测失败", duration: 1800 });
          else setBtnState(btn, "idle");
        }
        if (mySeq === keysMutationSeq) showToast("无法连接服务器，批量探测失败，请检查网络后重试。", { type: "error" });
      } finally {
        keysSaveInFlight--;
      }
    };
    const chained = keysSaveChain.then(run, run);
    keysSaveChain = chained.catch(() => {});
    return chained;
  };

  /* =====================================================================
     4. MODEL PARAMS & GLOBAL INFRASTRUCTURE
     ===================================================================== */
  let GLOBAL_SETTINGS = {};
  let OVERRIDES = {};
  let CAPS = {};
  let ALL_MODELS = [];
  let MODEL_CATEGORIES = [];
  let currentScope = "__global__";
  let curAR = "";
  let LOC_FALLBACKS = [];
  let pendingAction = null;
  let dirtyTriggerEl = null;

  function setElVal(id, v) {
    if (id === "express_location_fallbacks") {
      LOC_FALLBACKS = Array.isArray(v)
        ? v.map((x) => String(x || "").trim()).filter(Boolean)
        : [];
      return;
    }
    const el = $(id);
    if (!el) return;
    if (el.type === "checkbox") el.checked = Boolean(v);
    else el.value = (v === null || v === undefined) ? "" : String(v);
  }

  function getElVal(id) {
    if (id === "express_location_fallbacks") return LOC_FALLBACKS.slice();
    const el = $(id);
    if (!el) return "";
    return el.type === "checkbox" ? Boolean(el.checked) : el.value;
  }

  function normVal(key, val) {
    if (key === "express_location_fallbacks") {
      const arr = Array.isArray(val)
        ? val.map((x) => String(x || "").trim()).filter(Boolean)
        : [];
      return JSON.stringify(arr);
    }
    if (typeof val === "boolean") return val;
    if (GLOBAL_NUM_KEYS.has(key)) {
      const s = String(val == null ? "" : val).trim();
      return s === "" ? "" : String(Number(s));
    }
    return String(val == null ? "" : val);
  }

  function getExpressRegionMeta() {
    const src = $("express_location");
    const groups = [];
    const labelMap = {};
    if (!src) return { groups, labelMap };
    Array.from(src.children).forEach((child) => {
      if (child.tagName === "OPTION") {
        const val = String(child.value || "").trim();
        const label = String(child.textContent || val).trim();
        if (val) {
          labelMap[val] = label;
          groups.push({ label: "", items: [{ value: val, label }] });
        }
      } else if (child.tagName === "OPTGROUP") {
        const gLabel = String(child.label || "").trim();
        const items = [];
        Array.from(child.children).forEach((opt) => {
          const val = String(opt.value || "").trim();
          const label = String(opt.textContent || val).trim();
          if (val) {
            labelMap[val] = label;
            items.push({ value: val, label });
          }
        });
        if (items.length) groups.push({ label: gLabel, items });
      }
    });
    return { groups, labelMap };
  }

  function renderLocFallbackUI() {
    const panel = $("locFallbackPanel");
    const picker = $("locFallbackPicker");
    const listBox = $("locFallbackList");
    const clearBtn = $("btnClearLocFallbacks");
    if (!panel || !picker || !listBox) return;

    const enabled = Boolean(getElVal("express_location_fallback_enabled"));
    panel.classList.remove("is-hidden");
    panel.classList.toggle("open", enabled);
    panel.setAttribute("aria-hidden", enabled ? "false" : "true");
    setElInert(panel, !enabled);

    const primaryLoc = String(getElVal("express_location") || "").trim();
    const { groups, labelMap } = getExpressRegionMeta();
    const chosenSet = new Set(LOC_FALLBACKS);

    const prevPick = picker.value;
    let firstAvail = "";
    let pickerHtml = "";
    groups.forEach((g) => {
      const optsHtml = g.items.map((it) => {
        const isChosen = chosenSet.has(it.value);
        const isPrimary = Boolean(primaryLoc && it.value === primaryLoc);
        if (!isChosen && !isPrimary && !firstAvail) firstAvail = it.value;
        const suffix = isChosen ? "（已添加）" : (isPrimary ? "（当前主区域）" : "");
        return `<option value="${escHtml(it.value)}"${isChosen ? " disabled" : ""}>${escHtml(it.label + suffix)}</option>`;
      }).join("");
      if (g.label) pickerHtml += `<optgroup label="${escHtml(g.label)}">${optsHtml}</optgroup>`;
      else pickerHtml += optsHtml;
    });
    picker.innerHTML = pickerHtml;
    if (prevPick && !chosenSet.has(prevPick) && Array.from(picker.options).some((o) => o.value === prevPick && !o.disabled)) {
      picker.value = prevPick;
    } else if (firstAvail) {
      picker.value = firstAvail;
    } else {
      const anyOpt = Array.from(picker.options).find((o) => !o.disabled);
      if (anyOpt) picker.value = anyOpt.value;
    }

    if (clearBtn) clearBtn.classList.toggle("is-hidden", LOC_FALLBACKS.length === 0);

    const primaryLabel = primaryLoc ? (labelMap[primaryLoc] || primaryLoc) : "默认（后端自选）";
    let html = `
      <div class="loc-fb-item is-primary">
        <span class="loc-fb-badge is-primary">主</span>
        <span class="loc-fb-name" translate="no" title="${escHtml(primaryLabel)}">${escHtml(primaryLabel)}</span>
        <span class="loc-fb-tag">第 1 圈优先</span>
      </div>
    `;

    if (LOC_FALLBACKS.length === 0) {
      html += `<div class="loc-fb-empty">尚未添加备用区域。从上方下拉框选择任意区域点击「+ 添加」，可按任意顺序自由编排（未添加时仅使用主区域）。</div>`;
    } else {
      html += LOC_FALLBACKS.map((loc, idx) => {
        const lbl = labelMap[loc] || loc;
        const dupPrimary = Boolean(primaryLoc && loc === primaryLoc);
        return `
          <div class="loc-fb-item" data-loc-val="${escHtml(loc)}">
            <span class="drag-handle" aria-hidden="true" title="按住上下拖动调序">${DRAG_HANDLE_SVG}</span>
            <span class="loc-fb-badge num">${idx + 1}</span>
            <span class="loc-fb-name" translate="no" title="${escHtml(lbl)}">${escHtml(lbl)}</span>
            ${dupPrimary ? `<span class="loc-fb-tag is-warn">同主区域·自动跳过</span>` : ""}
            <span class="loc-fb-actions">
              <button type="button" class="loc-fb-btn" onclick="moveFallbackLocation(${idx}, -1)" ${idx === 0 ? "disabled" : ""} aria-label="上移 ${escHtml(loc)}" title="上移">↑</button>
              <button type="button" class="loc-fb-btn" onclick="moveFallbackLocation(${idx}, 1)" ${idx === LOC_FALLBACKS.length - 1 ? "disabled" : ""} aria-label="下移 ${escHtml(loc)}" title="下移">↓</button>
              <button type="button" class="loc-fb-btn is-del" onclick="removeFallbackLocation(${idx})" aria-label="移除 ${escHtml(loc)}" title="移除">×</button>
            </span>
          </div>
        `;
      }).join("");
    }
    listBox.innerHTML = html;
    const M = getMotion();
    if (M && typeof M.bindSortableList === "function") {
      M.bindSortableList(listBox, {
        itemSelector: ".loc-fb-item:not(.is-primary)",
        handleSelector: ".drag-handle",
        getItemKey: (el) => el.dataset.locVal || "",
        onReorder: (fromIdx, toIdx) => {
          if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= LOC_FALLBACKS.length || toIdx >= LOC_FALLBACKS.length) return;
          const [moved] = LOC_FALLBACKS.splice(fromIdx, 1);
          LOC_FALLBACKS.splice(toIdx, 0, moved);
          renderLocFallbackUI();
          window.onParamChange();
        }
      });
    }
  }

  window.onExpressLocationChange = function () {
    renderLocFallbackUI();
    window.onParamChange();
  };

  window.onLocFallbackToggle = function () {
    renderLocFallbackUI();
    window.onParamChange();
  };

  window.addFallbackLocation = function () {
    const picker = $("locFallbackPicker");
    if (!picker) return;
    const val = String(picker.value || "").trim();
    if (!val) return;
    if (LOC_FALLBACKS.includes(val)) {
      showToast("该区域已在备用顺序中");
      return;
    }
    LOC_FALLBACKS.push(val);
    renderLocFallbackUI();
    window.onParamChange();
  };

  window.moveFallbackLocation = function (idx, delta) {
    const target = idx + delta;
    if (idx < 0 || idx >= LOC_FALLBACKS.length || target < 0 || target >= LOC_FALLBACKS.length) return;
    const tmp = LOC_FALLBACKS[idx];
    LOC_FALLBACKS[idx] = LOC_FALLBACKS[target];
    LOC_FALLBACKS[target] = tmp;
    const listBox = $("locFallbackList");
    const M = getMotion();
    if (M && typeof M.flipReorder === "function" && listBox && listBox.querySelector(".loc-fb-item:not(.is-primary)")) {
      M.flipReorder(listBox, ".loc-fb-item:not(.is-primary)", (el) => el.dataset.locVal || "", () => {
        renderLocFallbackUI();
      });
    } else {
      renderLocFallbackUI();
    }
    window.onParamChange();
  };

  window.removeFallbackLocation = function (idx) {
    if (idx < 0 || idx >= LOC_FALLBACKS.length) return;
    LOC_FALLBACKS.splice(idx, 1);
    renderLocFallbackUI();
    window.onParamChange();
  };

  window.clearFallbackLocations = function () {
    if (!LOC_FALLBACKS.length) return;
    LOC_FALLBACKS = [];
    renderLocFallbackUI();
    window.onParamChange();
  };

  function fillModelSelects() {
    let scopeHtml = `<option value="__global__">全局默认（对所有模型）</option>`;
    let labHtml = "";
    const grouped = {};

    if (MODEL_CATEGORIES.length) {
      MODEL_CATEGORIES.forEach((cat) => {
        const ms = (cat && Array.isArray(cat.models)) ? cat.models : [];
        if (!ms.length) return;
        scopeHtml += `<optgroup label="${escHtml(cat.label || cat.id || "模型分组")}">`;
        labHtml += `<optgroup label="${escHtml(cat.label || cat.id || "模型分组")}">`;
        ms.forEach((m) => {
          grouped[m] = true;
          const star = OVERRIDES[m] ? " ★" : "";
          const isImg = Boolean(CAPS[m] && CAPS[m].is_image);
          scopeHtml += `<option value="${escHtml(m)}">${escHtml(m)}${star}</option>`;
          labHtml += `<option value="${escHtml(m)}">${escHtml(m)}${isImg ? " [生图]" : ""}</option>`;
        });
        scopeHtml += `</optgroup>`;
        labHtml += `</optgroup>`;
      });
      const extras = ALL_MODELS.filter((m) => !grouped[m]);
      if (extras.length) {
        scopeHtml += `<optgroup label="其他模型">`;
        labHtml += `<optgroup label="其他模型">`;
        extras.forEach((m) => {
          const isImg = Boolean(CAPS[m] && CAPS[m].is_image);
          scopeHtml += `<option value="${escHtml(m)}">${escHtml(m)}${OVERRIDES[m] ? " ★" : ""}</option>`;
          labHtml += `<option value="${escHtml(m)}">${escHtml(m)}${isImg ? " [生图]" : ""}</option>`;
        });
        scopeHtml += `</optgroup>`;
        labHtml += `</optgroup>`;
      }
    } else {
      ALL_MODELS.forEach((m) => {
        const isImg = Boolean(CAPS[m] && CAPS[m].is_image);
        scopeHtml += `<option value="${escHtml(m)}">${escHtml(m)}${OVERRIDES[m] ? " ★" : ""}</option>`;
        labHtml += `<option value="${escHtml(m)}">${escHtml(m)}${isImg ? " [生图]" : ""}</option>`;
      });
    }

    $("scopeSelect").innerHTML = scopeHtml;
    if (!Array.from($("scopeSelect").options).some((o) => o.value === currentScope)) {
      currentScope = "__global__";
    }
    $("scopeSelect").value = currentScope;

    const labSel = $("labModel");
    if (labSel) {
      const prev = labSel.value;
      labSel.innerHTML = labHtml || `<option value="gemini-4-carbon">gemini-4-carbon</option>`;
      if (prev && Array.from(labSel.options).some((o) => o.value === prev)) labSel.value = prev;
    }
  }

  function fillAspectRatioFor(cap, desired) {
    const sel = $("image_aspect_ratio");
    if (!sel) return;
    const list = (cap && cap.is_image && Array.isArray(cap.image_aspect_ratios) && cap.image_aspect_ratios.length)
      ? cap.image_aspect_ratios : COMMON_ARS;
    sel.innerHTML = `<option value="">自动（不强制指定）</option>` + list.map((a) => `<option value="${escHtml(a)}">${escHtml(a)}</option>`).join("");
    sel.value = (desired && list.includes(desired)) ? desired : "";
  }

  function getSavedScopeModel(scope) {
    const isGlobal = scope === "__global__";
    const ov = isGlobal ? {} : (OVERRIDES[scope] || {});
    const out = {};
    PER_MODEL_KEYS.forEach((k) => { out[k] = (k in ov) ? ov[k] : GLOBAL_SETTINGS[k]; });
    return out;
  }

  function applyScopeToForm(scope, skipUrl) {
    const scopeChanged = scope !== currentScope;
    currentScope = scope;
    if (scopeChanged && $("btnScopeSave")) {
      setBtnState($("btnScopeSave"), "idle");
    }
    const isGlobal = scope === "__global__";
    const cap = isGlobal ? null : (CAPS[scope] || null);
    const saved = getSavedScopeModel(scope);

    curAR = saved.image_aspect_ratio || "";
    fillAspectRatioFor(cap, curAR);
    PER_MODEL_KEYS.forEach((k) => { if (k !== "image_aspect_ratio") setElVal(k, saved[k]); });

    const hasOv = !isGlobal && Boolean(OVERRIDES[scope] && Object.keys(OVERRIDES[scope]).length > 0);
    $("scopeSelect").value = scope;
    $("ovBadge").classList.toggle("is-hidden", !hasOv);
    $("btnScopeClear").classList.toggle("is-hidden", isGlobal);
    const saveTxtEl = $("btnScopeSaveText");
    if (saveTxtEl) saveTxtEl.textContent = isGlobal ? "保存为全局默认" : "保存为该模型专属";
    $("scopeHintText").textContent = isGlobal
      ? "当前编辑：所有未单独定制（无 ★）模型的全局默认参数"
      : (hasOv ? `当前编辑：${scope} 的专属覆盖参数（★ 已激活）` : `当前编辑：${scope}（继承全局默认，点保存可创建专属覆盖）`);

    const capsBox = $("capsSummary");
    if (isGlobal || !cap) {
      capsBox.innerHTML = `<span class="pill primary">作用域：全局默认</span><span class="pill">切换具体模型可查看能力白名单</span>`;
      $("thinking_g3_level").disabled = false;
      $("wrapG3Level").style.opacity = "1";
      $("image_size").disabled = false;
      $("image_aspect_ratio").disabled = false;
      $("thinkNote").textContent = "全局默认：选「自动」时采用模型官方原生默认档位；手动选档或压制思考时，按各模型能力白名单自动匹配合法档位（如 gemini-helium 支持全部五档，不支持 minimal 的机型最低自动发 low，不支持 xhigh 的机型自动降级 high）。";
      $("imageNote").textContent = "全局默认：分辨率与宽高比仅在调用生图模型（-image / nano-banana）时生效。";
    } else {
      const th = cap.thinking || {};
      const chips = [`<span class="pill primary" translate="no">家族 ${escHtml(cap.family || "—")}</span>`];
      if (th.kind === "level") chips.push(`<span class="pill" translate="no">思考 ${escHtml((th.levels || []).join(" / "))}</span>`);
      else chips.push(`<span class="pill">无思考调节</span>`);
      if (cap.is_image) {
        chips.push(`<span class="pill warning">生图专用</span>`);
        chips.push(`<span class="pill">分辨率 ${escHtml((cap.image_sizes || []).join("/"))}</span>`);
        chips.push(`<span class="pill">比例 ${(cap.image_aspect_ratios || []).length} 种</span>`);
      } else {
        if (cap.max_nonstream_output_tokens) chips.push(`<span class="pill success">一元上限 ${Math.round(cap.max_nonstream_output_tokens / 1024)}K</span>`);
        chips.push(`<span class="pill">支持函数调用</span>`);
      }
      if (cap.supports_search) chips.push(`<span class="pill">支持联网搜索</span>`);
      capsBox.innerHTML = chips.join("");

      const isLvl = th.kind === "level";
      $("thinking_g3_level").disabled = !isLvl;
      $("wrapG3Level").style.opacity = isLvl ? "1" : "0.55";
      if (cap.is_image) $("thinkNote").textContent = "生图模型思考档位：选「自动」即采用官方原生默认，亦可在上方手动指定档位。";
      else if (isLvl) {
        const lvs = th.levels || [];
        const b1 = lvs.includes("minimal") ? "最低合法档 minimal" : "最低合法档 low";
        const b2 = lvs.includes("xhigh") ? "原生支持 xhigh" : "不支持 xhigh（自动降级 high）";
        $("thinkNote").textContent = `支持思考档位：${lvs.join(" / ")}（${b1}；${b2}）。`;
      } else $("thinkNote").textContent = "该模型不支持思考档位调节。";

      const imgOn = Boolean(cap.is_image);
      $("image_size").disabled = !imgOn;
      $("image_aspect_ratio").disabled = !imgOn;
      $("imageNote").textContent = imgOn
        ? `支持宽高比：${(cap.image_aspect_ratios || []).join("、")}；支持分辨率：${(cap.image_sizes || []).join(" / ")}。`
        : "当前所选为文本模型，无需配置生图分辨率与宽高比（切换到生图模型自动解锁）。";
    }

    updateLivePipeline();
    refreshDirtyState();
    if (!skipUrl) syncUrlHash();
  }

  function applyGlobalToForm() {
    GLOBAL_KEYS.forEach((k) => setElVal(k, GLOBAL_SETTINGS[k]));
    renderLocFallbackUI();
  }

  function countModelDirty() {
    if (!Object.keys(GLOBAL_SETTINGS).length) return 0;
    const baseM = getSavedScopeModel(currentScope);
    const cap = currentScope === "__global__" ? null : (CAPS[currentScope] || null);
    let diff = 0;
    PER_MODEL_KEYS.forEach((k) => {
      if ((k === "image_size" || k === "image_aspect_ratio") && cap && !cap.is_image) return;
      if (k === "thinking_g3_level" && cap && (cap.thinking || {}).kind !== "level") return;
      const expected = k === "image_aspect_ratio"
        ? ((baseM[k] && (!cap || !cap.is_image || (cap.image_aspect_ratios || []).includes(baseM[k]))) ? baseM[k] : "")
        : baseM[k];
      if (normVal(k, expected) !== normVal(k, getElVal(k))) diff++;
    });
    return diff;
  }

  function countGlobalDirty() {
    if (!Object.keys(GLOBAL_SETTINGS).length) return 0;
    let diff = 0;
    GLOBAL_KEYS.forEach((k) => { if (normVal(k, GLOBAL_SETTINGS[k]) !== normVal(k, getElVal(k))) diff++; });
    return diff;
  }

  function countDirtyDiffs() { return countModelDirty() + countGlobalDirty(); }

  function updateLivePipeline() {
    const pre = getElVal("prefill_mode") || "smart";
    const ntm = getElVal("native_thinking_mode") || "request";
    const lv = getElVal("thinking_g3_level") || "";
    const sbox = Boolean(getElVal("synthetic_sandbox_enabled"));
    const fake = Boolean(getElVal("fake_streaming"));

    const preMap = { smart: "预填充：智能并入", keep_turn: "预填充：保留轮次", minimal: "预填充：最小占位", off: "预填充：关闭" };
    const thinkLabel = ntm === "off"
      ? "思考：关闭"
      : (ntm === "console" ? `思考：${lv || "默认"}` : `思考：${lv || "自动"}`);
    const antiLabel = sbox ? "抗截断：compose_reply" : "抗截断：原生";
    const streamLabel = fake ? "假流式保活" : "真流式";
    const sep = `<span class="pipe-sep" aria-hidden="true">→</span>`;

    $("livePipelineTrack").innerHTML = `
      <span class="pipe-item">请求</span>${sep}<span class="pipe-item ${pre === "off" ? "is-muted" : "is-hi"}">${preMap[pre] || pre}</span>${sep}<span class="pipe-item ${ntm === "off" ? "is-muted" : "is-think"}">${escHtml(thinkLabel)}</span>${sep}<span class="pipe-item ${sbox ? "is-mint" : "is-muted"}">${antiLabel}</span>${sep}<span class="pipe-item is-hi">${streamLabel}</span>
    `;
  }

  let dirtyBarHoldTimer = 0;

  function clearDirtyBarHold() {
    if (dirtyBarHoldTimer) {
      clearTimeout(dirtyBarHoldTimer);
      dirtyBarHoldTimer = 0;
    }
  }

  function holdDirtyBarForDone(btn) {
    clearDirtyBarHold();
    const wrap = $("dirtyBarWrap");
    if (wrap) {
      wrap.classList.add("show");
      wrap.setAttribute("aria-hidden", "false");
      setElInert(wrap, false);
    }
    document.body.classList.add("has-dirty-bar");
    if ($("dirtyBarText")) $("dirtyBarText").textContent = "配置已保存";
    if (btn) flashBtnDone(btn, { label: "已保存", duration: 900 });
    dirtyBarHoldTimer = setTimeout(() => {
      dirtyBarHoldTimer = 0;
      refreshDirtyState();
    }, 650);
  }

  function refreshDirtyState() {
    const diff = countDirtyDiffs();
    const isParamsActive = $("panel-params").classList.contains("active");
    const wrap = $("dirtyBarWrap");
    if (!wrap) return;
    if (diff > 0) {
      clearDirtyBarHold();
      const dirtyBtn = $("btnDirtySave");
      if (dirtyBtn && dirtyBtn.classList.contains("btn-state-done")) {
        setBtnState(dirtyBtn, "idle");
      }
    } else if (dirtyBarHoldTimer && isParamsActive) {
      wrap.classList.add("show");
      wrap.setAttribute("aria-hidden", "false");
      setElInert(wrap, false);
      document.body.classList.add("has-dirty-bar");
      return;
    }
    if (!isParamsActive) clearDirtyBarHold();
    const show = diff > 0 && isParamsActive;
    if ($("dirtyBarText")) $("dirtyBarText").textContent = `${diff} 项改动未保存`;
    wrap.classList.toggle("show", show);
    wrap.setAttribute("aria-hidden", show ? "false" : "true");
    setElInert(wrap, !show);
    document.body.classList.toggle("has-dirty-bar", show);
  }

  window.onParamChange = function () { updateLivePipeline(); refreshDirtyState(); };

  function numOr(id, fallback) {
    const raw = String(getElVal(id) || "").trim();
    if (raw === "") return fallback;
    const v = Number(raw);
    return Number.isFinite(v) ? v : fallback;
  }

  function collectModelPatch() {
    return {
      native_thinking_mode: getElVal("native_thinking_mode"),
      thinking_g3_level: getElVal("thinking_g3_level"),
      image_size: getElVal("image_size"),
      image_aspect_ratio: getElVal("image_aspect_ratio"),
      default_temperature: null,
      default_top_p: null,
      default_max_tokens: null,
      sampling_policy: "auto",
      inject_system_instruction: getElVal("inject_system_instruction"),
      inject_prefill: getElVal("inject_prefill"),
      prefill_instruction: getElVal("prefill_instruction"),
      image_system_instruction: Boolean(getElVal("image_system_instruction")),
      inject_prefill_for_image: Boolean(getElVal("inject_prefill_for_image")),
      prefill_cot_guard: true,
      prefill_mode: getElVal("prefill_mode"),
      prefill_suppress_thinking: Boolean(getElVal("prefill_suppress_thinking")),
      synthetic_sandbox_enabled: Boolean(getElVal("synthetic_sandbox_enabled"))
    };
  }

  function collectGlobalInfraPatch() {
    return {
      express_location: getElVal("express_location"),
      express_location_fallback_enabled: Boolean(getElVal("express_location_fallback_enabled")),
      express_location_fallbacks: LOC_FALLBACKS.slice(),
      img_compress_enabled: Boolean(getElVal("img_compress_enabled")),
      img_compress_max_dim: numOr("img_compress_max_dim", 1536),
      img_compress_max_mb: numOr("img_compress_max_mb", 1.5),
      img_compress_quality: numOr("img_compress_quality", 85),
      retry_max: numOr("retry_max", 10),
      retry_backoff_seconds: numOr("retry_backoff_seconds", 5),
      cross_channel_fallback: Boolean(getElVal("cross_channel_fallback")),
      fake_streaming: Boolean(getElVal("fake_streaming")),
      fake_streaming_interval: numOr("fake_streaming_interval", 1),
      resumable_enabled: Boolean(getElVal("resumable_enabled")),
      resumable_ttl_seconds: numOr("resumable_ttl_seconds", 1800),
      resumable_max_streams: numOr("resumable_max_streams", 200),
      roundrobin: Boolean(getElVal("roundrobin")),
      safety_score: Boolean(getElVal("safety_score")),
      debug_outbound: Boolean(getElVal("debug_outbound"))
    };
  }

  function resolveSaveParamsBtn(mode, btnEl) {
    if (btnEl instanceof HTMLElement) return btnEl;
    if (mode === "global") return $("btnGlobalSave");
    if (mode === "model") return $("btnScopeSave");
    const dirtyWrap = $("dirtyBarWrap");
    if (dirtyWrap && dirtyWrap.classList.contains("show") && $("btnDirtySave")) {
      return $("btnDirtySave");
    }
    return paramsSubMode === "global" ? $("btnGlobalSave") : $("btnScopeSave");
  }

  window.saveParams = async function (targetMode, btnEl) {
    const mode = targetMode || "all";
    const btn = resolveSaveParamsBtn(mode, btnEl);
    const isDirtyBarSave = Boolean(btn && btn.id === "btnDirtySave");
    const modelPatch = collectModelPatch();
    const infraPatch = collectGlobalInfraPatch();
    const mDirty = countModelDirty();
    const gDirty = countGlobalDirty();
    if (btn) setBtnState(btn, "loading", { label: "保存中…" });
    try {
      if (mode === "global") {
        const r = await apiFetch("/api/settings", {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(infraPatch)
        });
        if (!r.ok) {
          if (btn) setBtnState(btn, "idle");
          showToast("保存全局基础设施设置失败，请检查数值范围后重试。", { type: "error" });
          return false;
        }
        GLOBAL_SETTINGS = await r.json();
        applyGlobalToForm();
        updateLivePipeline();
        refreshDirtyState();
        if (btn) flashBtnDone(btn, { label: "已保存" });
        showToast("全局基础设施设置已保存");
        scheduleLabInspect();
        return true;
      }

      if (mode === "model") {
        if (currentScope === "__global__") {
          const r = await apiFetch("/api/settings", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(modelPatch)
          });
          if (!r.ok) {
            if (btn) setBtnState(btn, "idle");
            showToast("保存全局默认参数失败，请稍后重试。", { type: "error" });
            return false;
          }
          GLOBAL_SETTINGS = await r.json();
          applyScopeToForm("__global__", true);
          if (btn) flashBtnDone(btn, { label: "已保存" });
          showToast("全局默认模型参数已保存");
        } else {
          const rm = await apiFetch("/api/model-overrides/" + encodeURIComponent(currentScope), {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(modelPatch)
          });
          const dm = await rm.json().catch(() => ({}));
          if (!rm.ok) {
            if (btn) setBtnState(btn, "idle");
            showToast("保存模型专属参数失败，请稍后重试。", { type: "error" });
            return false;
          }
          OVERRIDES[currentScope] = dm.override || modelPatch;
          fillModelSelects();
          applyScopeToForm(currentScope, true);
          if (btn) flashBtnDone(btn, { label: "已保存" });
          showToast(`已保存 ${currentScope} 的专属参数`);
        }
        scheduleLabInspect();
        return true;
      }

      if (currentScope === "__global__") {
        const merged = Object.assign({}, mDirty > 0 ? modelPatch : {}, gDirty > 0 ? infraPatch : {});
        const payload = Object.keys(merged).length ? merged : Object.assign({}, modelPatch, infraPatch);
        const r = await apiFetch("/api/settings", {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
        });
        if (!r.ok) {
          if (btn) setBtnState(btn, "idle");
          showToast("保存全局配置失败，请稍后重试。", { type: "error" });
          return false;
        }
        GLOBAL_SETTINGS = await r.json();
        if (isDirtyBarSave) holdDirtyBarForDone(btn);
        applyGlobalToForm();
        applyScopeToForm("__global__", true);
        if (!isDirtyBarSave && btn) flashBtnDone(btn, { label: "已保存" });
        showToast("全局配置已保存");
      } else {
        const savedParts = [];
        if (gDirty > 0) {
          const rg = await apiFetch("/api/settings", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(infraPatch)
          });
          if (!rg.ok) {
            if (btn) setBtnState(btn, "idle");
            showToast("保存全局基础设施设置失败，请稍后重试。", { type: "error" });
            return false;
          }
          GLOBAL_SETTINGS = await rg.json();
          applyGlobalToForm();
          savedParts.push("全局基础设施设置");
        }
        if (mDirty > 0) {
          const rm = await apiFetch("/api/model-overrides/" + encodeURIComponent(currentScope), {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(modelPatch)
          });
          const dm = await rm.json().catch(() => ({}));
          if (!rm.ok) {
            if (btn) setBtnState(btn, "idle");
            showToast("保存模型专属参数失败，请稍后重试。", { type: "error" });
            return false;
          }
          OVERRIDES[currentScope] = dm.override || modelPatch;
          fillModelSelects();
          savedParts.push(`${currentScope} 专属参数`);
          if (isDirtyBarSave) holdDirtyBarForDone(btn);
          applyScopeToForm(currentScope, true);
        } else {
          if (isDirtyBarSave && savedParts.length) holdDirtyBarForDone(btn);
          updateLivePipeline();
          refreshDirtyState();
        }
        if (isDirtyBarSave) {
          if (!savedParts.length && btn) setBtnState(btn, "idle");
        } else if (btn) {
          flashBtnDone(btn, { label: "已保存" });
        }
        showToast(savedParts.length ? `已保存：${savedParts.join(" 与 ")}` : "当前没有需要保存的改动");
      }
      scheduleLabInspect();
      return true;
    } catch (e) {
      if (btn) setBtnState(btn, "idle");
      showToast("无法连接服务器，配置尚未保存，请检查网络后重试。", { type: "error" });
      return false;
    }
  };

  window.clearModelOverride = function () {
    if (currentScope === "__global__") return;
    if (!OVERRIDES[currentScope]) { showToast("该模型当前未设置专属参数"); return; }
    const target = currentScope;
    openConfirmModal({
      title: `恢复 ${target} 为全局默认？`,
      desc: "此操作将清除该模型的全部专属覆写参数，立即改为继承全局默认配置。",
      confirmLabel: "恢复全局默认",
      onConfirm: async () => {
        try {
          const r = await apiFetch("/api/model-overrides/" + encodeURIComponent(target), { method: "DELETE" });
          if (r.ok) {
            delete OVERRIDES[target];
            fillModelSelects();
            applyScopeToForm(target, true);
            scheduleLabInspect();
            showToast(`已恢复 ${target} 为全局默认`);
          } else {
            showToast("恢复全局默认失败，请稍后重试。", { type: "error" });
          }
        } catch (e) {
          showToast("无法连接服务器，恢复默认失败，请检查网络后重试。", { type: "error" });
        }
      }
    });
  };

  window.discardParams = function () {
    clearDirtyBarHold();
    applyGlobalToForm();
    applyScopeToForm(currentScope, true);
    showToast("已撤销未保存的修改");
  };

  window.setParamsSub = function (sub, skipUrl) {
    paramsSubMode = sub === "global" ? "global" : "model";
    const isGlobal = paramsSubMode === "global";
    $("subParamModelBtn").classList.toggle("active", !isGlobal);
    $("subParamGlobalBtn").classList.toggle("active", isGlobal);
    $("subParamModelBtn").setAttribute("aria-selected", !isGlobal ? "true" : "false");
    $("subParamGlobalBtn").setAttribute("aria-selected", isGlobal ? "true" : "false");
    $("paramsSubModel").classList.toggle("is-hidden", isGlobal);
    $("paramsSubGlobal").classList.toggle("is-hidden", !isGlobal);
    syncSegFor($("subParamModelBtn"));
    if (currentTab === "params" && typeof T.setSceneTab === "function") T.setSceneTab(getCurrentSceneKey());
    if (!skipUrl) syncUrlHash();
  };

  function openDirtyModal() {
    const dlg = $("dirtyModal");
    if (!dlg) return;
    if ($("btnDirtyModalSave")) setBtnState($("btnDirtyModalSave"), "idle");
    dirtyTriggerEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.classList.add("open");
    }
    const stayBtn = dlg.querySelector(".btn-ghost");
    if (stayBtn) stayBtn.focus();
  }

  window.handleScopeChange = function (newScope) {
    if (countModelDirty() > 0) {
      $("scopeSelect").value = currentScope;
      pendingAction = () => applyScopeToForm(newScope);
      openDirtyModal();
    } else {
      applyScopeToForm(newScope);
    }
  };

  window.closeDirtyModal = function () {
    pendingAction = null;
    const dlg = $("dirtyModal");
    if (dlg) {
      if (typeof dlg.close === "function" && dlg.open) dlg.close();
      dlg.classList.remove("open");
    }
    if ($("btnDirtyModalSave")) setBtnState($("btnDirtyModalSave"), "idle");
    if (dirtyTriggerEl && document.contains(dirtyTriggerEl)) dirtyTriggerEl.focus();
    dirtyTriggerEl = null;
  };

  if ($("dirtyModal")) {
    $("dirtyModal").addEventListener("close", () => {
      pendingAction = null;
      if ($("btnDirtyModalSave")) setBtnState($("btnDirtyModalSave"), "idle");
      if (dirtyTriggerEl && document.contains(dirtyTriggerEl)) dirtyTriggerEl.focus();
      dirtyTriggerEl = null;
    });
  }

  window.confirmDirtyAction = async function (shouldSave, btnEl) {
    if (shouldSave) {
      const saveBtn = (btnEl instanceof HTMLElement) ? btnEl : $("btnDirtyModalSave");
      const ok = await window.saveParams("all", saveBtn);
      if (!ok) return;
    } else {
      clearDirtyBarHold();
      applyGlobalToForm();
      applyScopeToForm(currentScope, true);
    }
    const fn = pendingAction;
    window.closeDirtyModal();
    if (fn) fn();
  };

  window.toggleHelpById = function (btn, id) {
    const drawer = $(id);
    if (!drawer) return;
    const open = drawer.classList.toggle("open");
    drawer.setAttribute("aria-hidden", open ? "false" : "true");
    setElInert(drawer, !open);
    btn.classList.toggle("open", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  };

  async function loadParamsAndCaps() {
    try {
      const [rs, rc] = await Promise.all([
        apiFetch("/api/settings"),
        apiFetch("/api/capabilities")
      ]);
      if (rs.ok) GLOBAL_SETTINGS = await rs.json();
      if (rc.ok) {
        const c = await rc.json();
        CAPS = c.capabilities || {};
        OVERRIDES = c.overrides || {};
        ALL_MODELS = Array.isArray(c.models) ? c.models : [];
        MODEL_CATEGORIES = Array.isArray(c.categories) ? c.categories : [];
      }
      fillModelSelects();
      applyGlobalToForm();
      applyScopeToForm(currentScope, true);
      refreshLabInspector();
    } catch (e) {}
  }

  /* =====================================================================
     5. LIVE CONNECTIVITY TEST & REQUEST ANATOMY
     ===================================================================== */
  let labStream = true;
  let labAbortCtrl = null;
  let labInspectTimer = null;

  function syncLabTargetOptions() {
    const sel = $("labTarget");
    if (!sel) return;
    const prev = sel.value || "auto";
    const opts = [`<option value="auto">跟随当前全局路由（含轮询与容灾）</option>`];
    const savedKeys = KEYS.filter((k) => k && k.key && k.key_fp);
    if (savedKeys.length) {
      opts.push(`<optgroup label="定向单测 Express API Key（关闭兜底）">`);
      savedKeys.forEach((rec) => {
        const idx = KEYS.indexOf(rec) + 1;
        const pid = rec.project_id ? `项目 ${rec.project_id}` : "项目未探测";
        const st = rec.enabled === false ? " · 已停用" : "";
        opts.push(`<option value="key:${escHtml(rec.key_fp)}">仅测 Express Key #${idx}（${escHtml(pid)}${st}）</option>`);
      });
      opts.push(`</optgroup>`);
    }
    const ckLabel = cookieConfigured
      ? `仅测 Studio Cookie 直连（项目 ${cookieProjectId || "已配置"} · 单发直测）`
      : "仅测 Studio Cookie 直连（当前未配置）";
    opts.push(`<optgroup label="定向单测 Studio Cookie（不切全局主通道）"><option value="cookie">${escHtml(ckLabel)}</option></optgroup>`);

    sel.innerHTML = opts.join("");
    sel.value = Array.from(sel.options).some((o) => o.value === prev) ? prev : "auto";
    updateLabTargetBadge();
  }

  function updateLabTargetBadge() {
    const sel = $("labTarget");
    const pill = $("labTargetModePill");
    if (!sel || !pill) return;
    const v = sel.value || "auto";
    if (v === "auto") { pill.className = "pill"; pill.textContent = "跟随默认路由"; }
    else if (v === "cookie") { pill.className = "pill success"; pill.textContent = "单发直测 · 不切主通道"; }
    else { pill.className = "pill primary"; pill.textContent = "单发直测 · 关闭兜底"; }
  }

  function updateLabModelHint() {
    const m = $("labModel") ? $("labModel").value : "";
    const isImg = Boolean(CAPS[m] && CAPS[m].is_image);
    const ta = $("labPrompt");
    const hint = $("labReadyHint");
    if (ta) {
      ta.placeholder = isImg
        ? "输入生图提示词…（留空点发送将自动生成测试图）"
        : "输入任意测试提示词…（留空点发送将自动发出极简连通探针）";
    }
    if (hint) {
      hint.textContent = isImg
        ? "生图模型实测：自动预览返回图片并展示分辨率与宽高比"
        : "将按当前生效规则发往真实上游";
    }
  }

  window.onLabTargetChange = function () { updateLabTargetBadge(); scheduleLabInspect(); };
  window.onLabModelChange = function () { updateLabModelHint(); scheduleLabInspect(); };

  window.testKeyDirect = async function (uid) {
    syncKeysFromDom();
    const idx = findKeyIndexByUid(uid);
    const rec = idx >= 0 ? KEYS[idx] : null;
    if (!rec || !rec.key) { showToast("请先在该行填入 Express API Key。", { type: "error" }); return; }
    let fp = rec.key_fp;
    if (!fp) {
      await autoSaveExpressKeys("已自动保存 Key，正在跳转实测", { skipSync: true });
      const saved = KEYS.find((x) => x.key === rec.key);
      fp = saved && saved.key_fp;
    }
    if (!fp) { showToast("Key 尚未保存成功，无法定位指纹，请先保存后重试。", { type: "error" }); return; }
    window.setChannelSub("test");
    syncLabTargetOptions();
    if ($("labTarget")) { $("labTarget").value = "key:" + fp; updateLabTargetBadge(); }
    scheduleLabInspect();
    window.scrollTo({ top: 0, behavior: "instant" });
    const finalIdx = KEYS.findIndex((x) => x.key === rec.key);
    showToast(`已锁定 Express Key #${(finalIdx >= 0 ? finalIdx : idx) + 1}，点击「发送实测」即可验证`);
  };

  window.testCookieDirect = function () {
    window.setChannelSub("test");
    syncLabTargetOptions();
    if ($("labTarget")) { $("labTarget").value = "cookie"; updateLabTargetBadge(); }
    scheduleLabInspect();
    window.scrollTo({ top: 0, behavior: "instant" });
    showToast("已锁定仅测 Studio Cookie（不影响当前全局主通道）");
  };

  window.jumpToModelTest = function () {
    const targetModel = currentScope !== "__global__" ? currentScope : "";
    const go = () => {
      applyTab("channel");
      window.setChannelSub("test");
      if (targetModel && $("labModel") && Array.from($("labModel").options).some((o) => o.value === targetModel)) {
        $("labModel").value = targetModel;
      }
      updateLabModelHint();
      scheduleLabInspect();
    };
    if (currentTab === "params" && countDirtyDiffs() > 0) {
      pendingAction = go;
      openDirtyModal();
      return;
    }
    go();
  };

  window.setLabStream = function (isStream) {
    labStream = Boolean(isStream);
    $("labStreamYes").classList.toggle("active", labStream);
    $("labStreamNo").classList.toggle("active", !labStream);
    $("labStreamYes").setAttribute("aria-pressed", labStream ? "true" : "false");
    $("labStreamNo").setAttribute("aria-pressed", !labStream ? "true" : "false");
    syncSegFor($("labStreamYes"));
    scheduleLabInspect();
  };

  window.toggleLabOptional = function () {
    const area = $("labOptionalArea");
    if (!area) return;
    const open = area.classList.toggle("open");
    area.setAttribute("aria-hidden", open ? "false" : "true");
    setElInert(area, !open);
    if ($("labOptToggle")) $("labOptToggle").setAttribute("aria-expanded", open ? "true" : "false");
  };

  window.toggleLabThought = function () {
    const box = $("labThoughtBox");
    if (!box) return;
    const collapsed = box.classList.toggle("collapsed");
    if ($("labThoughtToggleBtn")) $("labThoughtToggleBtn").setAttribute("aria-expanded", collapsed ? "false" : "true");
    if ($("labThoughtStateText")) $("labThoughtStateText").textContent = collapsed ? "展开" : "折叠";
  };

  window.setLabView = function (view) {
    document.querySelectorAll("[data-labview]").forEach((b) => {
      const on = b.dataset.labview === view;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    syncSegFor(document.querySelector("[data-labview]"));
    document.querySelectorAll(".lab-subpanel").forEach((p) => p.classList.remove("active"));
    const panel = $("labView-" + view);
    if (panel) panel.classList.add("active");
  };

  function getLabBody() {
    return {
      model: $("labModel") ? $("labModel").value : "gemini-4-carbon",
      stream: labStream,
      prompt: $("labPrompt") ? $("labPrompt").value : "",
      system: $("labSystem") ? $("labSystem").value : "",
      prefill: $("labPrefill") ? $("labPrefill").value : "",
      target: $("labTarget") ? $("labTarget").value : "auto"
    };
  }

  function renderLabInspectData(data) {
    if (!data) return;
    const cards = Array.isArray(data.cards) ? data.cards : [];
    $("labInspectGrid").innerHTML = cards.map((c) => `
      <div class="inspect-item">
        <div class="inspect-k">${escHtml(c.k)}</div>
        <div class="inspect-v">${escHtml(c.v)}</div>
      </div>
    `).join("");
    $("labInspectJson").textContent = JSON.stringify(data.payload || {}, null, 2);
  }

  function scheduleLabInspect() {
    clearTimeout(labInspectTimer);
    labInspectTimer = setTimeout(refreshLabInspector, 150);
  }

  async function refreshLabInspector() {
    try {
      const r = await apiFetch("/api/lab/inspect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(getLabBody())
      });
      if (r.ok) renderLabInspectData(await r.json());
    } catch (e) {}
  }
  window.refreshLabInspector = scheduleLabInspect;

  function renderLabMetaBar(meta, statusTxt, statusCls) {
    const bar = $("labMetaBar");
    const credPill = $("labCredPill");
    const tagsEl = $("labMetaTags");
    if (!bar || !credPill || !tagsEl) return;
    bar.classList.remove("is-hidden");
    const m = meta || {};
    const loc = m.location ? ` (${m.location})` : "";
    const cred = m.cred_short ? `命中 ${m.cred_short}${loc}` : (m.target_label || "网关调度中");
    credPill.className = "pill " + (statusCls || "primary");
    credPill.textContent = statusTxt ? `${cred} · ${statusTxt}` : cred;

    const tags = [];
    if (m.targeted_single_shot) tags.push("单发直测");
    if (m.is_image) {
      const ic = m.image_config || {};
      tags.push(`生图 ${ic.image_size || "1K"}${ic.aspect_ratio ? " " + ic.aspect_ratio : ""}`);
    } else if (m.sandbox_active) tags.push("compose_reply 抗截断");
    if (m.prefill_active) tags.push("预填充");
    tagsEl.innerHTML = tags.map((t) => `<span class="mini-tag">${escHtml(t)}</span>`).join("");
  }

  function renderLabErrorCard(code, message, diag) {
    const card = $("labErrorCard");
    if (!card) return;
    const d = diag || {};
    const c = Number(d.code || code || 500);
    $("labErrorCode").textContent = `HTTP ${c}`;
    $("labErrorTitle").textContent = d.title || `上游返回异常 (HTTP ${c})`;
    $("labErrorHint").textContent = d.hint || "请核对凭证权限、区域设置或查看下方详细报错。";
    $("labErrorDetail").textContent = String(d.message || message || "未知错误");
    card.classList.remove("is-hidden");
  }

  function renderLabContentWithImages(rawText, isLive, meta) {
    const streamOut = $("labStreamText");
    const gallery = $("labImageGallery");
    const images = [];
    let cleaned = String(rawText || "").replace(/!\[([^\]]*)\]\((data:image\/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=\s]+)\)/g, (_, alt, uri) => {
      images.push({ alt: alt || "生成图像", src: uri.replace(/\s+/g, "") });
      return "";
    });
    if (!images.length) {
      cleaned = cleaned.replace(/(data:image\/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]{80,})/g, (uri) => {
        images.push({ alt: "生成图像", src: uri });
        return "";
      });
    }
    cleaned = cleaned.trim();

    if (images.length) {
      const ic = (meta && meta.image_config) || {};
      const badge = ic.image_size ? `${ic.image_size}${ic.aspect_ratio ? " " + ic.aspect_ratio : ""}` : "预览图";
      gallery.innerHTML = images.map((im, idx) => {
        const ext = (im.src.match(/^data:image\/([a-zA-Z0-9+.-]+);/) || [])[1] || "png";
        const fname = `vertex-test-${idx + 1}.${ext.replace("jpeg", "jpg")}`;
        return `
          <div class="lab-image-card">
            <button type="button" class="lab-img-btn" onclick="openDataImageNewTab(this.querySelector('img').src)" aria-label="在新标签页查看生成原图 #${idx + 1}">
              <img src="${im.src}" alt="${escHtml(im.alt)}" />
            </button>
            <div class="lab-image-foot">
              <span class="pill primary num">${escHtml(badge)} #${idx + 1}</span>
              <a class="btn btn-ghost btn-sm" href="${im.src}" download="${escHtml(fname)}">下载原图</a>
            </div>
          </div>
        `;
      }).join("");
      gallery.classList.remove("is-hidden");
      streamOut.classList.toggle("stream-output-placeholder", !cleaned);
      streamOut.innerHTML = (cleaned ? escHtml(cleaned) : `已成功生成 ${images.length} 张图像（见下方预览）`) + (isLive ? `<span class="typing-cursor" aria-hidden="true"></span>` : "");
    } else {
      gallery.classList.add("is-hidden");
      gallery.innerHTML = "";
      streamOut.classList.remove("stream-output-placeholder");
      if (isLive) streamOut.innerHTML = escHtml(rawText || "") + `<span class="typing-cursor" aria-hidden="true"></span>`;
      else streamOut.textContent = rawText || "（无可见正文）";
    }
  }

  window.openDataImageNewTab = function (src) {
    try {
      const w = window.open("");
      if (w) {
        w.document.write(`<!doctype html><html><body style="margin:0;background:#0f172a;display:flex;align-items:center;justify-content:center;min-height:100vh;"><img src="${src}" alt="原图预览" style="max-width:100%;max-height:100vh;object-fit:contain;" /></body></html>`);
        w.document.close();
      }
    } catch (e) {}
  };

  function renderLabTokens(u, finishReason) {
    const p = Number((u && u.prompt_tokens) || 0);
    const c = Number((u && u.cached_tokens) || 0);
    const th = Number((u && u.thoughts_tokens) || 0);
    const out = Number((u && u.output_tokens) || 0);
    const total = p + th + out;
    const cachePct = p > 0 ? ((c / p) * 100).toFixed(1) : "0.0";

    $("labTokTotal").textContent = total > 0 ? `合计 ${fmtNum(total)} Tokens` : "上游未回传用量（如部分 Cookie 接口）";
    if (total > 0) {
      $("labTokBar").innerHTML = `
        <div class="seg-in" style="width:${((p / total) * 100).toFixed(1)}%">
          <div class="seg-cache-overlay" style="width:${cachePct}%"></div>
        </div>
        <div class="seg-think" style="width:${((th / total) * 100).toFixed(1)}%"></div>
        <div class="seg-out" style="width:${((out / total) * 100).toFixed(1)}%"></div>
      `;
    } else $("labTokBar").innerHTML = "";

    const items = [
      { k: "输入 Prompt", v: `${fmtNum(p)} tk` },
      { k: "隐式前缀缓存命中", v: `${fmtNum(c)} tk (${cachePct}%)` },
      { k: "思考消耗", v: `${fmtNum(th)} tk` },
      { k: "可见正文输出", v: `${fmtNum(out)} tk` },
      { k: "结束原因", v: String(finishReason || "stop").toUpperCase() },
      { k: "传输模式", v: labStream ? "流式" : "非流式" }
    ];
    $("labTokenGrid").innerHTML = items.map((i) => `
      <div class="inspect-item">
        <div class="inspect-k">${escHtml(i.k)}</div>
        <div class="inspect-v num">${escHtml(i.v)}</div>
      </div>
    `).join("");
  }

  function updateLabTiming(conn, think, gen, total, tps) {
    const sum = Math.max(0.01, Number(total || (conn + think + gen)));
    const cPct = Math.max(2, (conn / sum) * 100);
    const thPct = think > 0 ? Math.max(2, (think / sum) * 100) : 0;
    const gPct = gen > 0 ? Math.max(2, (gen / sum) * 100) : 0;
    const norm = cPct + thPct + gPct;

    $("labSpeedPill").className = "pill success num";
    $("labSpeedPill").textContent = tps ? `${Number(tps).toFixed(1)} tok/s · 总耗时 ${sum.toFixed(2)}s` : `总耗时 ${sum.toFixed(2)}s`;
    $("labTimingBar").innerHTML = `
      <div class="t-conn" style="width:${((cPct / norm) * 100).toFixed(1)}%"></div>
      ${thPct > 0 ? `<div class="t-think" style="width:${((thPct / norm) * 100).toFixed(1)}%"></div>` : ""}
      ${gPct > 0 ? `<div class="t-gen" style="width:${((gPct / norm) * 100).toFixed(1)}%"></div>` : ""}
    `;
    $("labTimingLegend").innerHTML = `
      <span><i class="swatch-dot" style="background:var(--warning)" aria-hidden="true"></i> 连接 ${Number(conn).toFixed(2)}s</span>
      <span><i class="swatch-dot" style="background:var(--think)" aria-hidden="true"></i> 思考 ${Number(think).toFixed(2)}s</span>
      <span><i class="swatch-dot" style="background:var(--accent)" aria-hidden="true"></i> 吐字 ${Number(gen).toFixed(2)}s</span>
    `;
  }

  function setLabBtnRunning(running) {
    const btn = $("labSendBtn");
    if (!btn) return;
    if (running) {
      btn.className = "btn btn-danger-soft";
      btn.innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>中止`;
    } else {
      btn.className = "btn btn-primary";
      btn.innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>发送实测`;
    }
  }

  window.runLabTest = async function () {
    if (labAbortCtrl) {
      labAbortCtrl.abort();
      labAbortCtrl = null;
      setLabBtnRunning(false);
      showToast("已中止当前实测请求");
      return;
    }

    window.setLabView("stream");
    labAbortCtrl = new AbortController();
    setLabBtnRunning(true);

    const thoughtBox = $("labThoughtBox");
    const thoughtText = $("labThoughtText");
    const streamOut = $("labStreamText");
    const errCard = $("labErrorCard");
    const gallery = $("labImageGallery");
    thoughtBox.classList.add("is-hidden");
    thoughtBox.classList.remove("collapsed");
    if ($("labThoughtToggleBtn")) $("labThoughtToggleBtn").setAttribute("aria-expanded", "true");
    if ($("labThoughtStateText")) $("labThoughtStateText").textContent = "折叠";
    thoughtText.textContent = "";
    errCard.classList.add("is-hidden");
    gallery.classList.add("is-hidden");
    gallery.innerHTML = "";
    streamOut.classList.remove("is-hidden", "stream-output-placeholder");
    streamOut.innerHTML = `<span class="typing-cursor" aria-hidden="true"></span>`;
    $("labSpeedPill").className = "pill primary num";
    $("labSpeedPill").textContent = "连接上游中…";
    $("labTimingBar").innerHTML = `<div class="t-conn" style="width:100%;opacity:0.45"></div>`;

    const body = getLabBody();
    renderLabMetaBar({ target_label: $("labTarget") ? $("labTarget").options[$("labTarget").selectedIndex].text : "默认路由", targeted_single_shot: body.target !== "auto" }, "请求中…", "primary");

    let accThought = "";
    let accBody = "";
    let lastMeta = null;
    const t0 = performance.now();

    try {
      const r = await apiFetch("/api/lab/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: labAbortCtrl.signal
      });
      if (!r.ok || !r.body) {
        const errTxt = await r.text().catch(() => `HTTP ${r.status}`);
        streamOut.classList.add("is-hidden");
        renderLabErrorCard(r.status, errTxt, null);
        renderLabMetaBar(lastMeta, `HTTP ${r.status}`, "danger");
        $("labSpeedPill").className = "pill danger";
        $("labSpeedPill").textContent = `HTTP ${r.status}`;
        return;
      }

      const reader = r.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        while (buf.includes("\n\n")) {
          const idx = buf.indexOf("\n\n");
          const frame = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          for (const rawLine of frame.split("\n")) {
            const line = rawLine.trim();
            if (!line.startsWith("data:")) continue;
            const jsonStr = line.slice(5).trim();
            if (!jsonStr) continue;
            let ev;
            try { ev = JSON.parse(jsonStr); } catch (e) { continue; }
            if (ev.type === "inspect" && ev.inspect) {
              renderLabInspectData(ev.inspect);
            } else if (ev.type === "thought") {
              accThought += ev.delta || "";
              thoughtBox.classList.remove("is-hidden");
              thoughtText.textContent = accThought;
              $("labThoughtMeta").textContent = `思考过程（${accThought.length} 字）`;
              const sec = ((performance.now() - t0) / 1000).toFixed(1);
              $("labSpeedPill").textContent = `思考中 · ${sec}s`;
            } else if (ev.type === "content") {
              accBody += ev.delta || "";
              if (!accBody.includes("data:image/")) {
                streamOut.innerHTML = escHtml(accBody) + `<span class="typing-cursor" aria-hidden="true"></span>`;
              } else {
                streamOut.innerHTML = `正在接收图像数据（${fmtNum(accBody.length)} 字符）…<span class="typing-cursor" aria-hidden="true"></span>`;
              }
              const sec = ((performance.now() - t0) / 1000).toFixed(1);
              $("labSpeedPill").textContent = `接收中 · ${accBody.length} 字 · ${sec}s`;
            } else if (ev.type === "error") {
              lastMeta = ev.meta || lastMeta;
              streamOut.classList.add("is-hidden");
              renderLabErrorCard(ev.code || 500, ev.message || "未知错误", ev.diagnosis);
              renderLabMetaBar(lastMeta, `失败 HTTP ${ev.code || 500}`, "danger");
              $("labSpeedPill").className = "pill danger";
              $("labSpeedPill").textContent = `失败 (HTTP ${ev.code || 500})`;
            } else if (ev.type === "done") {
              lastMeta = ev.meta || lastMeta;
              renderLabMetaBar(lastMeta, "200 OK", "success");
              renderLabContentWithImages(accBody, false, lastMeta);
              if (ev.timing) updateLabTiming(ev.timing.conn, ev.timing.think, ev.timing.gen, ev.timing.total, ev.timing.tps);
              renderLabTokens(ev.usage, ev.finish_reason);
            }
          }
        }
      }
      if (accBody && streamOut.querySelector(".typing-cursor")) {
        renderLabContentWithImages(accBody, false, lastMeta);
      }
    } catch (e) {
      if (e && e.name === "AbortError") {
        renderLabContentWithImages(accBody ? (accBody + "\n\n[已手动中止]") : "[已手动中止]", false, lastMeta);
        renderLabMetaBar(lastMeta, "已中止", "warning");
        $("labSpeedPill").className = "pill warning";
        $("labSpeedPill").textContent = "已中止";
      } else {
        streamOut.classList.add("is-hidden");
        renderLabErrorCard(0, e && e.message ? e.message : String(e), {
          code: 0,
          title: "网络连接异常",
          hint: "浏览器与本服务之间的连接被中断，请确认服务仍在运行。",
          message: e && e.message ? e.message : String(e)
        });
        renderLabMetaBar(lastMeta, "连接异常", "danger");
        $("labSpeedPill").className = "pill danger";
        $("labSpeedPill").textContent = "连接异常";
      }
    } finally {
      labAbortCtrl = null;
      setLabBtnRunning(false);
      recordsDirty = true;
      modelDetailCache = {};
      fetchStats();
      if (currentTab === "logs" && logsSubMode === "records") {
        fetchRecords({ reset: true });
      }
      loadExpressKeysQuiet();
      loadRuntime();
    }
  };

  /* =====================================================================
     6. PERSISTENT CALL RECORDS (PAGINATED + LAZY DETAIL) & LIVE SSE TERMINAL
     ===================================================================== */
  const REC_PAGE_SIZE = 30;
  let CALL_RECORDS = [];
  let CALL_RECORD_MAP = {};
  let recFilter = "all";
  let recModelFilter = "";
  let recHasMore = false;
  let recFilteredTotal = 0;
  let recAllTotal = 0;
  let recordsDirty = true;
  let recordsLoadedOnce = false;
  let recordsFetchSeq = 0;
  let openRecIds = {};

  function syncMobileTermLock() {
    const lock = currentTab === "logs" && logsSubMode === "terminal";
    document.body.classList.toggle("mobile-term-open", lock);
  }

  window.setLogsSub = function (sub, skipUrl) {
    logsSubMode = sub === "terminal" ? "terminal" : "records";
    const isRec = logsSubMode === "records";
    $("logsSubRecBtn").classList.toggle("active", isRec);
    $("logsSubTermBtn").classList.toggle("active", !isRec);
    $("logsSubRecBtn").setAttribute("aria-selected", isRec ? "true" : "false");
    $("logsSubTermBtn").setAttribute("aria-selected", !isRec ? "true" : "false");
    $("logsSubRecords").classList.toggle("is-hidden", !isRec);
    $("logsSubTerminal").classList.toggle("is-hidden", isRec);
    syncSegFor($("logsSubTermBtn"));
    syncMobileTermLock();
    if (currentTab === "logs" && typeof T.setSceneTab === "function") T.setSceneTab(getCurrentSceneKey());
    if (!skipUrl) syncUrlHash();
    if (isRec) {
      syncSegFor($("fltRecAll"), { instant: true });
      requestAnimationFrame(() => syncSegFor($("fltRecAll"), { instant: true }));
      if (recordsDirty || !recordsLoadedOnce) fetchRecords({ reset: true });
    } else {
      window.renderTerminal();
      window.scrollTo({ top: 0, behavior: "instant" });
      if (termAutoscroll) scrollTerminalBottom();
    }
  };

  window.setRecFilter = function (f) {
    recFilter = f;
    document.querySelectorAll("[data-recfilter]").forEach((b) => {
      const on = b.dataset.recfilter === f;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    syncSegFor($("fltRecAll"));
    fetchRecords({ reset: true });
  };

  window.setRecModelFilter = function (modelName) {
    recModelFilter = String(modelName || "").trim();
    fetchRecords({ reset: true });
  };

  window.resetRecFilters = function () {
    recFilter = "all";
    recModelFilter = "";
    document.querySelectorAll("[data-recfilter]").forEach((b) => {
      const on = b.dataset.recfilter === "all";
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    syncSegFor($("fltRecAll"));
    if ($("recModelFilter")) $("recModelFilter").value = "";
    fetchRecords({ reset: true });
  };

  function syncRecModelSelect(models) {
    const sel = $("recModelFilter");
    if (!sel) return;
    const list = Array.isArray(models) ? models.slice() : [];
    if (recModelFilter && !list.includes(recModelFilter)) list.unshift(recModelFilter);
    const curOpts = Array.from(sel.options).map((o) => o.value);
    const nextOpts = [""].concat(list);
    if (curOpts.length !== nextOpts.length || curOpts.some((v, idx) => v !== nextOpts[idx])) {
      sel.innerHTML = `<option value="">全部模型</option>` + list.map((m) => (
        `<option value="${escHtml(m)}">${escHtml(m)}</option>`
      )).join("");
    }
    sel.value = recModelFilter;
  }

  function renderRecordFinishPill(r) {
    const b = r.badge_type;
    const rt = Number(r.retries || 0);
    const rawFr = String(r.raw_finish_reason || "").toUpperCase();
    if (b === "ok") return `<span class="pill success">成功</span>`;
    if (b === "retry_ok") return `<span class="pill warning">成功（重试×${rt}）</span>`;
    if (b === "trunc") {
      if (rawFr === "MALFORMED_FUNCTION_CALL" || rawFr === "MALFORMED_RESPONSE" || rawFr === "UNEXPECTED_TOOL_CALL") {
        return `<span class="pill danger">格式中断</span>`;
      }
      return `<span class="pill warning">截断（达上限）</span>`;
    }
    if (b === "cancel") return `<span class="pill">已取消 (499)</span>`;
    return `<span class="pill danger">失败 (${Number(r.code || 500)})${rt > 0 ? ` 重试×${rt}` : ""}</span>`;
  }

  function buildRecordDetailInnerHtml(r) {
    if (!r) return "";
    const pTk = Number(r.p_tk || 0);
    const cachedTk = Number(r.cached_tk || 0);
    const thTk = Number(r.th_tk || 0);
    const outTk = Number(r.out_tk || 0);
    const totalT = Math.max(0.01, Number(r.total_time || r.gen_time || 0.01));
    const connT = Number(r.conn_time != null ? r.conn_time : (r.ttft != null ? r.ttft : totalT * 0.15));
    const thinkT = Number(r.think_time || 0);
    const bodyT = Number(r.body_time != null ? r.body_time : Math.max(0.01, totalT - connT - thinkT));
    const tSum = Math.max(0.01, connT + thinkT + bodyT);
    return `
      <div class="timing-box mt-3">
        <div class="timing-head">
          <span>${escHtml(r.full_time || r.time || "")} / ${escHtml(r.mode || "")} / 思考 ${escHtml(r.thinking || "—")}</span>
          <span class="num">${r.tps ? `${r.tps_approx ? "≈" : ""}${Number(r.tps).toFixed(1)} tok/s` : `总耗时 ${totalT.toFixed(2)}s`}</span>
        </div>
        <div class="timing-bar">
          <div class="t-conn" style="width:${((connT / tSum) * 100).toFixed(1)}%"></div>
          ${thinkT > 0 ? `<div class="t-think" style="width:${((thinkT / tSum) * 100).toFixed(1)}%"></div>` : ""}
          ${bodyT > 0 ? `<div class="t-gen" style="width:${((bodyT / tSum) * 100).toFixed(1)}%"></div>` : ""}
        </div>
        <div class="timing-legend num">
          <span><i class="swatch-dot" style="background:var(--warning)" aria-hidden="true"></i> 连接 ${connT.toFixed(2)}s</span>
          <span><i class="swatch-dot" style="background:var(--think)" aria-hidden="true"></i> 思考 ${thinkT.toFixed(2)}s</span>
          <span><i class="swatch-dot" style="background:var(--accent)" aria-hidden="true"></i> 吐字 ${bodyT.toFixed(2)}s</span>
          ${r.has_usage ? `<span style="margin-inline-start:auto;">入 ${fmtNum(pTk)}${cachedTk > 0 ? ` (缓 ${fmtNum(cachedTk)})` : ""} / 思 ${fmtNum(thTk)} / 正 ${fmtNum(outTk)}</span>` : ""}
        </div>
      </div>
      ${r.detail ? `<div class="record-detail-text">${r.detail}</div>` : ""}
    `;
  }

  function buildRecordItemHtml(r) {
    const rid = Number(r.id || 0);
    const isOpen = Boolean(openRecIds[rid]);
    const pTk = Number(r.p_tk || 0);
    const cachedTk = Number(r.cached_tk || 0);
    const thTk = Number(r.th_tk || 0);
    const outTk = Number(r.out_tk || 0);
    const totTk = pTk + thTk + outTk;
    const cachePct = Number(r.cache_pct || (pTk > 0 && cachedTk > 0 ? ((cachedTk / pTk) * 100) : 0));
    const dotColor = r.group === "ok" ? "var(--success)" : (r.group === "cancel" ? "var(--text-muted)" : "var(--danger)");

    const cachePill = cachePct > 0
      ? `<span class="pill primary num"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>缓存 ${cachePct.toFixed(0)}%</span>`
      : "";

    const tags = [];
    if (r.sandbox) tags.push("抗截断");
    if (r.prefill) tags.push("预填充");
    if (r.search) tags.push("联网");
    if (r.tool_calls) tags.push("工具");
    const tagsHtml = tags.length ? `<span class="record-tags">${tags.map((t) => `<span class="mini-tag">${t}</span>`).join("")}</span>` : "";

    const totalT = Math.max(0.01, Number(r.total_time || r.gen_time || 0.01));

    return `
      <details class="record-item" data-rec-id="${rid}" ${isOpen ? "open" : ""} ontoggle="onRecordToggle(${rid}, this)">
        <summary class="record-head">
          <div class="record-left">
            <span class="swatch-dot" style="background:${dotColor}" aria-hidden="true"></span>
            <span class="mono muted-note" title="${escHtml(r.full_time || "")}">${escHtml(r.time || "")}</span>
            <strong class="mono" translate="no">${escHtml(r.model || "")}</strong>
            <span class="pill">${escHtml(r.cred || "—")}</span>
            ${cachePill}
            ${renderRecordFinishPill(r)}
            ${tagsHtml}
          </div>
          <div class="record-right num">
            <span>${totalT.toFixed(2)}s</span>
            <span>${totTk > 0 ? fmtTok(totTk) + " tk" : (r.out_chars > 0 ? fmtNum(r.out_chars) + " 字" : "—")}</span>
            <svg aria-hidden="true" class="record-chevron" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
          </div>
        </summary>
        <div class="record-detail" data-hydrated="${isOpen ? "1" : "0"}">${isOpen ? buildRecordDetailInnerHtml(r) : ""}</div>
      </details>
    `;
  }

  function renderRecordPager(loadingMore) {
    const pager = $("recordPager");
    if (!pager) return;
    if (!CALL_RECORDS.length) {
      pager.innerHTML = "";
      return;
    }
    const remain = Math.max(0, recFilteredTotal - CALL_RECORDS.length);
    const info = `<span class="num">已显示 ${fmtNum(CALL_RECORDS.length)} / 共 ${fmtNum(recFilteredTotal)} 条</span>`;
    if (recHasMore && remain > 0) {
      pager.innerHTML = `${info}<button type="button" class="btn btn-ghost btn-sm" ${loadingMore ? "disabled" : ""} onclick="loadMoreRecords()">${loadingMore ? "正在加载…" : `加载更多（剩余 ${fmtNum(remain)} 条）`}</button>`;
    } else {
      pager.innerHTML = info;
    }
  }

  function renderCallRecords() {
    const box = $("recordList");
    if (!CALL_RECORDS.length) {
      if (recAllTotal === 0) {
        box.innerHTML = `<div class="empty-state" data-empty="records">
          <p>暂无调用记录。发起一次实测或客户端对话后，此处将持久化展示模型、缓存命中率、耗时分段与 Token 明细。</p>
          <button type="button" class="btn btn-ghost btn-sm" onclick="jumpToModelTest()">发起一次实测</button>
        </div>`;
      } else {
        box.innerHTML = `<div class="empty-state" data-empty="records">
          <p>当前筛选条件下没有匹配的调用记录。</p>
          <button type="button" class="btn btn-ghost btn-sm" onclick="resetRecFilters()">显示全部记录</button>
        </div>`;
      }
      renderRecordPager(false);
      return;
    }
    box.innerHTML = CALL_RECORDS.map((r) => buildRecordItemHtml(r)).join("");
    renderRecordPager(false);
  }

  window.onRecordToggle = function (rid, detailsEl) {
    const isOpen = Boolean(detailsEl && detailsEl.open);
    if (isOpen) {
      openRecIds[rid] = true;
      const det = detailsEl.querySelector(".record-detail");
      if (det && det.dataset.hydrated !== "1") {
        det.innerHTML = buildRecordDetailInnerHtml(CALL_RECORD_MAP[rid]);
        det.dataset.hydrated = "1";
      }
    } else {
      delete openRecIds[rid];
    }
  };

  window.loadMoreRecords = function () {
    if (!recHasMore) return;
    renderRecordPager(true);
    fetchRecords({ reset: false, offset: CALL_RECORDS.length });
  };

  async function fetchRecords(opts) {
    const isReset = !(opts && opts.reset === false);
    const offset = isReset ? 0 : Math.max(0, Number((opts && opts.offset) || CALL_RECORDS.length));
    const mySeq = ++recordsFetchSeq;
    try {
      const qs = new URLSearchParams({
        limit: String(REC_PAGE_SIZE),
        offset: String(offset),
        group: recFilter || "all"
      });
      if (recModelFilter) qs.set("model", recModelFilter);
      const r = await apiFetch("/api/records?" + qs.toString());
      if (!r.ok) return;
      const d = await r.json();
      if (mySeq !== recordsFetchSeq) return;

      lastRecordsVersion = typeof d.version === "number" ? d.version : lastRecordsVersion;
      recordsDirty = false;
      recordsLoadedOnce = true;

      const incoming = Array.isArray(d.records) ? d.records : [];
      const scopeTot = Number(d.total || 0);
      recAllTotal = Number(d.all_total != null ? d.all_total : scopeTot);
      recFilteredTotal = Number(d.filtered_total != null ? d.filtered_total : incoming.length);
      recHasMore = Boolean(d.has_more);

      const okc = Number(d.ok_count || 0);
      const errc = Number(d.err_count || 0);
      $("navRecBadge").textContent = String(recAllTotal);
      $("fltRecAll").textContent = `全部 (${scopeTot})`;
      $("fltRecOk").textContent = `成功 (${okc})`;
      $("fltRecErr").textContent = `失败 (${errc})`;
      syncSegFor($("fltRecAll"));
      $("recAvgTtft").textContent = d.avg_ttft != null ? `平均首字 ${Number(d.avg_ttft).toFixed(2)}s` : "平均首字 —";
      $("recAvgTps").textContent = d.avg_tps != null ? `平均速度 ${Number(d.avg_tps).toFixed(1)} tok/s` : "平均速度 —";
      $("recAvgCache").textContent = d.avg_cache_pct != null ? `平均缓存 ${Number(d.avg_cache_pct).toFixed(1)}%` : "平均缓存 —";
      syncRecModelSelect(d.available_models || []);

      if (isReset) {
        CALL_RECORDS = incoming;
        CALL_RECORD_MAP = {};
        incoming.forEach((it) => { CALL_RECORD_MAP[Number(it.id || 0)] = it; });
        renderCallRecords();
      } else {
        const added = [];
        incoming.forEach((it) => {
          const rid = Number(it.id || 0);
          if (!CALL_RECORD_MAP[rid]) {
            CALL_RECORD_MAP[rid] = it;
            CALL_RECORDS.push(it);
            added.push(it);
          }
        });
        if (added.length && $("recordList")) {
          $("recordList").insertAdjacentHTML("beforeend", added.map((it) => buildRecordItemHtml(it)).join(""));
        }
        renderRecordPager(false);
      }
    } catch (e) {
      if (!isReset) renderRecordPager(false);
    }
  }

  window.clearCallRecords = function () {
    const totalToClear = recAllTotal || CALL_RECORDS.length;
    if (!totalToClear) { showToast("当前没有可清空的调用记录"); return; }
    openConfirmModal({
      title: `清空全部 ${totalToClear} 条调用记录？`,
      desc: "仅清空持久化调用明细列表，概览页历史聚合统计不受影响。清空后无法恢复。",
      confirmLabel: "清空调用记录",
      onConfirm: async () => {
        try {
          const r = await apiFetch("/api/records/clear", { method: "POST" });
          if (r.ok) {
            openRecIds = {};
            modelDetailCache = {};
            await fetchRecords({ reset: true });
            showToast("已清空调用记录明细");
          } else {
            showToast("清空记录失败，请稍后重试。", { type: "error" });
          }
        } catch (e) {
          showToast("无法连接服务器，清空失败，请检查网络后重试。", { type: "error" });
        }
      }
    });
  };

  /* ── Live SSE Terminal + Real Telemetry Status ── */
  const TERM_MAX_LINES = 250;
  let termAutoscroll = true;
  let termProgScroll = false;
  let termProgTimer = 0;
  let LOG_RAW_LINES = [];
  let termPendingLines = [];
  let termDomSynced = false;
  let sseStatus = "connecting"; // "open" | "connecting" | "error"

  function updateTerminalTelemetry() {
    const dot = $("termSseDot");
    const st = $("termSseState");
    const cnt = $("termLineCount");
    if (dot) {
      dot.className = "term-sse-dot" + (sseStatus === "open" ? "" : (sseStatus === "error" ? " is-error" : " is-connecting"));
    }
    const labelMap = {
      "sky-day": { open: "实时气泡流 · 在线", connecting: "实时气泡流 · 连接中…", error: "实时气泡流 · 自动重连中" },
      "paper-day": { open: "茶寮日志 · 在线", connecting: "茶寮日志 · 连接中…", error: "茶寮日志 · 断线重连中" },
      "pop-day": { open: "波普终端 · 在线", connecting: "波普终端 · 连接中…", error: "波普终端 · 自动重连中" },
      "star-night": { open: "极夜遥测 · 在线", connecting: "极夜遥测 · 连接中…", error: "极夜遥测 · 断线重连中" },
      "lacquer-night": { open: "漆阁实录 · 在线", connecting: "漆阁实录 · 连接中…", error: "漆阁实录 · 断线重连中" },
      "vinyl-night": { open: "黑胶监听 · 在线", connecting: "黑胶监听 · 连接中…", error: "黑胶监听 · 断线重连中" },
      "glass-day": { open: "琉璃遥测 · 在线", connecting: "琉璃遥测 · 连接中…", error: "琉璃遥测 · 自动重连中" },
      "glass-night": { open: "曜石流光 · 在线", connecting: "曜石流光 · 连接中…", error: "曜石流光 · 自动重连中" }
    };
    const pack = labelMap[currentTheme] || labelMap["sky-day"];
    if (st) st.textContent = pack[sseStatus] || pack.connecting;
    if (cnt) {
      cnt.textContent = `${LOG_RAW_LINES.length} / ${TERM_MAX_LINES} 行`;
    }
  }

  function setTermAutoscroll(on) {
    termAutoscroll = Boolean(on);
    const btn = $("termPauseBtn");
    if (btn) {
      btn.textContent = termAutoscroll ? "自动置底：开" : "自动置底：暂停";
      btn.classList.toggle("is-auto-on", termAutoscroll);
      btn.setAttribute("aria-pressed", termAutoscroll ? "true" : "false");
    }
  }

  function holdProgScrollGuard() {
    termProgScroll = true;
    if (termProgTimer) clearTimeout(termProgTimer);
    termProgTimer = setTimeout(() => {
      termProgTimer = 0;
      termProgScroll = false;
    }, 80);
  }

  function pinTerminalBottomSync(box) {
    if (!box) return;
    holdProgScrollGuard();
    box.scrollTop = Math.max(0, box.scrollHeight - box.clientHeight);
  }

  function scrollTerminalBottom() {
    const box = $("terminalBox");
    if (!box) return;
    pinTerminalBottomSync(box);
    requestAnimationFrame(() => {
      if (termAutoscroll) pinTerminalBottomSync(box);
    });
  }

  if ($("terminalBox")) {
    $("terminalBox").addEventListener("scroll", function () {
      if (termProgScroll) return;
      const distFromBottom = this.scrollHeight - this.scrollTop - this.clientHeight;
      if (distFromBottom > 40 && termAutoscroll) setTermAutoscroll(false);
      else if (distFromBottom <= 10 && !termAutoscroll) setTermAutoscroll(true);
    }, { passive: true });

    $("terminalBox").addEventListener("click", (e) => {
      const btn = e.target && e.target.closest ? e.target.closest("button.log-line") : null;
      if (!btn || !$("terminalBox").contains(btn)) return;
      copyRawLogLine(btn.dataset.raw || "");
    });
  }

  function classifyLogLevel(line) {
    if (line.includes("❌") || line.includes("🔴") || line.includes("ERROR")) return "err";
    if (line.includes("⚠️") || line.includes("🔄") || line.includes("🛑") || line.includes("WARN") || line.includes("重试")) return "warn";
    if (line.includes("✅") || line.includes("🎉") || line.includes("💰")) return "ok";
    return "info";
  }

  function createLogLineButton(raw) {
    const lv = classifyLogLevel(raw);
    const m = raw.match(/^(\[\d{2}:\d{2}:\d{2}\])\s*([\s\S]*)$/);
    const ts = m ? m[1] : "";
    const body = (m ? m[2] : raw).replace(/\r?\n+$/, "");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "log-line";
    btn.title = "点击或按回车复制本条日志";
    btn.dataset.raw = raw;
    if (ts) {
      const tsEl = document.createElement("span");
      tsEl.className = "log-ts";
      tsEl.textContent = ts;
      btn.appendChild(tsEl);
    }
    const lvEl = document.createElement("span");
    lvEl.className = `log-lv-${lv}`;
    lvEl.setAttribute("translate", "no");
    lvEl.textContent = lv.toUpperCase();
    btn.appendChild(lvEl);
    const bodyEl = document.createElement("span");
    bodyEl.textContent = body;
    btn.appendChild(bodyEl);
    return btn;
  }

  function flushIncrementalTerminalLines() {
    const box = $("terminalBox");
    if (!box) return;
    if (!termDomSynced) {
      termPendingLines = [];
      window.renderTerminal();
      return;
    }
    const incoming = termPendingLines;
    termPendingLines = [];
    if (!incoming.length) {
      updateTerminalTelemetry();
      return;
    }

    holdProgScrollGuard();
    if (box.firstElementChild && !box.firstElementChild.classList.contains("log-line")) {
      box.textContent = "";
    }
    const frag = document.createDocumentFragment();
    for (let i = 0; i < incoming.length; i++) {
      frag.appendChild(createLogLineButton(incoming[i]));
    }
    box.appendChild(frag);

    let removedH = 0;
    while (box.childElementCount > TERM_MAX_LINES && box.firstElementChild) {
      removedH += box.firstElementChild.offsetHeight || 0;
      box.removeChild(box.firstElementChild);
    }

    updateTerminalTelemetry();

    const termVisible = !$("logsSubTerminal").classList.contains("is-hidden");
    if (termAutoscroll && termVisible) {
      pinTerminalBottomSync(box);
    } else if (!termAutoscroll && removedH > 0) {
      box.scrollTop = Math.max(0, box.scrollTop - removedH);
    }
  }

  window.renderTerminal = function () {
    const box = $("terminalBox");
    if (!box) return;
    termPendingLines = [];
    updateTerminalTelemetry();

    const prevScrollTop = box.scrollTop;
    holdProgScrollGuard();
    if (!LOG_RAW_LINES.length) {
      box.innerHTML = `<div class="muted-note" style="padding:12px;">等待实时日志流接入…</div>`;
      termDomSynced = true;
      return;
    }
    const frag = document.createDocumentFragment();
    for (let i = 0; i < LOG_RAW_LINES.length; i++) {
      frag.appendChild(createLogLineButton(LOG_RAW_LINES[i]));
    }
    box.textContent = "";
    box.appendChild(frag);
    termDomSynced = true;

    const termVisible = !$("logsSubTerminal").classList.contains("is-hidden");
    if (termAutoscroll && termVisible) {
      pinTerminalBottomSync(box);
    } else {
      box.scrollTop = Math.min(prevScrollTop, Math.max(0, box.scrollHeight - box.clientHeight));
    }
  };

  async function copyRawLogLine(raw) {
    const sel = window.getSelection ? window.getSelection().toString() : "";
    if (sel && sel.length > 0) return;
    if (!raw) return;
    const ok = await copyTextWithFallback(raw);
    if (ok) showToast("已复制该条日志");
    else showToast("复制失败，请手动选中文本复制。", { type: "error" });
  }

  window.copySingleLog = async function (idx) {
    return copyRawLogLine(LOG_RAW_LINES[idx] || "");
  };

  window.toggleTermPause = function () {
    setTermAutoscroll(!termAutoscroll);
    if (termAutoscroll) scrollTerminalBottom();
  };

  window.clearTerminal = function () {
    LOG_RAW_LINES = [];
    termPendingLines = [];
    termDomSynced = false;
    window.renderTerminal();
  };

  let termRafPending = false;
  function scheduleTerminalRender() {
    if (termRafPending) return;
    termRafPending = true;
    requestAnimationFrame(() => {
      termRafPending = false;
      if (currentTab === "logs" && logsSubMode === "terminal") flushIncrementalTerminalLines();
      else {
        termDomSynced = false;
        termPendingLines = [];
        updateTerminalTelemetry();
      }
    });
  }

  function connectLogSSE() {
    try {
      sseStatus = "connecting";
      updateTerminalTelemetry();
      const es = new EventSource("/stream-logs");
      es.onopen = function () { sseStatus = "open"; updateTerminalTelemetry(); };
      es.onerror = function () { sseStatus = "error"; updateTerminalTelemetry(); };
      es.onmessage = function (e) {
        sseStatus = "open";
        if (!e.data || e.data.includes("keep-alive")) { updateTerminalTelemetry(); return; }
        if (LOG_RAW_LINES.length >= TERM_MAX_LINES) LOG_RAW_LINES.shift();
        LOG_RAW_LINES.push(e.data);
        if (currentTab === "logs" && logsSubMode === "terminal" && termDomSynced) {
          termPendingLines.push(e.data);
        }
        scheduleTerminalRender();
      };
    } catch (e) {
      sseStatus = "error";
      updateTerminalTelemetry();
    }
  }

  /* =====================================================================
     7. NAVIGATION, URL HASH SYNC, APG KEYBOARD TABS & BOOTSTRAP
     ===================================================================== */
  function syncUrlHash() {
    const parts = [currentTab];
    if (currentTab === "channel" && channelSubMode !== "config") parts.push(channelSubMode);
    else if (currentTab === "params" && paramsSubMode !== "model") parts.push(paramsSubMode);
    else if (currentTab === "logs" && logsSubMode !== "terminal") parts.push(logsSubMode);
    const qs = new URLSearchParams();
    if (currentTab === "overview" && currentRange !== "today") qs.set("range", currentRange);
    if (currentTab === "params" && paramsSubMode === "model" && currentScope !== "__global__") qs.set("scope", currentScope);
    const nextHash = "#" + parts.join("/") + (qs.toString() ? "?" + qs.toString() : "");
    if (location.hash !== nextHash) {
      try { history.replaceState(null, "", nextHash); } catch (e) {}
    }
  }

  function applyStateFromHash() {
    const raw = (location.hash || "").replace(/^#/, "");
    if (!raw) return;
    const [pathPart, queryPart] = raw.split("?");
    const segs = (pathPart || "").split("/").filter(Boolean);
    const qs = new URLSearchParams(queryPart || "");
    const targetTab = TAB_TITLES[segs[0]] ? segs[0] : "overview";
    applyTab(targetTab, true);
    if (targetTab === "overview" && qs.get("range")) window.setRange(qs.get("range"), true);
    if (targetTab === "channel" && segs[1]) window.setChannelSub(segs[1], true);
    if (targetTab === "params") {
      if (segs[1]) window.setParamsSub(segs[1], true);
      if (qs.get("scope")) currentScope = qs.get("scope");
    }
    if (targetTab === "logs" && segs[1]) window.setLogsSub(segs[1], true);
  }

  function applyTab(tab, skipUrl) {
    const prevTab = currentTab;
    const dirCls = (TAB_ORDER[tab] || 0) >= (TAB_ORDER[prevTab] || 0) ? "tab-enter-forward" : "tab-enter-backward";
    currentTab = tab;
    document.title = `${TAB_TITLES[tab] || "控制台"} · agentplatform2api`;

    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.remove("active", "tab-enter-forward", "tab-enter-backward", "tab-animate-items");
    });
    const nextPanel = $("panel-" + tab);
    if (nextPanel) {
      nextPanel.classList.add("active");
      if (prevTab !== tab) {
        nextPanel.classList.add(dirCls, "tab-animate-items");
        setTimeout(() => nextPanel.classList.remove("tab-animate-items"), 420);
      }
    }
    document.querySelectorAll("[data-tab]").forEach((b) => {
      const on = b.dataset.tab === tab;
      b.classList.toggle("active", on);
      if (on) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    const mobNav = document.querySelector(".mobile-bottom-nav");
    if (mobNav) {
      mobNav.style.setProperty("--mob-tab-idx", String(TAB_ORDER[tab] || 0));
      const droplet = $("mobNavDroplet");
      if (droplet && prevTab !== tab && (currentTheme === "glass-day" || currentTheme === "glass-night")) {
        droplet.classList.remove("is-morphing");
        void droplet.offsetWidth;
        droplet.classList.add("is-morphing");
        clearTimeout(droplet._lgMorphTimer);
        droplet._lgMorphTimer = setTimeout(() => droplet.classList.remove("is-morphing"), 440);
      }
    }
    refreshDirtyState();
    syncMobileTermLock();
    if (typeof T.setSceneTab === "function") T.setSceneTab(getCurrentSceneKey());
    if (!skipUrl) syncUrlHash();

    if (tab === "overview" && overviewDirty && lastStatsPayload) {
      renderOverview(lastStatsPayload);
      overviewDirty = false;
      if (expandedModelName && !modelDetailCache[modelDetailKey(expandedModelName)]) {
        fetchModelDetail(expandedModelName, { silent: true });
      }
    } else if (tab === "logs") {
      if (logsSubMode === "records") {
        if (recordsDirty || !recordsLoadedOnce) fetchRecords({ reset: true });
      } else {
        window.renderTerminal();
        if (termAutoscroll) scrollTerminalBottom();
      }
    } else if (tab === "channel") {
      loadExpressKeysQuiet();
      loadRuntime();
      if (!$("channelSubTest").classList.contains("is-hidden")) refreshLabInspector();
    }
    window.scrollTo({ top: 0, behavior: "instant" });
    syncAllSegs({ instant: true });
    requestAnimationFrame(() => syncAllSegs({ instant: true }));
  }

  function switchTab(tab) {
    if (tab === currentTab) {
      if (tab === "logs" && logsSubMode === "terminal") {
        setTermAutoscroll(true);
        scrollTerminalBottom();
      } else if (window.scrollY > 8) {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
      return;
    }
    if (currentTab === "params" && countDirtyDiffs() > 0) {
      pendingAction = () => applyTab(tab);
      openDirtyModal();
      return;
    }
    applyTab(tab);
  }

  /* ARIA APG Arrow-Key Support for All [role="tablist"] Groups */
  function initTablistKeyboard() {
    document.querySelectorAll('[role="tablist"]').forEach((list) => {
      list.addEventListener("keydown", (e) => {
        const tabs = Array.from(list.querySelectorAll('[role="tab"]'));
        const idx = tabs.indexOf(document.activeElement);
        if (idx < 0) return;
        let next = -1;
        if (e.key === "ArrowRight") next = (idx + 1) % tabs.length;
        else if (e.key === "ArrowLeft") next = (idx - 1 + tabs.length) % tabs.length;
        else if (e.key === "Home") next = 0;
        else if (e.key === "End") next = tabs.length - 1;
        if (next >= 0) {
          e.preventDefault();
          tabs[next].focus();
          tabs[next].click();
        }
      });
    });
  }

  document.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  window.addEventListener("hashchange", () => {
    if (currentTab === "params" && countDirtyDiffs() > 0) return;
    applyStateFromHash();
  });

  async function copyEndpoint(ev) {
    const btn = (ev && ev.currentTarget instanceof HTMLElement) ? ev.currentTarget : null;
    const url = window.location.origin + "/v1";
    const ok = await copyTextWithFallback(url);
    if (ok) {
      if (btn) flashBtnDone(btn, { label: "已复制" });
      showToast("已复制接口地址：" + url);
    } else {
      showToast("接口地址：" + url);
    }
  }
  if ($("sideCopyBtn")) $("sideCopyBtn").addEventListener("click", copyEndpoint);
  if ($("mobCopyBtn")) $("mobCopyBtn").addEventListener("click", copyEndpoint);

  window.logout = async function () {
    try { await fetch("/api/logout", { method: "POST" }); } catch (e) {}
    location.href = "/";
  };

  /* ── Bootstrap ── */
  syncFxUi();
  syncSfxUi();
  initTablistKeyboard();
  renderThemePickers();
  applyStateFromHash();
  const M_BOOT = getMotion();
  if (M_BOOT && typeof M_BOOT.initSegmentedControls === "function") M_BOOT.initSegmentedControls();
  if (M_BOOT && typeof M_BOOT.initGlassMicroLight === "function") M_BOOT.initGlassMicroLight();
  fetchStats();
  fetchLive();
  loadRuntime();
  loadExpressKeys();
  loadParamsAndCaps();
  connectLogSSE();

  setInterval(() => { if (!document.hidden) fetchStats(); }, 4000);
  setInterval(() => { if (!document.hidden) fetchLive(); }, 1200);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) { fetchLive(); fetchStats(); }
  });
})();
