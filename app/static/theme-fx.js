/* =====================================================================
   agentplatform2api · Shared Theme Registry, Tab/Sub-Tab Reactive Scenic
   Worlds, Ambient FX & Transitions (100% Offline, Zero CDN)
   ===================================================================== */
(function (global) {
  "use strict";

  const THEMES = [
    { id: "sky-day", name: "晴空汽水", short: "晴空", mode: "day", eyecare: false, swatch: "swatch-sky-day", vt: "ripple", themeColor: "#dff3ff", shortDesc: "气泡玻璃", desc: "盛夏晴空玻璃汽水" },
    { id: "paper-day", name: "宣纸茶寮", short: "茶寮", mode: "day", eyecare: true, swatch: "swatch-paper-day", vt: "scroll", themeColor: "#e6dfd0", shortDesc: "茶纸低眩", desc: "宋韵宣纸 · 白天护眼" },
    { id: "pop-day", name: "潮玩波普", short: "波普", mode: "day", eyecare: false, swatch: "swatch-pop-day", vt: "slash", themeColor: "#fff5ce", shortDesc: "印刷撞色", desc: "孔版印刷潮玩海报" },
    { id: "glass-day", name: "冰川琉璃", short: "冰川", mode: "day", eyecare: false, swatch: "swatch-glass-day", vt: "lens", themeColor: "#eef2f7", shortDesc: "银白琉璃", desc: "极简银白光学液态玻璃" },
    { id: "star-night", name: "极夜星图", short: "星图", mode: "night", eyecare: false, swatch: "swatch-star-night", vt: "ripple", themeColor: "#060c18", shortDesc: "精密星盘", desc: "极夜寒空天文星图" },
    { id: "lacquer-night", name: "黑漆绯金", short: "绯金", mode: "night", eyecare: false, swatch: "swatch-lacquer-night", vt: "scroll", themeColor: "#10090c", shortDesc: "大漆嵌金", desc: "中式大漆海棠嵌金" },
    { id: "vinyl-night", name: "午夜黑胶", short: "黑胶", mode: "night", eyecare: true, swatch: "swatch-vinyl-night", vt: "iris", themeColor: "#171411", shortDesc: "低蓝黑胶", desc: "低蓝光黑胶 · 黑夜护眼" },
    { id: "glass-night", name: "曜石流光", short: "曜石", mode: "night", eyecare: false, swatch: "swatch-glass-night", vt: "lens", themeColor: "#0c0e12", shortDesc: "钛银黑曜", desc: "极简石墨钛银液态玻璃" }
  ];

  const LEGACY_MAP = {
    "sakura-day": "paper-day",
    "sky-night": "star-night",
    "sakura-night": "lacquer-night",
    "hud-night": "lacquer-night"
  };

  const SCENE_ALIAS = {
    login: "overview",
    channel: "channel-config",
    params: "params-model",
    logs: "logs-terminal"
  };

  let activeThemeId = "sky-day";
  let activeTabId = "overview";
  let activeCompact = false;

  function normalizeTheme(id) {
    let v = String(id || "");
    if (LEGACY_MAP[v]) v = LEGACY_MAP[v];
    if (THEMES.some((t) => t.id === v)) return v;
    return "sky-day";
  }

  function normalizeSceneKey(key) {
    const raw = String(key || "overview");
    return SCENE_ALIAS[raw] || raw;
  }

  function resolveInitialTheme() {
    let saved = "";
    try { saved = localStorage.getItem("ap2a_theme") || ""; } catch (e) {}
    if (LEGACY_MAP[saved]) saved = LEGACY_MAP[saved];
    if (THEMES.some((t) => t.id === saved)) return saved;
    try {
      const legacy = localStorage.getItem("ap_theme");
      if (legacy === "dark") return "vinyl-night";
      if (global.matchMedia && global.matchMedia("(prefers-color-scheme: dark)").matches) return "star-night";
    } catch (e) {}
    return "sky-day";
  }

  function getThemeMeta(id) {
    const norm = normalizeTheme(id);
    return THEMES.find((t) => t.id === norm) || THEMES[0];
  }

  function syncThemeColorMeta(id) {
    const meta = getThemeMeta(id);
    let tag = document.querySelector('meta[name="theme-color"]');
    if (!tag) {
      tag = document.createElement("meta");
      tag.setAttribute("name", "theme-color");
      document.head.appendChild(tag);
    }
    tag.setAttribute("content", meta.themeColor);
  }

  function isFxPaused() {
    try { return localStorage.getItem("ap2a_fx_paused") === "1"; } catch (e) { return false; }
  }

  function applyFxPaused(paused) {
    const val = Boolean(paused);
    document.documentElement.setAttribute("data-fx-paused", val ? "1" : "0");
    try { localStorage.setItem("ap2a_fx_paused", val ? "1" : "0"); } catch (e) {}
    return val;
  }

  /* =====================================================================
     PER-TAB & SUB-TAB SCENIC HORIZON ILLUSTRATIONS (6 THEMES x 7 VIEWS)
     Hero compositions sit in x = 600..1020 so both 390px mobile and
     1440px desktop viewports frame every motif cleanly without clipping.
     ===================================================================== */
  function buildTabSceneSvg(th, sceneKey) {
    const t = normalizeSceneKey(sceneKey);

    /* ── 1) 晴空汽水: Ramune · Prism · Origami Glider · Ice Cube · Coast Mill · Sonar · Wind Chimes ── */
    if (th === "sky-day") {
      if (t === "channel-config") {
        /* Optical glass prism + rainbow refraction beams */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_skyPrism" x1="0" y1="0" x2="1" y2="0.4">
              <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.34"/>
              <stop offset="48%" stop-color="#2dd4bf" stop-opacity="0.28"/>
              <stop offset="100%" stop-color="#facc15" stop-opacity="0.26"/>
            </linearGradient>
            <linearGradient id="tfx_skyGlass" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.90"/>
              <stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.34"/>
            </linearGradient>
          </defs>
          <polygon points="815,96 1095,18 1095,138 836,112" fill="url(#tfx_skyPrism)"/>
          <line x1="600" y1="128" x2="758" y2="96" stroke="#ffffff" stroke-opacity="0.92" stroke-width="3.2" stroke-linecap="round"/>
          <polygon points="784,24 850,140 718,140" fill="url(#tfx_skyGlass)" stroke="#0077cc" stroke-opacity="0.44" stroke-width="2" stroke-linejoin="round"/>
          <polygon points="784,46 828,126 740,126" stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.4" stroke-linejoin="round"/>
          <circle cx="944" cy="54" r="22" stroke="#0088cc" stroke-opacity="0.30" stroke-width="1.6" stroke-dasharray="4 4"/>
          <path d="M620 176 Q710 148 800 176 T980 170" stroke="#0088cc" stroke-opacity="0.22" stroke-width="2" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Gliding paper airplane catching sea breeze */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(808 58) rotate(-14)">
            <polygon points="104,0 0,40 42,52 104,0" fill="#ffffff" fill-opacity="0.82" stroke="#0284c7" stroke-opacity="0.52" stroke-width="2" stroke-linejoin="round"/>
            <polygon points="104,0 42,52 54,78 72,58" fill="#bae6fd" fill-opacity="0.62" stroke="#0284c7" stroke-opacity="0.46" stroke-width="1.8" stroke-linejoin="round"/>
            <polygon points="104,0 72,58 94,48" fill="#ffffff" fill-opacity="0.72" stroke="#059669" stroke-opacity="0.44" stroke-width="1.8" stroke-linejoin="round"/>
          </g>
          <path d="M610 138 C680 142, 742 114, 796 88" stroke="#0284c7" stroke-opacity="0.34" stroke-width="2" stroke-dasharray="6 5" stroke-linecap="round"/>
          <path d="M640 162 C704 162, 756 138, 804 114" stroke="#10d9a3" stroke-opacity="0.36" stroke-width="1.6" stroke-linecap="round"/>
          <circle cx="944" cy="68" r="24" fill="#ffffff" fill-opacity="0.46" stroke="#38bdf8" stroke-opacity="0.32" stroke-width="1.6"/>
        </svg>`;
      }
      if (t === "params-model") {
        /* Translucent ice cubes + soda measuring-glass calibration ticks */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_iceFace" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.88"/>
              <stop offset="100%" stop-color="#bae6fd" stop-opacity="0.38"/>
            </linearGradient>
          </defs>
          <g transform="translate(722 24) rotate(-12)">
            <rect x="0" y="0" width="66" height="66" rx="14" fill="url(#tfx_iceFace)" stroke="#0088cc" stroke-opacity="0.36" stroke-width="2"/>
            <path d="M12 18 H34 M12 18 V36" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>
          </g>
          <g transform="translate(816 56) rotate(16)">
            <rect x="0" y="0" width="52" height="52" rx="12" fill="url(#tfx_iceFace)" stroke="#0db896" stroke-opacity="0.40" stroke-width="2"/>
            <path d="M10 14 H26" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>
          </g>
          <g transform="translate(652 72) rotate(8)">
            <rect x="0" y="0" width="38" height="38" rx="9" fill="url(#tfx_iceFace)" stroke="#38bdf8" stroke-opacity="0.44" stroke-width="1.6"/>
          </g>
          <g stroke="#0068b8" stroke-opacity="0.30" stroke-width="1.5" stroke-linecap="round">
            <line x1="908" y1="22" x2="908" y2="144"/>
            <line x1="908" y1="34" x2="926" y2="34"/><line x1="908" y1="52" x2="918" y2="52"/>
            <line x1="908" y1="70" x2="930" y2="70"/><line x1="908" y1="88" x2="918" y2="88"/>
            <line x1="908" y1="106" x2="926" y2="106"/><line x1="908" y1="124" x2="918" y2="124"/>
          </g>
        </svg>`;
      }
      if (t === "params-global") {
        /* Coastal cliff wind turbine + dashed island route arc */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(860 66)">
            <line x1="0" y1="4" x2="0" y2="96" stroke="#0284c7" stroke-opacity="0.44" stroke-width="3.2" stroke-linecap="round"/>
            <path d="M-28 96 H28" stroke="#059669" stroke-opacity="0.38" stroke-width="2.4" stroke-linecap="round"/>
            <g stroke="#0284c7" stroke-opacity="0.48" stroke-width="2" fill="#ffffff" fill-opacity="0.72">
              <path d="M0 0 C-6 -20, -4 -42, 0 -52 C5 -42, 6 -20, 0 0 Z"/>
              <path d="M0 0 C18 6, 36 20, 44 28 C34 26, 16 14, 0 0 Z"/>
              <path d="M0 0 C-18 6, -36 20, -44 28 C-34 26, -16 14, 0 0 Z"/>
            </g>
            <circle r="4.5" fill="#0284c7"/>
          </g>
          <path d="M620 124 Q710 68 800 108" stroke="#0db896" stroke-opacity="0.40" stroke-width="1.8" stroke-dasharray="5 5"/>
          <circle cx="620" cy="124" r="6" fill="#ffffff" stroke="#0284c7" stroke-width="1.8"/>
          <circle cx="718" cy="86" r="14" stroke="#38bdf8" stroke-opacity="0.38" stroke-width="1.5" stroke-dasharray="3 3"/>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Sonar concentric tidal rings + clear coast horizon */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <circle cx="816" cy="82" r="56" stroke="#0088cc" stroke-opacity="0.22" stroke-width="1.5" stroke-dasharray="5 6"/>
          <circle cx="816" cy="82" r="36" stroke="#0db896" stroke-opacity="0.32" stroke-width="1.8"/>
          <circle cx="816" cy="82" r="13" fill="#ffffff" fill-opacity="0.82" stroke="#0077cc" stroke-opacity="0.46" stroke-width="1.8"/>
          <path d="M590 118 C654 90, 712 138, 776 110 C840 82, 902 132, 976 102" stroke="#0088cc" stroke-opacity="0.30" stroke-width="2.4" stroke-linecap="round"/>
          <path d="M618 142 C682 118, 742 158, 808 132 C874 106, 934 150, 998 124" stroke="#0db896" stroke-opacity="0.26" stroke-width="2" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Hanging summer glass furin wind chimes & swaying ribbons */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <line x1="628" y1="22" x2="976" y2="12" stroke="#0284c7" stroke-opacity="0.30" stroke-width="2" stroke-linecap="round"/>
          <g transform="translate(724 20)">
            <line x1="0" y1="0" x2="0" y2="18" stroke="#0284c7" stroke-opacity="0.42" stroke-width="1.5"/>
            <path d="M-20 44 A20 22 0 1 1 20 44 Z" fill="#ffffff" fill-opacity="0.68" stroke="#0284c7" stroke-opacity="0.48" stroke-width="1.8"/>
            <path d="M-9 29 A10 10 0 0 1 0 24" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>
            <line x1="0" y1="44" x2="4" y2="66" stroke="#059669" stroke-width="1.3"/>
            <rect x="-4" y="66" width="16" height="42" rx="2" transform="rotate(-7 4 66)" fill="#d8f3ff" stroke="#0284c7" stroke-opacity="0.42" stroke-width="1.4"/>
          </g>
          <g transform="translate(868 15)">
            <line x1="0" y1="0" x2="0" y2="24" stroke="#059669" stroke-opacity="0.42" stroke-width="1.5"/>
            <path d="M-16 46 A16 18 0 1 1 16 46 Z" fill="#d1fae5" fill-opacity="0.65" stroke="#059669" stroke-opacity="0.48" stroke-width="1.8"/>
            <line x1="0" y1="46" x2="3" y2="64" stroke="#0284c7" stroke-width="1.2"/>
            <rect x="-3" y="64" width="13" height="34" rx="2" transform="rotate(-5 3 64)" fill="#ffffff" stroke="#059669" stroke-opacity="0.42" stroke-width="1.4"/>
          </g>
        </svg>`;
      }
      /* overview: Ramune bottle neck + marble + fresh citrus lemon wheel */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="tfx_lemonGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#fef08a" stop-opacity="0.58"/>
            <stop offset="72%" stop-color="#34d399" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
          </radialGradient>
          <radialGradient id="tfx_marbleOrb" cx="32%" cy="28%" r="68%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>
            <stop offset="52%" stop-color="#38bdf8" stop-opacity="0.36"/>
            <stop offset="100%" stop-color="#0068b8" stop-opacity="0.44"/>
          </radialGradient>
        </defs>
        <g transform="translate(744 82)">
          <circle r="52" fill="url(#tfx_lemonGlow)"/>
          <circle r="38" fill="#ffffff" fill-opacity="0.60" stroke="#0db896" stroke-opacity="0.48" stroke-width="2.4"/>
          <circle r="31" stroke="#eab308" stroke-opacity="0.44" stroke-width="1.4" stroke-dasharray="4 3"/>
          <g stroke="#0db896" stroke-opacity="0.36" stroke-width="1.6" stroke-linecap="round">
            <line x1="0" y1="-29" x2="0" y2="29"/><line x1="-29" y1="0" x2="29" y2="0"/>
            <line x1="-20" y1="-20" x2="20" y2="20"/><line x1="20" y1="-20" x2="-20" y2="20"/>
          </g>
          <circle r="5" fill="#ffffff" stroke="#0db896" stroke-opacity="0.5" stroke-width="1.4"/>
        </g>
        <g transform="translate(848 12) rotate(14)">
          <path d="M18 0 H50 V26 C50 38, 62 46, 62 66 V132 H6 V66 C6 46, 18 38, 18 26 Z" fill="#ffffff" fill-opacity="0.48" stroke="#0077cc" stroke-opacity="0.40" stroke-width="2"/>
          <line x1="14" y1="12" x2="54" y2="12" stroke="#0077cc" stroke-opacity="0.34" stroke-width="2"/>
          <circle cx="34" cy="40" r="12" fill="url(#tfx_marbleOrb)" stroke="#0068b8" stroke-opacity="0.46" stroke-width="1.5"/>
          <path d="M29 35 A7 7 0 0 1 38 33" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>
          <line x1="16" y1="70" x2="16" y2="116" stroke="#ffffff" stroke-opacity="0.90" stroke-width="3" stroke-linecap="round"/>
        </g>
        <circle cx="652" cy="52" r="10" fill="#ffffff" fill-opacity="0.74" stroke="#38bdf8" stroke-width="1.5"/>
        <circle cx="672" cy="30" r="5.5" fill="#ffffff" fill-opacity="0.84" stroke="#0db896" stroke-width="1.4"/>
        <path d="M604 160 Q710 128 816 154 T1010 144" stroke="#38bdf8" stroke-opacity="0.28" stroke-width="2" stroke-linecap="round"/>
      </svg>`;
    }

    /* ── 2) 宣纸茶寮 (宋韵文人茶席): 冰裂月洞窗 · 建盏点茶 · 悬针毛笔 · 宋式折扇 · 三折舆图屏 · 竹简松针 · 博古架茶经 ── */
    if (th === "paper-day") {
      if (t === "channel-config") {
        /* Top-down Song Jian-ware dark glaze teacup with tea whisk foam swirls + twin vermilion dispatch seals */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(820 88)">
            <circle r="66" stroke="#1c644e" stroke-opacity="0.24" stroke-width="1.4" stroke-dasharray="4 5"/>
            <circle r="48" fill="#2b211a" fill-opacity="0.16" stroke="#3a2f26" stroke-opacity="0.52" stroke-width="2"/>
            <circle r="38" fill="#ece2cf" fill-opacity="0.65" stroke="#1c644e" stroke-opacity="0.34" stroke-width="1.4"/>
            <path d="M-18 -4 C-6 -20, 14 -14, 20 0 C10 14, -12 14, -18 -4 Z" fill="#1c644e" fill-opacity="0.24"/>
            <path d="M-24 14 Q0 24 24 12" stroke="#1c644e" stroke-opacity="0.38" stroke-width="1.4" stroke-linecap="round"/>
          </g>
          <g transform="translate(658 42) rotate(-7)">
            <rect x="0" y="0" width="40" height="40" rx="3" fill="#b0381a" fill-opacity="0.08" stroke="#b0381a" stroke-opacity="0.52" stroke-width="2"/>
            <rect x="4" y="4" width="32" height="32" rx="1.5" stroke="#b0381a" stroke-opacity="0.28" stroke-width="1"/>
            <path d="M12 12 H28 M20 12 V28 M13 21 H27" stroke="#b0381a" stroke-opacity="0.48" stroke-width="1.6" stroke-linecap="round"/>
          </g>
          <path d="M600 156 Q760 132 980 148" stroke="#82725c" stroke-opacity="0.24" stroke-width="1.4"/>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Calligraphy wolf-hair brush suspended over a three-peak celadon brush rest + flying ink strokes */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(768 18) rotate(28)">
            <rect x="-4" y="0" width="8" height="72" rx="3" fill="#8c6844" fill-opacity="0.42" stroke="#4a3a26" stroke-opacity="0.58" stroke-width="1.5"/>
            <rect x="-5.5" y="70" width="11" height="10" rx="1.5" fill="#d8c7a8" stroke="#4a3a26" stroke-opacity="0.52" stroke-width="1.2"/>
            <path d="M-4.5 80 C-5 94, -2 106, 0 114 C2 106, 5 94, 4.5 80 Z" fill="#241e18" fill-opacity="0.72"/>
          </g>
          <!-- Three-peak celadon porcelain brush rest -->
          <g transform="translate(836 86)">
            <path d="M0 44 C12 44, 18 22, 28 22 C38 22, 42 38, 52 38 C60 38, 66 8, 78 8 C90 8, 96 44, 110 44 Z" fill="#1c644e" fill-opacity="0.18" stroke="#1c644e" stroke-opacity="0.48" stroke-width="1.8" stroke-linejoin="round"/>
          </g>
          <path d="M624 128 C676 114, 718 144, 774 122 C806 108, 826 126, 858 134" stroke="#241e18" stroke-opacity="0.32" stroke-width="2.2" stroke-linecap="round"/>
          <path d="M636 62 Q646 54 656 62 Q666 54 676 62" stroke="#241e18" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "params-model") {
        /* Unfurled Song-dynasty folding fan ribs + woodblock rule lines */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(812 152)">
            <path d="M-112 -46 A122 122 0 0 1 112 -46 L68 -14 A70 70 0 0 0 -68 -14 Z" fill="#1c644e" fill-opacity="0.11" stroke="#1c644e" stroke-opacity="0.42" stroke-width="1.8"/>
            <g stroke="#82725c" stroke-opacity="0.38" stroke-width="1.2">
              <line x1="0" y1="0" x2="-112" y2="-46"/><line x1="0" y1="0" x2="-82" y2="-88"/>
              <line x1="0" y1="0" x2="-42" y2="-114"/><line x1="0" y1="0" x2="0" y2="-122"/>
              <line x1="0" y1="0" x2="42" y2="-114"/><line x1="0" y1="0" x2="82" y2="-88"/>
              <line x1="0" y1="0" x2="112" y2="-46"/>
            </g>
            <circle cx="0" cy="0" r="5" fill="#b0381a" fill-opacity="0.60"/>
            <path d="M-38 -74 Q0 -96 42 -68" stroke="#b0381a" stroke-opacity="0.46" stroke-width="1.6" stroke-linecap="round"/>
          </g>
          <g stroke="#82725c" stroke-opacity="0.26" stroke-width="1.2">
            <line x1="636" y1="22" x2="636" y2="156"/><line x1="642" y1="22" x2="642" y2="156"/>
            <line x1="956" y1="22" x2="956" y2="156"/>
          </g>
        </svg>`;
      }
      if (t === "params-global") {
        /* Three-panel Chinese folding landscape screen + Sinan spoon compass silhouette */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(656 26)" stroke="#7a6448" stroke-opacity="0.44" stroke-width="1.6">
            <polygon points="0,12 58,0 58,108 0,120" fill="#fdfaf3" fill-opacity="0.42"/>
            <polygon points="58,0 120,12 120,120 58,108" fill="#efe4cf" fill-opacity="0.45"/>
            <polygon points="120,12 178,0 178,108 120,120" fill="#fdfaf3" fill-opacity="0.42"/>
            <path d="M8 82 Q30 56 50 74 T112 72 T170 64" stroke="#1c644e" stroke-opacity="0.42" stroke-width="1.5" stroke-linecap="round"/>
            <circle cx="148" cy="36" r="10" fill="#b0381a" fill-opacity="0.18" stroke="none"/>
          </g>
          <g transform="translate(912 88)">
            <rect x="-32" y="-32" width="64" height="64" rx="4" stroke="#82725c" stroke-opacity="0.42" stroke-width="1.5"/>
            <circle r="20" stroke="#1c644e" stroke-opacity="0.42" stroke-width="1.4"/>
            <path d="M-8 -8 Q0 -16 8 -6 L4 12 Q0 16 -4 12 Z" fill="#b0381a" fill-opacity="0.34" stroke="#b0381a" stroke-opacity="0.62" stroke-width="1.2"/>
          </g>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Bound bamboo slips + pine needle spray + inkstone */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(708 20)">
            <rect x="0" y="6" width="14" height="112" rx="2" fill="#1c644e" fill-opacity="0.12" stroke="#1c644e" stroke-opacity="0.38" stroke-width="1.4"/>
            <rect x="20" y="2" width="14" height="120" rx="2" fill="#1c644e" fill-opacity="0.16" stroke="#1c644e" stroke-opacity="0.42" stroke-width="1.4"/>
            <rect x="40" y="6" width="14" height="112" rx="2" fill="#1c644e" fill-opacity="0.12" stroke="#1c644e" stroke-opacity="0.38" stroke-width="1.4"/>
            <rect x="60" y="10" width="14" height="104" rx="2" fill="#b0381a" fill-opacity="0.12" stroke="#b0381a" stroke-opacity="0.38" stroke-width="1.4"/>
            <path d="M-8 34 H82 M-8 90 H82" stroke="#b0381a" stroke-opacity="0.48" stroke-width="1.6"/>
          </g>
          <g transform="translate(816 36)" stroke="#1c644e" stroke-opacity="0.42" stroke-linecap="round">
            <path d="M128 0 C88 22, 46 38, 0 58" stroke-width="2.4"/>
            <path d="M36 44 L16 24 M36 44 L28 18 M36 44 L44 20 M36 44 L12 40" stroke-width="1.4"/>
            <path d="M78 24 L62 6 M78 24 L76 2 M78 24 L92 6 M78 24 L60 22" stroke-width="1.4"/>
          </g>
          <ellipse cx="648" cy="112" rx="32" ry="11" fill="#241e18" fill-opacity="0.10" stroke="#82725c" stroke-opacity="0.34" stroke-width="1.4"/>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Classical Duobao Bogu antique shelf grid + string-bound Tea Classic + Ginkgo leaf bookmark */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(696 22)" stroke="#7a6448" stroke-opacity="0.42" stroke-width="1.6">
            <rect x="0" y="0" width="148" height="114" rx="3" fill="#fdfaf3" fill-opacity="0.30"/>
            <line x1="74" y1="0" x2="74" y2="114"/>
            <line x1="0" y1="54" x2="74" y2="54"/><line x1="74" y1="68" x2="148" y2="68"/>
            <!-- Small tea caddy on shelf -->
            <path d="M24 44 C22 26, 50 26, 48 44 Z" fill="#1c644e" fill-opacity="0.18" stroke="#1c644e"/>
            <!-- Stacked thread-bound books -->
            <rect x="86" y="42" width="50" height="12" rx="1.5" fill="#b0381a" fill-opacity="0.14" stroke="#b0381a"/>
            <rect x="88" y="54" width="46" height="11" rx="1.5" fill="#1c644e" fill-opacity="0.14" stroke="#1c644e"/>
          </g>
          <!-- Ginkgo leaf bookmark -->
          <g transform="translate(894 56) rotate(12)">
            <path d="M22 46 V68" stroke="#9b772e" stroke-opacity="0.52" stroke-width="1.6" stroke-linecap="round"/>
            <path d="M22 46 C4 36, -4 14, 10 4 C16 0, 20 8, 22 14 C24 8, 28 0, 34 4 C48 14, 40 36, 22 46 Z" fill="#d9a441" fill-opacity="0.28" stroke="#9b772e" stroke-opacity="0.55" stroke-width="1.5"/>
          </g>
        </svg>`;
      }
      /* overview: Moon-gate lattice window + Zisha clay teapot + rising steam */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <g transform="translate(838 84)">
          <circle r="70" fill="#1c644e" fill-opacity="0.07" stroke="#82725c" stroke-opacity="0.40" stroke-width="2"/>
          <circle r="62" stroke="#1c644e" stroke-opacity="0.30" stroke-width="1.2"/>
          <g stroke="#82725c" stroke-opacity="0.28" stroke-width="1.2">
            <line x1="-62" y1="0" x2="62" y2="0"/><line x1="0" y1="-62" x2="0" y2="62"/>
            <rect x="-31" y="-31" width="62" height="62"/>
            <line x1="-31" y1="-31" x2="-44" y2="-44"/><line x1="31" y1="-31" x2="44" y2="-44"/>
            <line x1="-31" y1="31" x2="-44" y2="44"/><line x1="31" y1="31" x2="44" y2="44"/>
          </g>
          <circle cx="24" cy="-24" r="14" fill="#b0381a" fill-opacity="0.22"/>
        </g>
        <g transform="translate(676 52)">
          <path d="M18 36 C16 14, 62 14, 60 36 C60 54, 48 62, 39 62 C30 62, 18 54, 18 36 Z" fill="#b0381a" fill-opacity="0.18" stroke="#b0381a" stroke-opacity="0.52" stroke-width="1.8"/>
          <path d="M18 30 C4 26, 2 18, 0 14" stroke="#b0381a" stroke-opacity="0.52" stroke-width="2" stroke-linecap="round"/>
          <path d="M60 26 C74 22, 76 46, 58 46" stroke="#b0381a" stroke-opacity="0.52" stroke-width="2" stroke-linecap="round"/>
          <ellipse cx="39" cy="18" rx="14" ry="4" fill="#fdfaf3" stroke="#b0381a" stroke-opacity="0.52" stroke-width="1.5"/>
          <circle cx="39" cy="12" r="3" fill="#b0381a" fill-opacity="0.58"/>
          <path d="M32 4 C26 -8, 42 -18, 34 -32" stroke="#1c644e" stroke-opacity="0.44" stroke-width="1.6" stroke-linecap="round"/>
          <path d="M46 2 C54 -10, 40 -22, 48 -38" stroke="#82725c" stroke-opacity="0.38" stroke-width="1.4" stroke-linecap="round"/>
        </g>
        <path d="M614 48 Q622 40 630 48 Q638 40 646 48" stroke="#241e18" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`;
    }

    /* ── 3) 潮玩波普: Burst Medallion · Plug+Bubble · Spray Can · Toy Blocks · Pop Globe · Arcade Wave · 35mm Clapperboard ── */
    if (th === "pop-day") {
      if (t === "channel-config") {
        /* Speech bubble + high-voltage bolt + target wheel */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(652 36)">
            <rect x="6" y="6" width="122" height="60" rx="14" fill="#1c192b" fill-opacity="0.16"/>
            <rect x="0" y="0" width="122" height="60" rx="14" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.5"/>
            <polygon points="28,60 18,80 48,60" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.5" stroke-linejoin="round"/>
            <path d="M22 22 H94 M22 38 H68" stroke="#2450e3" stroke-opacity="0.52" stroke-width="4" stroke-linecap="round"/>
          </g>
          <polygon points="824,18 796,76 824,76 804,132 860,62 832,62 854,18" fill="#ffd43b" fill-opacity="0.74" stroke="#1c192b" stroke-opacity="0.50" stroke-width="2.5" stroke-linejoin="round"/>
          <circle cx="916" cy="78" r="24" fill="#0c8f59" fill-opacity="0.28" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.4"/>
          <circle cx="916" cy="78" r="9" fill="#ffd43b" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2"/>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Street spray paint can + comic radial blast burst */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(716 32) rotate(-14)">
            <rect x="6" y="34" width="44" height="72" rx="8" fill="#ff476c" fill-opacity="0.62" stroke="#1c192b" stroke-opacity="0.56" stroke-width="2.5"/>
            <path d="M12 34 L20 18 H36 L44 34 Z" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.56" stroke-width="2.2" stroke-linejoin="round"/>
            <rect x="22" y="6" width="12" height="12" rx="2" fill="#ffd43b" stroke="#1c192b" stroke-opacity="0.56" stroke-width="2"/>
            <rect x="14" y="54" width="28" height="26" rx="4" fill="#ffd43b" stroke="#1c192b" stroke-opacity="0.52" stroke-width="1.8"/>
          </g>
          <g transform="translate(856 64)">
            <polygon points="-24,0 24,-34 10,-6 48,-18 16,14 42,40 2,26 -18,44 -14,14 -38,14" fill="#ffd43b" fill-opacity="0.68" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.2" stroke-linejoin="round"/>
            <circle cx="-4" cy="4" r="6" fill="#2450e3"/>
          </g>
        </svg>`;
      }
      if (t === "params-model") {
        /* Designer toy geometric blocks + pop gear */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(658 32) rotate(-10)">
            <rect x="5" y="5" width="54" height="54" rx="10" fill="#1c192b" fill-opacity="0.18"/>
            <rect x="0" y="0" width="54" height="54" rx="10" fill="#ffd43b" fill-opacity="0.68" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.5"/>
            <circle cx="27" cy="27" r="12" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2"/>
          </g>
          <g transform="translate(752 54) rotate(12)">
            <polygon points="32,0 64,54 0,54" fill="#ff476c" fill-opacity="0.48" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.5" stroke-linejoin="round"/>
          </g>
          <g transform="translate(848 24)">
            <circle cx="42" cy="42" r="34" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.5" stroke-dasharray="10 6"/>
            <circle cx="42" cy="42" r="15" fill="#2450e3" fill-opacity="0.50" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.2"/>
          </g>
        </svg>`;
      }
      if (t === "params-global") {
        /* Neo-Pop meridian globe sticker + orbit arrow ring */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(820 82)">
            <circle cx="4" cy="4" r="46" fill="#1c192b" fill-opacity="0.16"/>
            <circle r="46" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.54" stroke-width="2.6"/>
            <ellipse rx="22" ry="46" stroke="#2450e3" stroke-opacity="0.56" stroke-width="2.2"/>
            <line x1="-46" y1="0" x2="46" y2="0" stroke="#2450e3" stroke-opacity="0.56" stroke-width="2.2"/>
            <path d="M-40 -22 H40 M-40 22 H40" stroke="#0c8f59" stroke-opacity="0.46" stroke-width="2"/>
            <ellipse rx="74" ry="22" transform="rotate(-18)" stroke="#ff476c" stroke-opacity="0.62" stroke-width="2.8" stroke-dasharray="14 8"/>
          </g>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Arcade pulse telemetry wave + pixel bricks */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <polyline points="600,94 654,94 674,44 700,124 726,56 752,94 810,94 834,34 862,128 890,68 914,94 960,94" stroke="#2450e3" stroke-opacity="0.44" stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round"/>
          <polyline points="606,100 660,100 680,50 706,130 732,62 758,100 816,100 840,40 868,134 896,74 920,100 966,100" stroke="#ffd43b" stroke-opacity="0.72" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
          <rect x="896" y="24" width="22" height="22" fill="#ff476c" fill-opacity="0.56" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2"/>
          <rect x="924" y="42" width="16" height="16" fill="#0c8f59" fill-opacity="0.56" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2"/>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Pop clapperboard + 35mm comic filmstrip */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(744 36)">
            <rect x="5" y="22" width="108" height="74" rx="6" fill="#1c192b" fill-opacity="0.16"/>
            <rect x="0" y="18" width="108" height="74" rx="6" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.54" stroke-width="2.4"/>
            <path d="M0 18 L104 0 L108 16 L4 34 Z" fill="#ffd43b" stroke="#1c192b" stroke-opacity="0.54" stroke-width="2.2" stroke-linejoin="round"/>
            <path d="M22 14 L34 26 M52 9 L64 21 M82 4 L94 16" stroke="#1c192b" stroke-width="3.2"/>
            <path d="M18 50 H90 M18 68 H68" stroke="#2450e3" stroke-opacity="0.48" stroke-width="3" stroke-linecap="round"/>
          </g>
        </svg>`;
      }
      /* overview: Comic burst medallion + Pop toy stickers + speed-lines */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <path d="M620 -10 L1110 -10 L1110 74 L680 74 Z" fill="#ffd43b" fill-opacity="0.22"/>
        <g transform="translate(866 78)">
          <polygon points="0,-60 15,-22 54,-36 28,-4 64,20 22,24 28,64 -4,36 -34,66 -32,24 -70,24 -40,-4 -64,-38 -22,-22" fill="#ffd43b" fill-opacity="0.64" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.4" stroke-linejoin="round"/>
          <circle r="21" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.2"/>
          <polygon points="4,-13 -7,2 2,2 -4,14 9,-2 0,-2" fill="#ff476c" stroke="#1c192b" stroke-opacity="0.50" stroke-width="1.4" stroke-linejoin="round"/>
        </g>
        <g transform="translate(692 34) rotate(-14)">
          <rect x="4" y="4" width="42" height="42" rx="8" fill="#1c192b" fill-opacity="0.16"/>
          <rect x="0" y="0" width="42" height="42" rx="8" fill="#0c8f59" fill-opacity="0.40" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.2"/>
        </g>
        <polygon points="770,100 796,144 744,144" transform="rotate(14 770 122)" fill="#2450e3" fill-opacity="0.38" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.2" stroke-linejoin="round"/>
      </svg>`;
    }

    /* ── 4) 极夜星图 (ZERO GOLD): Lunar Phases · Radio Dish · Laser Beacon · Focal Lens · Polar Planisphere · Pulsar · Ephemeris ── */
    if (th === "star-night") {
      if (t === "channel-config") {
        /* Deep-space radio telescope dish + twin orbital relay arcs */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <ellipse cx="810" cy="92" rx="176" ry="42" transform="rotate(-14 810 92)" stroke="#5cc4ff" stroke-opacity="0.36" stroke-width="1.2" stroke-dasharray="4 6"/>
          <ellipse cx="810" cy="92" rx="126" ry="28" transform="rotate(18 810 92)" stroke="#c8dcf4" stroke-opacity="0.32" stroke-width="1"/>
          <g transform="translate(792 62)">
            <path d="M-36 10 A48 48 0 0 0 44 26" stroke="#e2eeff" stroke-opacity="0.74" stroke-width="2.4" stroke-linecap="round"/>
            <line x1="4" y1="18" x2="26" y2="-18" stroke="#5cc4ff" stroke-opacity="0.80" stroke-width="1.6"/>
            <circle cx="26" cy="-18" r="4" fill="#5cc4ff"/>
            <circle cx="26" cy="-18" r="14" stroke="#5cc4ff" stroke-opacity="0.44" stroke-width="1.1"/>
          </g>
          <circle cx="644" cy="114" r="4" fill="#5eead4"/><circle cx="944" cy="54" r="3.5" fill="#e2eeff"/>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Deep-space laser relay beam + hyperbolic gravity-slingshot arc */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <path d="M624 142 C720 68, 810 120, 938 38" stroke="#5cc4ff" stroke-opacity="0.42" stroke-width="1.6" stroke-dasharray="4 4"/>
          <line x1="654" y1="118" x2="904" y2="52" stroke="#5eead4" stroke-opacity="0.58" stroke-width="2" stroke-linecap="round"/>
          <circle cx="654" cy="118" r="10" fill="#091326" stroke="#e2eeff" stroke-width="1.6"/>
          <circle cx="904" cy="52" r="24" stroke="#5cc4ff" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="3 4"/>
          <circle cx="904" cy="52" r="6" fill="#5cc4ff"/>
        </svg>`;
      }
      if (t === "params-model") {
        /* Optical telescope lens focal rings + precision degree vernier caliper */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(822 86)">
            <circle r="72" stroke="#c8dcf4" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="2 6"/>
            <circle r="56" stroke="#5cc4ff" stroke-opacity="0.52" stroke-width="1.5"/>
            <circle r="36" stroke="#5eead4" stroke-opacity="0.40" stroke-width="1.1" stroke-dasharray="8 5"/>
            <circle r="17" stroke="#e2eeff" stroke-opacity="0.60" stroke-width="1.2"/>
            <path d="M-86 0 H-22 M22 0 H86 M0 -86 V-22 M0 22 V86" stroke="#5cc4ff" stroke-opacity="0.40" stroke-width="1"/>
          </g>
          <path d="M626 44 H718 M626 38 V50 M672 40 V48 M718 38 V50" stroke="#c8dcf4" stroke-opacity="0.36" stroke-width="1.1"/>
        </svg>`;
      }
      if (t === "params-global") {
        /* Polar planisphere projection hemisphere */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(812 86)" stroke="#7dd3fc" stroke-opacity="0.36">
            <circle r="72" stroke-width="1.5"/>
            <ellipse rx="72" ry="28" stroke-width="1.1"/>
            <ellipse rx="32" ry="72" stroke-width="1.1"/>
            <line x1="-88" y1="0" x2="88" y2="0" stroke-dasharray="3 4"/>
            <line x1="0" y1="-88" x2="0" y2="88" stroke-dasharray="3 4"/>
            <circle cx="-26" cy="-18" r="3" fill="#5eead4"/><circle cx="34" cy="22" r="3.5" fill="#e2eeff"/>
          </g>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Pulsar radar + glacial spectral pulse peaks */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(822 82)">
            <circle r="68" stroke="#5cc4ff" stroke-opacity="0.24" stroke-width="1" stroke-dasharray="3 6"/>
            <circle r="44" stroke="#5cc4ff" stroke-opacity="0.40" stroke-width="1.2"/>
            <circle r="22" stroke="#e2eeff" stroke-opacity="0.58" stroke-width="1.3"/>
            <line x1="-98" y1="-22" x2="98" y2="22" stroke="#5eead4" stroke-opacity="0.36" stroke-width="1" stroke-dasharray="4 4"/>
            <circle r="5" fill="#e2eeff"/>
          </g>
          <polyline points="590,126 644,126 660,104 674,132 690,86 706,126 766,126 784,112 798,126 936,126" stroke="#5cc4ff" stroke-opacity="0.48" stroke-width="1.5" stroke-linejoin="round"/>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Precession dual orbital ellipses + classical astrolabe degree ring */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(806 84)">
            <circle r="62" stroke="#c8dcf4" stroke-opacity="0.38" stroke-width="1.4" stroke-dasharray="2 5"/>
            <ellipse rx="84" ry="26" transform="rotate(-24)" stroke="#5cc4ff" stroke-opacity="0.52" stroke-width="1.4"/>
            <ellipse rx="84" ry="26" transform="rotate(24)" stroke="#38bdf8" stroke-opacity="0.46" stroke-width="1.4"/>
            <circle r="10" fill="#091326" stroke="#e2eeff" stroke-width="1.6"/>
          </g>
        </svg>`;
      }
      /* overview: 5 lunar phases along an orbital arc */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <path d="M598 122 Q782 32 974 112" stroke="#c8dcf4" stroke-opacity="0.30" stroke-width="1.2" stroke-dasharray="3 6"/>
        <g stroke="#c8dcf4" stroke-opacity="0.68" stroke-width="1.3">
          <circle cx="642" cy="104" r="10" fill="#091326"/>
          <path d="M642 94 A10 10 0 0 1 642 114 A6 10 0 0 0 642 94 Z" fill="#5cc4ff" fill-opacity="0.74" stroke="none"/>
          <circle cx="712" cy="80" r="12" fill="#091326"/>
          <path d="M712 68 A12 12 0 0 1 712 92 Z" fill="#c8dcf4" fill-opacity="0.80" stroke="none"/>
          <circle cx="786" cy="70" r="24" fill="#5cc4ff" fill-opacity="0.16" stroke="none"/>
          <circle cx="786" cy="70" r="15" fill="#e2eeff" fill-opacity="0.90" stroke="#5cc4ff" stroke-width="1.5"/>
          <circle cx="860" cy="80" r="12" fill="#091326"/>
          <path d="M860 68 A12 12 0 0 0 860 92 Z" fill="#c8dcf4" fill-opacity="0.80" stroke="none"/>
          <circle cx="928" cy="100" r="10" fill="#091326"/>
          <path d="M928 90 A10 10 0 0 0 928 110 A6 10 0 0 1 928 90 Z" fill="#5eead4" fill-opacity="0.74" stroke="none"/>
        </g>
      </svg>`;
    }

    /* ── 5) 黑漆绯金 (纯正中式大漆·描金·螺钿国风 — 零日式元素): 宝相花华盖 · 双鹤玉璧 · 朱雀长翎 · 螺钿铜镜 · 八角藻井 · 八角宫灯 · 雕漆锦匣 ── */
    if (th === "lacquer-night") {
      if (t === "channel-config") {
        /* Twin gilded interlocking jade-disc Bi + soaring Chinese white/gold cranes */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(822 84)">
            <circle cx="-32" cy="0" r="44" stroke="#d4af70" stroke-opacity="0.50" stroke-width="1.6"/>
            <circle cx="-32" cy="0" r="34" stroke="#e25a70" stroke-opacity="0.34" stroke-width="1"/>
            <circle cx="32" cy="0" r="44" stroke="#d4af70" stroke-opacity="0.50" stroke-width="1.6"/>
            <circle cx="32" cy="0" r="34" stroke="#e25a70" stroke-opacity="0.34" stroke-width="1"/>
            <path d="M0 -28 L12 0 L0 28 L-12 0 Z" fill="#e25a70" fill-opacity="0.30" stroke="#f2d59b" stroke-opacity="0.76" stroke-width="1.4"/>
          </g>
          <path d="M622 86 C644 60, 672 56, 694 74 C714 52, 742 54, 760 72" stroke="#d4af70" stroke-opacity="0.58" stroke-width="2" stroke-linecap="round"/>
          <path d="M636 94 C654 74, 678 72, 694 84" stroke="#e25a70" stroke-opacity="0.48" stroke-width="1.5" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Vermilion Bird (朱雀) sweeping tail feathers + gilded auspicious cloud stream */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(650 38)">
            <path d="M0 90 C76 74, 152 26, 256 14" stroke="#f2d59b" stroke-opacity="0.62" stroke-width="2" stroke-linecap="round"/>
            <path d="M24 104 C98 92, 168 50, 266 44" stroke="#e25a70" stroke-opacity="0.54" stroke-width="1.8" stroke-linecap="round"/>
            <path d="M52 114 C122 108, 192 78, 254 78" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.5" stroke-linecap="round"/>
            <circle cx="256" cy="14" r="7" fill="#e25a70" fill-opacity="0.36" stroke="#f2d59b" stroke-width="1.4"/>
            <circle cx="266" cy="44" r="6" fill="#d4af70" fill-opacity="0.30" stroke="#e25a70" stroke-width="1.3"/>
            <circle cx="254" cy="78" r="5" fill="#9be7f2" fill-opacity="0.28" stroke="#d4af70" stroke-width="1.2"/>
          </g>
        </svg>`;
      }
      if (t === "params-model") {
        /* Eight-lobed Linghua bronze mirror frame inlaid with mother-of-pearl + Chanzhilian vine */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(822 86)">
            <circle r="64" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.6"/>
            <circle r="52" stroke="#e25a70" stroke-opacity="0.36" stroke-width="1.2" stroke-dasharray="6 4"/>
            <path d="M0 -46 L12 -14 L46 0 L12 14 L0 46 L-12 14 L-46 0 L-12 -14 Z" fill="#e25a70" fill-opacity="0.18" stroke="#f2d59b" stroke-opacity="0.68" stroke-width="1.5"/>
            <circle r="10" fill="#140c0f" stroke="#d4af70" stroke-opacity="0.80" stroke-width="1.5"/>
          </g>
          <path d="M612 72 C652 44, 694 98, 736 66 C752 54, 762 60, 756 72" stroke="#d4af70" stroke-opacity="0.42" stroke-width="1.6" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "params-global") {
        /* Chinese imperial palace octagonal Caisson Ceiling (藻井斗拱) gilded geometry */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(812 86)">
            <polygon points="-28,-66 28,-66 66,-28 66,28 28,66 -28,66 -66,28 -66,-28" fill="#d4af70" fill-opacity="0.08" stroke="#d4af70" stroke-opacity="0.54" stroke-width="1.6"/>
            <rect x="-42" y="-42" width="84" height="84" stroke="#e25a70" stroke-opacity="0.42" stroke-width="1.4"/>
            <rect x="-42" y="-42" width="84" height="84" transform="rotate(45)" stroke="#f2d59b" stroke-opacity="0.46" stroke-width="1.4"/>
            <circle r="18" fill="#180d12" stroke="#d4af70" stroke-opacity="0.72" stroke-width="1.6"/>
            <circle r="6" fill="#e25a70" stroke="#f2d59b" stroke-width="1.2"/>
          </g>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Twin suspended octagonal Chinese palace lanterns + Ruyi cloud bands */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(720 12)">
            <line x1="0" y1="0" x2="0" y2="20" stroke="#d4af70" stroke-opacity="0.62" stroke-width="1.5"/>
            <polygon points="-16,20 16,20 26,38 22,82 -22,82 -26,38" fill="#e25a70" fill-opacity="0.24" stroke="#d4af70" stroke-opacity="0.68" stroke-width="1.6"/>
            <line x1="-10" y1="20" x2="-12" y2="82" stroke="#f2d59b" stroke-opacity="0.42" stroke-width="1"/>
            <line x1="10" y1="20" x2="12" y2="82" stroke="#f2d59b" stroke-opacity="0.42" stroke-width="1"/>
            <circle cx="0" cy="52" r="8" fill="#f2d59b" fill-opacity="0.35"/>
            <path d="M0 82 V118 M-5 84 L-7 110 M5 84 L7 110" stroke="#e25a70" stroke-opacity="0.65" stroke-width="1.5" stroke-linecap="round"/>
          </g>
          <g transform="translate(868 18)">
            <line x1="0" y1="0" x2="0" y2="18" stroke="#d4af70" stroke-opacity="0.52" stroke-width="1.4"/>
            <polygon points="-12,18 12,18 20,34 16,66 -16,66 -20,34" fill="#d4af70" fill-opacity="0.16" stroke="#e25a70" stroke-opacity="0.60" stroke-width="1.5"/>
            <path d="M0 66 V94" stroke="#f2d59b" stroke-opacity="0.60" stroke-width="1.5" stroke-linecap="round"/>
          </g>
          <path d="M610 132 C652 112, 704 114, 742 130 C782 110, 842 114, 892 130" stroke="#d4af70" stroke-opacity="0.44" stroke-width="1.6" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Carved cinnabar lacquer book-box (剔红锦匣) + Ruyi cloud clasp */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(734 38)">
            <rect x="0" y="0" width="156" height="92" rx="6" fill="#2c1219" fill-opacity="0.72" stroke="#d4af70" stroke-opacity="0.64" stroke-width="1.8"/>
            <rect x="7" y="7" width="142" height="78" rx="4" stroke="#e25a70" stroke-opacity="0.44" stroke-width="1.2"/>
            <line x1="0" y1="34" x2="156" y2="34" stroke="#d4af70" stroke-opacity="0.54" stroke-width="1.4"/>
            <path d="M62 24 C66 14, 90 14, 94 24 L86 48 H70 Z" fill="#d4af70" fill-opacity="0.28" stroke="#f2d59b" stroke-opacity="0.76" stroke-width="1.5"/>
            <circle cx="78" cy="36" r="4" fill="#e25a70"/>
          </g>
        </svg>`;
      }
      /* overview: Imperial gilded 8-petal Baoxianghua lotus canopy + Chinese Ruyi auspicious cloud */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="tfx_baoxiang" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#e25a70" stop-opacity="0.34"/>
            <stop offset="65%" stop-color="#d4af70" stop-opacity="0.16"/>
            <stop offset="100%" stop-color="#140c0f" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <g transform="translate(838 82)">
          <circle r="76" fill="url(#tfx_baoxiang)"/>
          <circle r="66" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.4" stroke-dasharray="5 5"/>
          <path d="M0 -56 Q16 -24 56 0 Q16 24 0 56 Q-16 24 -56 0 Q-16 -24 0 -56 Z" fill="#e25a70" fill-opacity="0.20" stroke="#f2d59b" stroke-opacity="0.68" stroke-width="1.5"/>
          <path d="M-40 -40 Q0 -14 40 -40 Q14 0 40 40 Q0 14 -40 40 Q-14 0 -40 -40 Z" stroke="#d4af70" stroke-opacity="0.56" stroke-width="1.3"/>
          <circle r="14" fill="#180d12" stroke="#f2d59b" stroke-opacity="0.80" stroke-width="1.5"/>
          <circle r="5" fill="#e25a70"/>
        </g>
        <!-- Chinese Ruyi Auspicious Cloud -->
        <path d="M604 88 C628 62, 668 62, 688 82 C704 66, 734 72, 742 90 C724 104, 684 102, 650 96" stroke="#d4af70" stroke-opacity="0.52" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M622 108 C652 94, 690 98, 720 112" stroke="#e25a70" stroke-opacity="0.48" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="944" cy="44" r="3" fill="#9be7f2" fill-opacity="0.58"/>
      </svg>`;
    }

    /* ── 6) 午夜黑胶 (复古胆机酒廊): Reel-to-Reel · Twin VU Meters · Ribbon Mic · Brass Dial · SW/FM Radio Scale · Vacuum Tubes · Vinyl Rack ── */
    if (th === "vinyl-night") {
      if (t === "channel-config") {
        /* Dual stereo analog VU meters */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(708 122)">
            <rect x="-78" y="-82" width="156" height="90" rx="4" fill="#171410" fill-opacity="0.76" stroke="#e5a738" stroke-opacity="0.46" stroke-width="1.5"/>
            <path d="M-58 -16 A62 62 0 0 1 24 -66" stroke="#e5a738" stroke-opacity="0.66" stroke-width="2.2"/>
            <path d="M24 -66 A62 62 0 0 1 58 -16" stroke="#ea775d" stroke-opacity="0.80" stroke-width="2.6"/>
            <line x1="0" y1="2" x2="34" y2="-58" stroke="#f5c463" stroke-width="2" stroke-linecap="round"/>
            <circle cx="0" cy="2" r="4.5" fill="#e5a738"/>
          </g>
          <g transform="translate(888 122)">
            <rect x="-78" y="-82" width="156" height="90" rx="4" fill="#171410" fill-opacity="0.76" stroke="#e5a738" stroke-opacity="0.46" stroke-width="1.5"/>
            <path d="M-58 -16 A62 62 0 0 1 24 -66" stroke="#56c2a5" stroke-opacity="0.66" stroke-width="2.2"/>
            <path d="M24 -66 A62 62 0 0 1 58 -16" stroke="#ea775d" stroke-opacity="0.80" stroke-width="2.6"/>
            <line x1="0" y1="2" x2="16" y2="-62" stroke="#f5c463" stroke-width="2" stroke-linecap="round"/>
            <circle cx="0" cy="2" r="4.5" fill="#e5a738"/>
          </g>
        </svg>`;
      }
      if (t === "channel-test") {
        /* Vintage studio ribbon condenser mic + pop shield + acoustic wave envelope */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(804 34)">
            <rect x="-20" y="0" width="40" height="62" rx="20" fill="#1b1713" fill-opacity="0.80" stroke="#e5a738" stroke-opacity="0.68" stroke-width="1.8"/>
            <path d="M-18 22 H18 M-18 32 H18 M-18 42 H18" stroke="#e5a738" stroke-opacity="0.38" stroke-width="1.2"/>
            <path d="M-28 54 A28 24 0 0 0 28 54" stroke="#56c2a5" stroke-opacity="0.64" stroke-width="1.8"/>
            <line x1="0" y1="78" x2="0" y2="108" stroke="#e5a738" stroke-opacity="0.64" stroke-width="2.4"/>
            <ellipse cx="0" cy="108" rx="22" ry="5" fill="#241913" stroke="#e5a738" stroke-opacity="0.54"/>
          </g>
          <path d="M620 82 C652 54, 684 110, 718 82 C734 68, 748 82, 760 82" stroke="#56c2a5" stroke-opacity="0.48" stroke-width="2" stroke-linecap="round"/>
          <path d="M852 82 C880 58, 908 106, 942 82" stroke="#e5a738" stroke-opacity="0.48" stroke-width="2" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "params-model") {
        /* Machined Hi-Fi rotary preamp dial + gain ladder */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(822 86)">
            <circle r="66" stroke="#e5a738" stroke-opacity="0.36" stroke-width="1.4" stroke-dasharray="2 7"/>
            <path d="M-46 46 A66 66 0 1 1 46 46" stroke="#e5a738" stroke-opacity="0.56" stroke-width="2" stroke-linecap="round"/>
            <circle r="38" fill="#181512" stroke="#e5a738" stroke-opacity="0.66" stroke-width="2"/>
            <line x1="0" y1="0" x2="22" y2="-22" stroke="#f5c463" stroke-width="2.6" stroke-linecap="round"/>
            <circle cx="0" cy="0" r="5" fill="#e5a738"/>
          </g>
          <g stroke="#56c2a5" stroke-opacity="0.44" stroke-width="2" stroke-linecap="round">
            <line x1="634" y1="54" x2="710" y2="54"/><line x1="634" y1="78" x2="694" y2="78"/>
            <line x1="634" y1="102" x2="720" y2="102"/><line x1="634" y1="126" x2="680" y2="126"/>
          </g>
        </svg>`;
      }
      if (t === "params-global") {
        /* Vintage SW / FM illuminated glass tuner dial scale with amber needle */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(652 44)">
            <rect x="0" y="0" width="276" height="72" rx="6" fill="#171410" fill-opacity="0.78" stroke="#e5a738" stroke-opacity="0.52" stroke-width="1.6"/>
            <line x1="18" y1="26" x2="258" y2="26" stroke="#56c2a5" stroke-opacity="0.58" stroke-width="1.4"/>
            <line x1="18" y1="48" x2="258" y2="48" stroke="#e5a738" stroke-opacity="0.58" stroke-width="1.4"/>
            <path d="M36 20 V32 M78 18 V34 M120 20 V32 M162 18 V34 M204 20 V32 M242 18 V34" stroke="#f5c463" stroke-opacity="0.52" stroke-width="1.2"/>
            <line x1="176" y1="8" x2="176" y2="64" stroke="#ea775d" stroke-width="2.4" stroke-linecap="round"/>
          </g>
        </svg>`;
      }
      if (t === "logs-terminal") {
        /* Glowing twin vacuum tubes + stereo Lissajous oscilloscope loop */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tfx_tubeAmber" cx="50%" cy="52%" r="50%">
              <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.56"/>
              <stop offset="60%" stop-color="#ea775d" stop-opacity="0.22"/>
              <stop offset="100%" stop-color="#0f0d0b" stop-opacity="0"/>
            </radialGradient>
          </defs>
          <g transform="translate(692 22)">
            <circle cx="22" cy="60" r="42" fill="url(#tfx_tubeAmber)"/>
            <path d="M8 98 V32 A14 14 0 0 1 36 32 V98 Z" fill="#181512" fill-opacity="0.66" stroke="#e5a738" stroke-opacity="0.60" stroke-width="1.6"/>
            <rect x="4" y="98" width="36" height="13" rx="2" fill="#2a241d" stroke="#e5a738" stroke-opacity="0.56" stroke-width="1.4"/>
            <path d="M16 86 V44 L22 36 L28 44 V86" stroke="#f5c463" stroke-width="1.8" stroke-linecap="round"/>
            <circle cx="22" cy="52" r="4" fill="#ea775d"/>
          </g>
          <g transform="translate(758 22)">
            <circle cx="22" cy="60" r="42" fill="url(#tfx_tubeAmber)"/>
            <path d="M8 98 V32 A14 14 0 0 1 36 32 V98 Z" fill="#181512" fill-opacity="0.66" stroke="#e5a738" stroke-opacity="0.60" stroke-width="1.6"/>
            <rect x="4" y="98" width="36" height="13" rx="2" fill="#2a241d" stroke="#e5a738" stroke-opacity="0.56" stroke-width="1.4"/>
            <path d="M16 86 V44 L22 36 L28 44 V86" stroke="#f5c463" stroke-width="1.8" stroke-linecap="round"/>
            <circle cx="22" cy="52" r="4" fill="#ea775d"/>
          </g>
          <g transform="translate(894 82)">
            <circle r="46" stroke="#56c2a5" stroke-opacity="0.28" stroke-width="1.2"/>
            <path d="M-36 0 C-36 -34, 36 34, 36 0 C36 -34, -36 34, -36 0 Z" stroke="#56c2a5" stroke-opacity="0.70" stroke-width="1.8"/>
          </g>
        </svg>`;
      }
      if (t === "logs-records") {
        /* Wooden vinyl crate sleeves row + eighth-note jazz motifs */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(692 36)">
            <rect x="0" y="24" width="126" height="62" rx="4" fill="#1c1611" fill-opacity="0.74" stroke="#e5a738" stroke-opacity="0.54" stroke-width="1.6"/>
            <line x1="18" y1="24" x2="18" y2="86" stroke="#e5a738" stroke-opacity="0.34"/>
            <line x1="36" y1="24" x2="36" y2="86" stroke="#ea775d" stroke-opacity="0.44"/>
            <line x1="54" y1="24" x2="54" y2="86" stroke="#e5a738" stroke-opacity="0.34"/>
            <line x1="72" y1="24" x2="72" y2="86" stroke="#56c2a5" stroke-opacity="0.44"/>
            <circle cx="96" cy="24" r="22" fill="#181410" stroke="#e5a738" stroke-opacity="0.62" stroke-width="1.4"/>
            <circle cx="96" cy="24" r="6" fill="#e5a738" fill-opacity="0.46"/>
          </g>
          <path d="M876 92 V42 L914 34 V82" stroke="#f5c463" stroke-opacity="0.68" stroke-width="2" stroke-linecap="round"/>
          <circle cx="870" cy="92" r="7" fill="#e5a738" fill-opacity="0.68"/>
          <circle cx="908" cy="82" r="7" fill="#56c2a5" fill-opacity="0.68"/>
        </svg>`;
      }
      /* overview: Retro reel-to-reel tape deck + warm glow + dB rail */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="tfx_vinylGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#e5a738" stop-opacity="0.36"/>
            <stop offset="65%" stop-color="#ea775d" stop-opacity="0.14"/>
            <stop offset="100%" stop-color="#0f0d0b" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <circle cx="904" cy="54" r="142" fill="url(#tfx_vinylGlow)"/>
        <g transform="translate(656 34)" stroke="#e5a738" stroke-opacity="0.48" stroke-width="1.5">
          <rect x="0" y="0" width="152" height="82" rx="5" fill="#171411" fill-opacity="0.58"/>
          <circle cx="44" cy="41" r="21"/><circle cx="44" cy="41" r="8" stroke-dasharray="3 3"/>
          <circle cx="108" cy="41" r="21"/><circle cx="108" cy="41" r="8" stroke-dasharray="3 3"/>
          <line x1="44" y1="62" x2="108" y2="62" stroke="#56c2a5" stroke-opacity="0.66" stroke-width="1.8"/>
        </g>
        <g stroke="#e5a738" stroke-opacity="0.32" stroke-width="1.2">
          <line x1="594" y1="142" x2="860" y2="142"/>
          <line x1="614" y1="136" x2="614" y2="148"/><line x1="674" y1="138" x2="674" y2="146"/>
          <line x1="734" y1="136" x2="734" y2="148"/><line x1="794" y1="138" x2="794" y2="146"/>
        </g>
      </svg>`;
    }

    /* ── 7) 冰川琉璃 (Day Minimalist Optical Crystal): subtle platinum-silver optical caustic arcs & cut-quartz facets ── */
    if (th === "glass-day") {
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="tfx_gdArc" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.88"/>
            <stop offset="55%" stop-color="#b8cce0" stop-opacity="0.36"/>
            <stop offset="100%" stop-color="#89a8c4" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <path d="M620 168 Q810 18 1060 92" stroke="url(#tfx_gdArc)" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M680 188 Q852 56 1084 128" stroke="#ffffff" stroke-opacity="0.72" stroke-width="1.1" stroke-linecap="round"/>
        <polygon points="866,28 928,62 904,126 836,96" fill="#ffffff" fill-opacity="0.22" stroke="#ffffff" stroke-opacity="0.78" stroke-width="1.1"/>
        <line x1="866" y1="28" x2="904" y2="126" stroke="#8aa6c2" stroke-opacity="0.26" stroke-width="0.9"/>
      </svg>`;
    }

    /* ── 8) 曜石流光 (Night Minimalist Graphite-Obsidian): subtle brushed titanium caustic ribbon & dark crystal facet ── */
    if (th === "glass-night") {
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="tfx_gnArc" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e2e8f0" stop-opacity="0.52"/>
            <stop offset="55%" stop-color="#94a3b8" stop-opacity="0.20"/>
            <stop offset="100%" stop-color="#475569" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <path d="M624 166 Q816 20 1064 94" stroke="url(#tfx_gnArc)" stroke-width="1.6" stroke-linecap="round"/>
        <path d="M688 188 Q858 58 1086 130" stroke="#e2e8f0" stroke-opacity="0.24" stroke-width="1" stroke-linecap="round"/>
        <polygon points="874,26 934,68 896,130 838,88" fill="#cbd5e1" fill-opacity="0.06" stroke="#e2e8f0" stroke-opacity="0.32" stroke-width="1"/>
        <line x1="874" y1="26" x2="896" y2="130" stroke="#94a3b8" stroke-opacity="0.20" stroke-width="0.85"/>
      </svg>`;
    }

    return "";
  }

  /* =====================================================================
     FULL-STAGE BASE WORLDS (Visible Center + Flanks on Both 390px Mobile & Desktop)
     ===================================================================== */
  function buildBaseWorldHtml(th) {
    if (th === "sky-day") {
      return `
        <div class="fx-sunbeam"></div>
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tfx_skyGlow1" cx="0.72" cy="0.32" r="0.45"><stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/></radialGradient>
            <radialGradient id="tfx_skyGlow2" cx="0.26" cy="0.68" r="0.46"><stop offset="0%" stop-color="#10d9a3" stop-opacity="0.22"/><stop offset="100%" stop-color="#10d9a3" stop-opacity="0"/></radialGradient>
          </defs>
          <rect width="800" height="900" fill="url(#tfx_skyGlow1)"/>
          <rect width="800" height="900" fill="url(#tfx_skyGlow2)"/>
          <!-- Sea breeze ribbons across the visible mobile & desktop stage -->
          <path d="M40 360 Q260 296 420 356 T760 342" stroke="#0284c7" stroke-opacity="0.18" stroke-width="2.2" stroke-linecap="round"/>
          <path d="M60 525 Q280 468 460 522 T780 500" stroke="#10d9a3" stroke-opacity="0.20" stroke-width="2" stroke-linecap="round"/>
          <!-- Coastal headland & distant lighthouse silhouette near lower horizon -->
          <g transform="translate(504 620)">
            <path d="M-80 62 Q-10 38 66 56 L96 68 H-80 Z" fill="#0284c7" fill-opacity="0.14"/>
            <polygon points="8,44 16,-4 28,-4 36,44" fill="#ffffff" fill-opacity="0.68" stroke="#0284c7" stroke-opacity="0.34" stroke-width="1.6"/>
            <rect x="13" y="12" width="18" height="10" fill="#fb7185" fill-opacity="0.48"/>
            <rect x="15" y="-12" width="14" height="8" rx="2" fill="#38bdf8" fill-opacity="0.52"/>
            <polygon points="29,-10 78,-26 78,4 29,-6" fill="#fef08a" fill-opacity="0.26"/>
          </g>
        </svg>
        <svg class="fx-bg-svg fx-clouds" viewBox="0 0 1200 280" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_skyCloudHi" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.94"/>
              <stop offset="65%" stop-color="#d8f3ff" stop-opacity="0.64"/>
              <stop offset="100%" stop-color="#bae6fd" stop-opacity="0.22"/>
            </linearGradient>
            <linearGradient id="tfx_skyCloudMid" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.78"/>
              <stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.34"/>
            </linearGradient>
          </defs>
          <path d="M0 280V170C52 142 104 148 144 172C188 112 272 104 334 154C372 102 452 90 516 144C572 114 638 118 686 160C744 102 842 94 912 146C962 102 1054 96 1122 146C1156 126 1182 132 1200 144V280H0Z" fill="url(#tfx_skyCloudHi)"/>
          <path d="M0 280V208C86 178 168 184 238 214C318 158 432 156 516 204C602 164 714 166 798 208C892 158 1008 160 1100 200C1142 182 1178 186 1200 198V280H0Z" fill="url(#tfx_skyCloudMid)"/>
        </svg>`;
    }

    if (th === "paper-day") {
      return `
        <div class="fx-seal" aria-hidden="true"><span>茶</span><span>寮</span></div>
        <div class="fx-paper-frame" aria-hidden="true"></div>
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_pHill1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2f6f57" stop-opacity="0.19"/><stop offset="100%" stop-color="#2f6f57" stop-opacity="0.02"/></linearGradient>
            <linearGradient id="tfx_pHill2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7c6346" stop-opacity="0.16"/><stop offset="100%" stop-color="#7c6346" stop-opacity="0.02"/></linearGradient>
          </defs>
          <circle cx="520" cy="250" r="56" fill="#b5382e" fill-opacity="0.12"/>
          <path d="M-30 430 Q180 318 390 388 T760 342 L830 375 V660 H-30 Z" fill="url(#tfx_pHill1)"/>
          <path d="M-30 578 Q240 488 440 546 T830 508 V900 H-30 Z" fill="url(#tfx_pHill2)"/>
          <!-- Light bamboo silhouette framing upper-left & mid-right visible zone -->
          <path d="M224 900 C236 740, 250 610, 276 470" stroke="#2f6f57" stroke-opacity="0.20" stroke-width="2.6" stroke-linecap="round"/>
          <path d="M254 584 c-20-12-46-12-60 4 18 10 42 8 60-4z" fill="#2f6f57" fill-opacity="0.18"/>
          <path d="M566 900 C554 750, 538 625, 514 490" stroke="#2f6f57" stroke-opacity="0.18" stroke-width="2.4" stroke-linecap="round"/>
          <path d="M538 612 c20-12 46-8 58 8 -20 8-42 4-58-8z" fill="#2f6f57" fill-opacity="0.16"/>
        </svg>
        <svg class="fx-bg-svg fx-mountains" viewBox="0 0 1200 280" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_inkFar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#685a4a" stop-opacity="0.24"/>
              <stop offset="100%" stop-color="#ede2cf" stop-opacity="0.02"/>
            </linearGradient>
            <linearGradient id="tfx_inkMid" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#1c644e" stop-opacity="0.26"/>
              <stop offset="100%" stop-color="#ede2cf" stop-opacity="0.04"/>
            </linearGradient>
          </defs>
          <path d="M0 280V154 C120 92 220 56 340 124 C460 192 580 82 730 120 C870 156 970 72 1090 114 C1140 132 1176 138 1200 148 V280Z" fill="url(#tfx_inkFar)"/>
          <path d="M0 198 Q280 172 560 190 T1200 176 V222 Q900 236 600 216 T0 230 Z" fill="rgba(250,245,235,0.58)"/>
          <path d="M0 280V188 C160 124 290 118 430 178 C580 238 730 130 890 164 C1020 192 1120 154 1200 178 V280Z" fill="url(#tfx_inkMid)"/>
          <!-- Lone river skiff (一叶孤舟) positioned cleanly in visible centerband (x = 500..650) -->
          <g transform="translate(528 214)">
            <path d="M-26 6 Q0 14 34 4 L26 11 Q0 17 -18 11 Z" fill="#4a3a26" fill-opacity="0.54"/>
            <line x1="2" y1="7" x2="2" y2="-16" stroke="#4a3a26" stroke-opacity="0.46" stroke-width="1.3"/>
            <path d="M2 -15 Q16 -6 14 4 L2 4 Z" fill="#b0381a" fill-opacity="0.32" stroke="#4a3a26" stroke-opacity="0.36" stroke-width="1"/>
            <path d="M-32 16 Q0 20 38 15" stroke="#1c644e" stroke-opacity="0.34" stroke-width="1.2" stroke-linecap="round"/>
          </g>
        </svg>`;
    }

    if (th === "pop-day") {
      return `
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <polygon points="-40,260 840,140 840,255 -40,375" fill="#ffe135" fill-opacity="0.22"/>
          <polygon points="-40,540 840,435 840,510 -40,615" fill="#1d4ed8" fill-opacity="0.11"/>
          <polygon points="-40,705 840,615 840,676 -40,766" fill="#ff476c" fill-opacity="0.13"/>
          <circle cx="242" cy="436" r="52" fill="#ff476c" fill-opacity="0.14" stroke="#141414" stroke-opacity="0.20" stroke-width="2.8"/>
          <circle cx="562" cy="596" r="64" fill="#ffe135" fill-opacity="0.28" stroke="#141414" stroke-opacity="0.20" stroke-width="2.8"/>
          <path d="M224 720 L262 688 L300 720 L338 688 L376 720" stroke="#1d4ed8" stroke-opacity="0.28" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <svg class="fx-bg-svg fx-pop-art" viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <g stroke="rgba(28,25,43,0.28)" stroke-width="1.8">
            <path d="M22 36 H46 M34 24 V48"/><circle cx="34" cy="36" r="6"/>
            <path d="M1154 764 H1178 M1166 752 V776"/><circle cx="1166" cy="764" r="6"/>
          </g>
          <path d="M-20 718 L48 676 L112 718 L176 676 L240 718 L304 676 L368 718" stroke="rgba(36,80,227,0.32)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M840 742 L895 706 L950 742 L1005 706 L1060 742 L1115 706 L1170 742" stroke="rgba(255,71,108,0.34)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>`;
    }

    if (th === "star-night") {
      return `
        <div class="fx-nebula-band"></div>
        <div class="fx-aurora-veil"></div>
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tfx_stMid1" cx="0.72" cy="0.32" r="0.48"><stop offset="0%" stop-color="#56ccf2" stop-opacity="0.24"/><stop offset="100%" stop-color="#56ccf2" stop-opacity="0"/></radialGradient>
            <radialGradient id="tfx_stMid2" cx="0.24" cy="0.72" r="0.48"><stop offset="0%" stop-color="#38bdf8" stop-opacity="0.18"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/></radialGradient>
          </defs>
          <rect width="800" height="900" fill="url(#tfx_stMid1)"/>
          <rect width="800" height="900" fill="url(#tfx_stMid2)"/>
          <circle cx="400" cy="450" r="245" stroke="#56ccf2" stroke-opacity="0.18" stroke-width="1.2" stroke-dasharray="3 7"/>
          <ellipse cx="400" cy="450" rx="340" ry="145" transform="rotate(-22 400 450)" stroke="#94b8e6" stroke-opacity="0.18" stroke-width="1.1"/>
          <!-- Big Dipper (北斗七星) ladle constellation centered within visible band -->
          <g stroke="#7dd3fc" stroke-opacity="0.42" stroke-width="1.3">
            <polyline points="236,610 296,574 358,566 416,536 426,472 518,452 536,512 416,536" stroke-dasharray="3 4"/>
            <circle cx="236" cy="610" r="3.4" fill="#e2eeff"/><circle cx="296" cy="574" r="3" fill="#56ccf2"/>
            <circle cx="358" cy="566" r="3.4" fill="#e2eeff"/><circle cx="416" cy="536" r="3" fill="#5eead4"/>
            <circle cx="426" cy="472" r="3.6" fill="#e2eeff"/><circle cx="518" cy="452" r="4" fill="#56ccf2"/>
            <circle cx="536" cy="512" r="3" fill="#7dd3fc"/>
          </g>
        </svg>
        <svg class="fx-bg-svg fx-celestial-grid" viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <g stroke="#c8dcf4" stroke-opacity="0.11" stroke-width="1">
            <circle cx="600" cy="400" r="260" stroke-dasharray="3 7"/>
            <circle cx="600" cy="400" r="440" stroke-dasharray="2 8"/>
            <line x1="0" y1="400" x2="1200" y2="400" stroke-dasharray="2 10"/>
            <line x1="600" y1="0" x2="600" y2="800" stroke-dasharray="2 10"/>
          </g>
        </svg>
        <svg class="fx-bg-svg fx-astrolabe" viewBox="0 0 360 360" fill="none" aria-hidden="true">
          <circle cx="180" cy="180" r="168" stroke="#c8dcf4" stroke-width="1.15" stroke-dasharray="2 7"/>
          <circle cx="180" cy="180" r="130" stroke="#5cc4ff" stroke-width="1.25" stroke-opacity="0.88"/>
          <circle cx="180" cy="180" r="92" stroke="#c8dcf4" stroke-width="1" stroke-dasharray="1.5 5"/>
          <ellipse cx="180" cy="180" rx="156" ry="60" transform="rotate(-26 180 180)" stroke="#c8dcf4" stroke-width="0.95" stroke-opacity="0.68"/>
          <ellipse cx="180" cy="180" rx="130" ry="44" transform="rotate(34 180 180)" stroke="#5cc4ff" stroke-width="0.9" stroke-opacity="0.58" stroke-dasharray="4 4"/>
          <line x1="180" y1="8" x2="180" y2="352" stroke="#c8dcf4" stroke-width="0.7" stroke-opacity="0.54"/>
          <line x1="8" y1="180" x2="352" y2="180" stroke="#5cc4ff" stroke-width="0.7" stroke-opacity="0.54"/>
        </svg>`;
    }

    if (th === "lacquer-night") {
      /* 100% Chinese 大漆描金·螺钿国风: 如意流云 + 中式海水江崖 + 细螺钿星点 (ZERO Japanese patterns) */
      return `
        <div class="fx-lacquer-sheen"></div>
        <div class="fx-lacquer-seal" aria-hidden="true"><span>绯</span><span>金</span></div>
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tfx_lqMid1" cx="0.74" cy="0.30" r="0.48"><stop offset="0%" stop-color="#d85d87" stop-opacity="0.30"/><stop offset="100%" stop-color="#d85d87" stop-opacity="0"/></radialGradient>
            <radialGradient id="tfx_lqMid2" cx="0.24" cy="0.72" r="0.48"><stop offset="0%" stop-color="#d4af70" stop-opacity="0.24"/><stop offset="100%" stop-color="#d4af70" stop-opacity="0"/></radialGradient>
          </defs>
          <rect width="800" height="900" fill="url(#tfx_lqMid1)"/>
          <rect width="800" height="900" fill="url(#tfx_lqMid2)"/>
          <!-- Sweeping Chinese Ruyi Auspicious Cloud Scrolls -->
          <g stroke-linecap="round">
            <path d="M168 388 C236 338, 304 342, 342 376 C374 346, 424 352, 444 384 C478 352, 540 356, 586 388" stroke="#d4af70" stroke-opacity="0.30" stroke-width="1.8"/>
            <path d="M196 410 C258 378, 326 392, 386 408 C448 386, 514 394, 570 412" stroke="#d85d87" stroke-opacity="0.28" stroke-width="1.4"/>
            <path d="M210 596 C268 556, 336 562, 378 592 C416 564, 476 568, 526 594" stroke="#d4af70" stroke-opacity="0.28" stroke-width="1.6"/>
          </g>
          <!-- Mother-of-pearl (螺钿) & gold-leaf dust highlights -->
          <circle cx="248" cy="322" r="3" fill="#f2d59b" fill-opacity="0.64"/>
          <circle cx="526" cy="496" r="3.4" fill="#9be7f2" fill-opacity="0.32"/>
          <circle cx="318" cy="642" r="2.6" fill="#d85d87" fill-opacity="0.62"/>
          <circle cx="492" cy="292" r="2.8" fill="#f2d59b" fill-opacity="0.60"/>
        </svg>
        <!-- Bottom-Right Traditional Chinese 海水江崖 (Standing Cliff Rocks & Curled Lishui Wave Pillars) -->
        <svg class="fx-bg-svg fx-jiangya" viewBox="0 0 680 300" preserveAspectRatio="xMaxYMax slice" fill="none" aria-hidden="true">
          <!-- Standing angular imperial Jiangya cliff rocks -->
          <polygon points="444,296 472,188 504,296" fill="#d4af70" fill-opacity="0.10" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.5" stroke-linejoin="round"/>
          <polygon points="484,296 516,138 548,296" fill="#d85d87" fill-opacity="0.14" stroke="#f2d59b" stroke-opacity="0.58" stroke-width="1.7" stroke-linejoin="round"/>
          <polygon points="526,296 556,176 586,296" fill="#d4af70" fill-opacity="0.10" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.5" stroke-linejoin="round"/>
          <!-- Diagonal Lishui vertical water stripes flanking the rock pillar -->
          <g stroke="#d4af70" stroke-opacity="0.28" stroke-width="1.3">
            <line x1="340" y1="296" x2="452" y2="220"/><line x1="376" y1="296" x2="462" y2="238"/>
            <line x1="656" y1="296" x2="564" y2="220"/><line x1="624" y1="296" x2="554" y2="238"/>
          </g>
          <!-- Curled surging gold & crimson wave crests -->
          <path d="M292 268 Q340 220 392 248 T468 256" stroke="#e25a70" stroke-opacity="0.50" stroke-width="1.6" stroke-linecap="round"/>
          <path d="M558 252 Q610 222 664 256" stroke="#d4af70" stroke-opacity="0.52" stroke-width="1.6" stroke-linecap="round"/>
          <path d="M320 286 Q378 248 432 278" stroke="#f2d59b" stroke-opacity="0.44" stroke-width="1.4" stroke-linecap="round"/>
        </svg>`;
    }

    if (th === "vinyl-night") {
      return `
        <div class="fx-vinyl-disc"></div>
        <svg class="fx-bg-svg fx-world-mid" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tfx_vnMid1" cx="0.74" cy="0.34" r="0.50"><stop offset="0%" stop-color="#e5a738" stop-opacity="0.26"/><stop offset="100%" stop-color="#e5a738" stop-opacity="0"/></radialGradient>
            <radialGradient id="tfx_vnMid2" cx="0.22" cy="0.72" r="0.46"><stop offset="0%" stop-color="#ee7d3b" stop-opacity="0.20"/><stop offset="100%" stop-color="#ee7d3b" stop-opacity="0"/></radialGradient>
          </defs>
          <rect width="800" height="900" fill="url(#tfx_vnMid1)"/>
          <rect width="800" height="900" fill="url(#tfx_vnMid2)"/>
          <!-- 5-line flowing musical staff across mid/lower studio canvas -->
          <g stroke="#e5a738" stroke-opacity="0.16" stroke-width="1.1">
            <path d="M100 590 Q310 538 520 584 T780 568"/><path d="M100 600 Q310 548 520 594 T780 578"/>
            <path d="M100 610 Q310 558 520 604 T780 588"/><path d="M100 620 Q310 568 520 614 T780 598"/>
            <path d="M100 630 Q310 578 520 624 T780 608"/>
          </g>
          <circle cx="546" cy="480" r="140" stroke="#e5a738" stroke-opacity="0.16" stroke-width="1.4"/>
          <circle cx="546" cy="480" r="96" stroke="#56c2a5" stroke-opacity="0.16" stroke-width="1.2" stroke-dasharray="4 6"/>
        </svg>
        <svg class="fx-bg-svg fx-vinyl-arm" viewBox="0 0 160 160" fill="none" aria-hidden="true">
          <circle cx="128" cy="24" r="16" fill="#181512" stroke="rgba(229,167,56,0.68)" stroke-width="1.8"/>
          <circle cx="128" cy="24" r="7" fill="rgba(229,167,56,0.44)" stroke="rgba(245,202,118,0.82)" stroke-width="1.2"/>
          <path d="M124 34 C112 66, 98 84, 72 108 L56 122" stroke="rgba(245,202,118,0.78)" stroke-width="3.4" stroke-linecap="round"/>
          <rect x="40" y="118" width="22" height="10" rx="2" transform="rotate(-38 40 118)" fill="#29231c" stroke="rgba(229,167,56,0.82)" stroke-width="1.5"/>
          <circle cx="44" cy="130" r="2.8" fill="#ea775d"/>
        </svg>
        <svg class="fx-bg-svg fx-vinyl-wave" viewBox="0 0 1200 210" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <path d="M0 132 Q120 64 240 126 T480 112 T720 130 T960 88 T1200 124" stroke="rgba(229,167,56,0.34)" stroke-width="2"/>
          <path d="M0 156 Q150 96 300 146 T600 132 T900 152 T1200 138" stroke="rgba(86,194,165,0.28)" stroke-width="1.6"/>
        </svg>`;
    }

    if (th === "glass-day") {
      /* Sculpted Silver-Alabaster & Cool Platinum-Frost Silk Waves (Neutral optical crystal — clearly distinct from sky-day cyan) */
      return `
        <svg class="fx-bg-svg fx-caustic-canvas" viewBox="0 0 900 1200" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_gdW1" x1="0" y1="0" x2="1" y2="0.8">
              <stop offset="0%" stop-color="#8faac6" stop-opacity="0.44"/>
              <stop offset="48%" stop-color="#c4d6e8" stop-opacity="0.48"/>
              <stop offset="100%" stop-color="#ffffff" stop-opacity="0.86"/>
            </linearGradient>
            <linearGradient id="tfx_gdW2" x1="1" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#7696b6" stop-opacity="0.34"/>
              <stop offset="52%" stop-color="#b4cde2" stop-opacity="0.36"/>
              <stop offset="100%" stop-color="#eef3f9" stop-opacity="0.18"/>
            </linearGradient>
            <linearGradient id="tfx_gdW3" x1="0" y1="1" x2="1" y2="0">
              <stop offset="0%" stop-color="#96b4cf" stop-opacity="0.38"/>
              <stop offset="55%" stop-color="#c8d8ea" stop-opacity="0.44"/>
              <stop offset="100%" stop-color="#ffffff" stop-opacity="0.90"/>
            </linearGradient>
            <linearGradient id="tfx_gdCrest" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
              <stop offset="46%" stop-color="#ffffff" stop-opacity="0.96"/>
              <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
            </linearGradient>
          </defs>
          <g class="fx-caustic-drift">
            <path d="M-130 250 C120 75, 440 315, 990 55 L990 340 C520 510, 190 275, -130 455 Z" fill="url(#tfx_gdW1)"/>
            <path d="M-90 605 C220 410, 560 725, 990 420 L990 645 C580 905, 240 600, -90 790 Z" fill="url(#tfx_gdW2)"/>
            <path d="M-110 955 C205 790, 545 1045, 990 820 L990 1200 L-110 1200 Z" fill="url(#tfx_gdW3)"/>
            <path d="M-60 288 C175 120, 480 335, 960 110" stroke="url(#tfx_gdCrest)" stroke-width="11" stroke-linecap="round"/>
            <path d="M-40 642 C250 455, 580 740, 960 462" stroke="url(#tfx_gdCrest)" stroke-width="9" stroke-linecap="round" opacity="0.86"/>
            <path d="M-40 986 C225 842, 560 1052, 960 862" stroke="url(#tfx_gdCrest)" stroke-width="8" stroke-linecap="round" opacity="0.90"/>
          </g>
        </svg>`;
    }

    if (th === "glass-night") {
      /* Sculpted Smoked Graphite-Obsidian & Brushed Titanium-Silver Liquid Silk Waves (Neutral monochrome titanium — zero navy tint) */
      return `
        <svg class="fx-bg-svg fx-caustic-canvas" viewBox="0 0 900 1200" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="tfx_gnW1" x1="0" y1="0" x2="1" y2="0.8">
              <stop offset="0%" stop-color="#525b6a" stop-opacity="0.42"/>
              <stop offset="48%" stop-color="#9aa4b4" stop-opacity="0.34"/>
              <stop offset="100%" stop-color="#e5ebf3" stop-opacity="0.18"/>
            </linearGradient>
            <linearGradient id="tfx_gnW2" x1="1" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#758091" stop-opacity="0.34"/>
              <stop offset="52%" stop-color="#333944" stop-opacity="0.38"/>
              <stop offset="100%" stop-color="#101318" stop-opacity="0.10"/>
            </linearGradient>
            <linearGradient id="tfx_gnW3" x1="0" y1="1" x2="1" y2="0">
              <stop offset="0%" stop-color="#39414e" stop-opacity="0.44"/>
              <stop offset="52%" stop-color="#8b95a6" stop-opacity="0.30"/>
              <stop offset="100%" stop-color="#dde4ee" stop-opacity="0.22"/>
            </linearGradient>
            <linearGradient id="tfx_gnCrest" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
              <stop offset="44%" stop-color="#d5dde8" stop-opacity="0.22"/>
              <stop offset="68%" stop-color="#f8fafc" stop-opacity="0.32"/>
              <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
            </linearGradient>
          </defs>
          <g class="fx-caustic-drift">
            <path d="M-130 270 C130 85, 445 325, 990 68 L990 335 C520 520, 190 288, -130 468 Z" fill="url(#tfx_gnW1)"/>
            <path d="M-90 618 C220 428, 560 738, 990 428 L990 652 C580 912, 240 608, -90 798 Z" fill="url(#tfx_gnW2)"/>
            <path d="M-110 958 C210 790, 550 1050, 990 828 L990 1200 L-110 1200 Z" fill="url(#tfx_gnW3)"/>
            <path d="M-50 296 C180 132, 480 338, 960 118" stroke="url(#tfx_gnCrest)" stroke-width="3.4" stroke-linecap="round" opacity="0.82"/>
            <path d="M-40 648 C250 468, 580 744, 960 472" stroke="url(#tfx_gnCrest)" stroke-width="2.8" stroke-linecap="round" opacity="0.58"/>
            <path d="M-40 994 C230 848, 560 1058, 960 868" stroke="url(#tfx_gnCrest)" stroke-width="3" stroke-linecap="round" opacity="0.62"/>
          </g>
        </svg>`;
    }

    return "";
  }

  function buildForegroundHtml(th, compact) {
    if (th === "sky-day") {
      return compact
        ? `<span class="fx-bubble" style="--bx:12%;--bs:22px;--bd:11s;--bdelay:-2s;--bdrift:14px"></span>
           <span class="fx-bubble" style="--bx:74%;--bs:19px;--bd:12s;--bdelay:-3.8s;--bdrift:16px"></span>`
        : `<span class="fx-bubble" style="--bx:18%;--bs:22px;--bd:11.5s;--bdelay:-1.5s;--bdrift:14px"></span>
           <span class="fx-bubble" style="--bx:58%;--bs:18px;--bd:12.4s;--bdelay:-8.2s;--bdrift:12px"></span>
           <span class="fx-bubble" style="--bx:88%;--bs:24px;--bd:10.6s;--bdelay:-3.1s;--bdrift:-14px"></span>`;
    }
    if (th === "paper-day") {
      return compact
        ? `<span class="fx-leaf" style="--lx:24%;--ls:16px;--ld:15s;--ldelay:-3s"></span>
           <span class="fx-leaf" style="--lx:80%;--ls:14px;--ld:17s;--ldelay:-9s"></span>`
        : `<span class="fx-leaf" style="--lx:26%;--ls:16px;--ld:15s;--ldelay:-2s"></span>
           <span class="fx-leaf" style="--lx:62%;--ls:14px;--ld:18s;--ldelay:-8s"></span>
           <span class="fx-leaf" style="--lx:88%;--ls:15px;--ld:16s;--ldelay:-12s"></span>`;
    }
    if (th === "lacquer-night") {
      return compact
        ? `<span class="fx-gold-fleck" style="--gx:18%;--gs:6px;--gd:16s;--gdelay:-2s"></span>
           <span class="fx-gold-fleck" style="--gx:72%;--gs:5.5px;--gd:18s;--gdelay:-8s"></span>`
        : `<span class="fx-gold-fleck" style="--gx:24%;--gs:6px;--gd:16s;--gdelay:-2s"></span>
           <span class="fx-gold-fleck" style="--gx:58%;--gs:5.5px;--gd:17s;--gdelay:-6s"></span>
           <span class="fx-gold-fleck" style="--gx:86%;--gs:6.5px;--gd:15s;--gdelay:-11s"></span>`;
    }
    if (th === "star-night") {
      return compact
        ? `<span class="fx-meteor" style="--my:14%;--mx:-8%;--md:7.5s;--mdelay:0.6s"></span>
           <span class="fx-star" style="--sx:14%;--sy:18%;--ss:12px;--sd:3.2s;--sdelay:-1s">✦</span>
           <span class="fx-star fx-star-alt" style="--sx:84%;--sy:22%;--ss:11px;--sd:4.0s;--sdelay:-2.4s">✦</span>`
        : `<span class="fx-meteor" style="--my:10%;--mx:-6%;--md:7.4s;--mdelay:0.6s"></span>
           <span class="fx-meteor" style="--my:26%;--mx:-12%;--md:10.6s;--mdelay:4.4s"></span>
           <span class="fx-star" style="--sx:24%;--sy:15%;--ss:12px;--sd:3.2s;--sdelay:-0.8s">✦</span>
           <span class="fx-star fx-star-alt" style="--sx:88%;--sy:14%;--ss:11px;--sd:3.8s;--sdelay:-2.1s">✦</span>
           <span class="fx-star" style="--sx:93%;--sy:48%;--ss:13px;--sd:4.2s;--sdelay:-1.4s">✦</span>`;
    }
    return "";
  }

  function renderThemeFx(id, opts) {
    const bg = document.getElementById("themeFxBg");
    const fg = document.getElementById("themeFx");
    if (!bg || !fg) return;
    const th = normalizeTheme(id);
    const compact = Boolean(opts && opts.compact);
    const tab = normalizeSceneKey((opts && opts.tab) ? opts.tab : (compact ? "overview" : activeTabId));

    activeThemeId = th;
    activeCompact = compact;
    activeTabId = tab;

    bg.innerHTML = `
      ${buildBaseWorldHtml(th)}
      <div class="fx-scene-stage" id="fxSceneStage" data-scene-tab="${tab}">${buildTabSceneSvg(th, tab)}</div>
    `;
    fg.innerHTML = buildForegroundHtml(th, compact);
  }

  /* Smoothly swaps ONLY the tab/sub-tab reactive horizon scene (zero flicker on base/ambient) */
  function setSceneTab(tab) {
    const nextTab = normalizeSceneKey(tab);
    if (nextTab === activeTabId && document.getElementById("fxSceneStage")) return;
    activeTabId = nextTab;
    const stage = document.getElementById("fxSceneStage");
    if (!stage) {
      renderThemeFx(activeThemeId, { compact: activeCompact, tab: nextTab });
      return;
    }
    stage.setAttribute("data-scene-tab", nextTab);
    stage.classList.remove("is-entering");
    stage.innerHTML = buildTabSceneSvg(activeThemeId, nextTab);
    void stage.offsetWidth;
    stage.classList.add("is-entering");
  }

  /* ── Theme-Switch Ceremonial Micro-Burst (Only on Theme Change, Not Routine Clicks) ── */
  let burstHost = null;
  function spawnThemeSwitchBurst(x, y, themeId) {
    if (document.documentElement.getAttribute("data-fx-paused") === "1") return;
    if (global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (typeof x !== "number" || typeof y !== "number" || (!x && !y)) return;
    if (!burstHost) {
      burstHost = document.createElement("div");
      burstHost.className = "fx-burst-host";
      burstHost.setAttribute("aria-hidden", "true");
      document.body.appendChild(burstHost);
    }
    const th = normalizeTheme(themeId);
    const count = 6;
    for (let i = 0; i < count; i++) {
      const el = document.createElement("span");
      const angle = ((Math.PI * 2) / count) * i + (Math.random() * 0.45 - 0.22);
      const dist = 20 + Math.random() * 22;
      const dx = Math.cos(angle) * dist;
      const dy = Math.sin(angle) * dist - 5;
      if (th === "sky-day") {
        el.className = "fx-burst-p dot-p fx-burst-sky" + (i % 2 ? " alt" : "");
        el.style.setProperty("--bs", (5 + Math.random() * 4).toFixed(1) + "px");
      } else if (th === "star-night") {
        el.className = "fx-burst-p fx-burst-star" + (i % 2 ? " alt" : "");
        el.textContent = "✦";
        el.style.setProperty("--bs", (9 + Math.random() * 4).toFixed(1) + "px");
      } else if (th === "paper-day") {
        el.className = "fx-burst-p leaf-p fx-burst-paper" + (i % 2 ? " alt" : "");
        el.style.setProperty("--bs", (8 + Math.random() * 4).toFixed(1) + "px");
      } else if (th === "lacquer-night") {
        el.className = "fx-burst-p fleck-p fx-burst-lacquer" + (i % 2 ? " alt" : "");
        el.style.setProperty("--bs", (6 + Math.random() * 3.5).toFixed(1) + "px");
      } else if (th === "pop-day") {
        el.className = "fx-burst-p fx-burst-pop" + (i % 3 === 1 ? " alt" : (i % 3 === 2 ? " alt2" : ""));
        el.textContent = i % 2 ? "★" : "✦";
        el.style.setProperty("--bs", (10 + Math.random() * 4).toFixed(1) + "px");
      } else if (th === "glass-day" || th === "glass-night") {
        el.className = "fx-burst-p dot-p " + (th === "glass-day" ? "fx-burst-glass-day" : "fx-burst-glass-night") + (i % 2 ? " alt" : "");
        el.style.setProperty("--bs", (6 + Math.random() * 4).toFixed(1) + "px");
      } else {
        el.className = "fx-burst-p dot-p fx-burst-vinyl" + (i % 2 ? " alt" : "");
        el.style.setProperty("--bs", (5 + Math.random() * 3).toFixed(1) + "px");
      }
      el.style.setProperty("--bx0", x.toFixed(1) + "px");
      el.style.setProperty("--by0", y.toFixed(1) + "px");
      el.style.setProperty("--bdx", dx.toFixed(1) + "px");
      el.style.setProperty("--bdy", dy.toFixed(1) + "px");
      el.style.setProperty("--brot", Math.round((Math.random() - 0.5) * 160) + "deg");
      burstHost.appendChild(el);
      setTimeout(() => el.remove(), 480);
    }
  }

  function suppressTransitionsBriefly() {
    const root = document.documentElement;
    root.classList.add("theme-vt-active");
    void root.offsetHeight;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        root.classList.remove("theme-vt-active");
      });
    });
  }

  let activeVT = null;
  function transitionTheme(nextId, ev, applyFn) {
    const id = normalizeTheme(nextId);
    const meta = getThemeMeta(id);
    const reduceMotion = (global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches)
      || document.documentElement.getAttribute("data-fx-paused") === "1";

    let x = global.innerWidth / 2;
    let y = global.innerHeight / 2;
    if (ev && typeof ev.clientX === "number" && (ev.clientX || ev.clientY)) {
      x = ev.clientX;
      y = ev.clientY;
    } else if (ev && ev.currentTarget && ev.currentTarget.getBoundingClientRect) {
      const rect = ev.currentTarget.getBoundingClientRect();
      x = rect.left + rect.width / 2;
      y = rect.top + rect.height / 2;
    }

    const runApply = () => {
      document.documentElement.setAttribute("data-theme", id);
      try { localStorage.setItem("ap2a_theme", id); } catch (e) {}
      syncThemeColorMeta(id);
      if (typeof applyFn === "function") applyFn(id);
    };

    if (document.startViewTransition && !reduceMotion) {
      const endRadius = Math.hypot(Math.max(x, global.innerWidth - x), Math.max(y, global.innerHeight - y));
      const root = document.documentElement;
      if (activeVT) {
        try { activeVT.skipTransition(); } catch (e) {}
        activeVT = null;
      }
      root.style.setProperty("--vt-x", x + "px");
      root.style.setProperty("--vt-y", y + "px");
      root.style.setProperty("--vt-r", endRadius + "px");
      root.setAttribute("data-vt-style", meta.vt || "ripple");
      root.classList.add("theme-vt-active");
      try {
        const vt = document.startViewTransition(runApply);
        activeVT = vt;
        vt.finished.finally(() => {
          if (activeVT === vt) activeVT = null;
          root.classList.remove("theme-vt-active");
          root.removeAttribute("data-vt-style");
          spawnThemeSwitchBurst(x, y, id);
        }).catch(() => {});
        return;
      } catch (e) {
        root.classList.remove("theme-vt-active");
        root.removeAttribute("data-vt-style");
      }
    }

    suppressTransitionsBriefly();
    runApply();
    spawnThemeSwitchBurst(x, y, id);
  }

  /* ── Stitch v2 Art-Directed Animated Hero Stage Banners (Pure Offline SVG + CSS Motion) ── */
  function buildHeroStageSvg(th, tabKey) {
    const theme = normalizeTheme(th);
    if (theme === "sky-day") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="hs_sky_b1" cx="35%" cy="30%" r="70%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.92"/>
            <stop offset="55%" stop-color="#7dd3fc" stop-opacity="0.28"/>
            <stop offset="100%" stop-color="#0284c7" stop-opacity="0.10"/>
          </radialGradient>
        </defs>
        <path d="M260 148 Q380 108 500 132 T640 116 V160 H260 Z" fill="#0ea5e9" fill-opacity="0.06"/>
        <g class="hero-bubble hero-bubble-a">
          <circle cx="566" cy="66" r="34" fill="url(#hs_sky_b1)" stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.6"/>
          <path d="M544 50 C550 38, 566 36, 576 42" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.9"/>
        </g>
        <g class="hero-bubble hero-bubble-b">
          <circle cx="496" cy="108" r="20" fill="url(#hs_sky_b1)" stroke="#ffffff" stroke-opacity="0.82" stroke-width="1.4"/>
          <circle cx="490" cy="100" r="3.2" fill="#ffffff" opacity="0.92"/>
        </g>
        <g class="hero-bubble hero-bubble-c">
          <circle cx="536" cy="126" r="11" fill="url(#hs_sky_b1)" stroke="#ffffff" stroke-opacity="0.78" stroke-width="1.2"/>
          <circle cx="606" cy="112" r="14" fill="url(#hs_sky_b1)" stroke="#10b981" stroke-opacity="0.30" stroke-width="1.2"/>
        </g>
      </svg>`;
    }
    if (theme === "paper-day") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <g class="hero-mist">
          <path d="M320 142 Q395 86 468 118 T602 92 L640 118 V160 H320 Z" fill="#2a6652" fill-opacity="0.07"/>
          <path d="M372 152 Q458 106 534 128 T640 104 V160 H372 Z" fill="#7c6d58" fill-opacity="0.08"/>
        </g>
        <!-- Graceful single Song-dynasty sparse ink bamboo branch along upper-right margin -->
        <g stroke="#2a6652" stroke-linecap="round">
          <path d="M618 148 Q588 94 558 18" stroke-opacity="0.34" stroke-width="2.1"/>
          <path d="M582 78 Q554 62 536 42" stroke-opacity="0.28" stroke-width="1.4"/>
          <path d="M536 42 C522 39, 512 46, 504 54 C518 52, 528 49, 536 42 Z" fill="#2a6652" fill-opacity="0.22" stroke="none"/>
          <path d="M546 52 C532 58, 524 68, 518 76 C530 70, 539 62, 546 52 Z" fill="#2a6652" fill-opacity="0.18" stroke="none"/>
          <path d="M598 106 Q618 90 632 76" stroke-opacity="0.24" stroke-width="1.3"/>
        </g>
      </svg>`;
    }
    if (theme === "pop-day") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <defs>
          <pattern id="hs_pop_dots" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(24)">
            <circle cx="4" cy="4" r="2.2" fill="#2450e3" fill-opacity="0.22"/>
            <circle cx="10" cy="10" r="1.4" fill="#ff476c" fill-opacity="0.22"/>
          </pattern>
        </defs>
        <polygon points="440,0 640,0 640,160 388,160" fill="url(#hs_pop_dots)"/>
        <path d="M388 160 L440 0" stroke="#1a1726" stroke-width="2" stroke-dasharray="6 5" opacity="0.35"/>
        <rect x="526" y="20" width="90" height="24" rx="4" transform="rotate(-4 571 32)" fill="#ffd43b" stroke="#1a1726" stroke-width="2"/>
        <text x="571" y="36" text-anchor="middle" font-family="monospace" font-size="11" font-weight="800" fill="#1a1726">${tabKey === "channel" ? "通道 · 池" : tabKey === "params" ? "参数 · 域" : tabKey === "logs" ? "终端 · 流" : "概览 · 脉"}</text>
      </svg>`;
    }
    if (theme === "star-night") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <circle cx="545" cy="96" r="108" stroke="#94b8e6" stroke-opacity="0.16" stroke-width="1" stroke-dasharray="3 6"/>
        <ellipse cx="520" cy="84" rx="154" ry="44" transform="rotate(-14 520 84)" stroke="#56ccf2" stroke-opacity="0.24" stroke-width="1"/>
        <polyline points="424,108 468,72 518,86 566,44 612,58" stroke="#56ccf2" stroke-opacity="0.52" stroke-width="1.3"/>
        <g class="hero-star-twinkle">
          <circle cx="424" cy="108" r="2.2" fill="#94b8e6"/>
          <circle cx="468" cy="72" r="2.8" fill="#56ccf2"/>
          <circle cx="518" cy="86" r="2.2" fill="#e8f1ff"/>
          <circle cx="566" cy="44" r="3.2" fill="#5eead4"/>
          <circle cx="612" cy="58" r="2.2" fill="#56ccf2"/>
        </g>
        <text x="622" y="24" text-anchor="end" font-family="monospace" font-size="10" font-weight="600" fill="#839cbd" opacity="0.82">68°21'N · 极夜遥测</text>
      </svg>`;
    }
    if (theme === "lacquer-night") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <!-- Authentic Chinese filigree cloud-scroll & begonia lattice medallion -->
        <g transform="translate(566 80)" class="hero-gold-shimmer">
          <circle r="48" stroke="#d4af70" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="4 4"/>
          <path d="M0 -34 C12 -34, 18 -24, 20 -14 C30 -12, 40 -6, 40 0 C40 6, 30 12, 20 14 C18 24, 12 34, 0 34 C-12 34, -18 24, -20 14 C-30 12, -40 6, -40 0 C-40 -6, -30 -12, -20 -14 C-18 -24, -12 -34, 0 -34 Z" fill="#d85d87" fill-opacity="0.14" stroke="#f2d59b" stroke-opacity="0.58" stroke-width="1.3"/>
          <polygon points="0,-16 16,0 0,16 -16,0" stroke="#d4af70" stroke-opacity="0.65" stroke-width="1.1"/>
          <circle r="4.5" fill="#d85d87" stroke="#f2d59b" stroke-width="1"/>
        </g>
        <path d="M404 106 C432 82, 468 82, 488 102 C504 88, 524 94, 530 108" stroke="#d4af70" stroke-opacity="0.38" stroke-width="1.4" stroke-linecap="round"/>
      </svg>`;
    }
    if (theme === "vinyl-night") {
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="hs_vn_sheen" cx="38%" cy="35%" r="65%">
            <stop offset="0%" stop-color="#cca059" stop-opacity="0.24"/>
            <stop offset="55%" stop-color="#14110e" stop-opacity="0.92"/>
            <stop offset="100%" stop-color="#171411" stop-opacity="0.98"/>
          </radialGradient>
        </defs>
        <!-- Cropped rotating matte-black vinyl platter peeking from right edge -->
        <g transform="translate(572 82)">
          <g class="hero-vinyl-platter">
            <circle r="70" fill="url(#hs_vn_sheen)" stroke="#cca059" stroke-opacity="0.45" stroke-width="1.4"/>
            <circle r="58" stroke="#ddd5c7" stroke-opacity="0.14" stroke-width="1"/>
            <circle r="48" stroke="#cca059" stroke-opacity="0.22" stroke-width="0.9" stroke-dasharray="16 6"/>
            <circle r="38" stroke="#ddd5c7" stroke-opacity="0.14" stroke-width="0.9"/>
            <circle r="28" stroke="#cca059" stroke-opacity="0.24" stroke-width="0.9"/>
            <circle r="19" fill="#cca059" fill-opacity="0.28" stroke="#cca059" stroke-width="1.3"/>
            <circle r="4.5" fill="#14110e" stroke="#ddd5c7" stroke-width="1.1"/>
            <line x1="-64" y1="0" x2="-22" y2="0" stroke="#cca059" stroke-opacity="0.28" stroke-width="1.2"/>
          </g>
        </g>
        <!-- Tonearm silhouette -->
        <circle cx="614" cy="24" r="7" fill="#211d19" stroke="#cca059" stroke-width="1.3"/>
        <path d="M611 30 L588 76 L578 86" stroke="#ddd5c7" stroke-opacity="0.72" stroke-width="2" stroke-linecap="round"/>
      </svg>`;
    }
    if (theme === "glass-day") {
      /* Architectural cut-quartz glacial crystal facets + drifting prism specular sweep */
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="hs_gd_f1" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.72"/>
            <stop offset="55%" stop-color="#dce6f2" stop-opacity="0.28"/>
            <stop offset="100%" stop-color="#9cb4cc" stop-opacity="0.14"/>
          </linearGradient>
          <linearGradient id="hs_gd_f2" x1="1" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.86"/>
            <stop offset="100%" stop-color="#b8cce0" stop-opacity="0.16"/>
          </linearGradient>
          <linearGradient id="hs_gd_arc" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
            <stop offset="50%" stop-color="#ffffff" stop-opacity="0.95"/>
            <stop offset="100%" stop-color="#8ca9c6" stop-opacity="0.22"/>
          </linearGradient>
        </defs>
        <g class="hero-prism-gleam">
          <path d="M368 148 Q486 24 636 46" stroke="url(#hs_gd_arc)" stroke-width="2" stroke-linecap="round"/>
          <path d="M412 156 Q518 58 638 82" stroke="#ffffff" stroke-opacity="0.68" stroke-width="1.1" stroke-linecap="round"/>
          <!-- Translucent glacial quartz crystal prism cluster (restrained & architectural) -->
          <polygon points="528,16 588,42 566,118 502,88" fill="url(#hs_gd_f1)" stroke="#ffffff" stroke-opacity="0.92" stroke-width="1.25" stroke-linejoin="round"/>
          <polygon points="574,28 624,58 602,134 552,102" fill="url(#hs_gd_f2)" stroke="#ffffff" stroke-opacity="0.82" stroke-width="1.1" stroke-linejoin="round"/>
          <line x1="528" y1="16" x2="566" y2="118" stroke="#738fa8" stroke-opacity="0.26" stroke-width="0.95"/>
          <line x1="502" y1="88" x2="588" y2="42" stroke="#ffffff" stroke-opacity="0.75" stroke-width="0.95"/>
          <circle cx="528" cy="16" r="2.2" fill="#ffffff"/>
          <circle cx="588" cy="42" r="1.8" fill="#ffffff" fill-opacity="0.9"/>
        </g>
      </svg>`;
    }
    if (theme === "glass-night") {
      /* Architectural beveled smoked-obsidian crystal planes + razor-thin brushed titanium light arc */
      return `<svg class="hero-stage-svg" viewBox="0 0 640 160" preserveAspectRatio="xMaxYMid slice" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="hs_gn_f1" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e2e8f0" stop-opacity="0.18"/>
            <stop offset="52%" stop-color="#647082" stop-opacity="0.08"/>
            <stop offset="100%" stop-color="#141820" stop-opacity="0.22"/>
          </linearGradient>
          <linearGradient id="hs_gn_f2" x1="1" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#f1f5f9" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#333b48" stop-opacity="0.06"/>
          </linearGradient>
          <linearGradient id="hs_gn_arc" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
            <stop offset="52%" stop-color="#e2e8f0" stop-opacity="0.62"/>
            <stop offset="100%" stop-color="#94a3b8" stop-opacity="0.12"/>
          </linearGradient>
        </defs>
        <g class="hero-prism-gleam">
          <path d="M372 148 Q490 22 636 46" stroke="url(#hs_gn_arc)" stroke-width="1.65" stroke-linecap="round"/>
          <path d="M418 156 Q522 60 638 84" stroke="#cbd5e1" stroke-opacity="0.26" stroke-width="1" stroke-linecap="round"/>
          <!-- Beveled obsidian diamond shards with specular titanium edge glints -->
          <polygon points="534,14 590,52 558,124 504,84" fill="url(#hs_gn_f1)" stroke="#e2e8f0" stroke-opacity="0.36" stroke-width="1.15" stroke-linejoin="round"/>
          <polygon points="578,28 626,66 596,136 550,98" fill="url(#hs_gn_f2)" stroke="#cbd5e1" stroke-opacity="0.26" stroke-width="1" stroke-linejoin="round"/>
          <line x1="534" y1="14" x2="558" y2="124" stroke="#e2e8f0" stroke-opacity="0.22" stroke-width="0.9"/>
          <line x1="504" y1="84" x2="590" y2="52" stroke="#94a3b8" stroke-opacity="0.20" stroke-width="0.85"/>
          <circle cx="534" cy="14" r="1.9" fill="#f1f5f9" fill-opacity="0.88"/>
          <circle cx="590" cy="52" r="1.5" fill="#e2e8f0" fill-opacity="0.72"/>
        </g>
      </svg>`;
    }
    return "";
  }

  function renderHeroStages(id) {
    if (typeof document === "undefined") return;
    const th = normalizeTheme(id);
    const nodes = document.querySelectorAll(".page-hero-art");
    for (let i = 0; i < nodes.length; i++) {
      const el = nodes[i];
      const tabKey = el.getAttribute("data-hero-tab") || "overview";
      el.innerHTML = buildHeroStageSvg(th, tabKey);
    }
  }

  function renderThemePickerHtml(currentTheme, opts) {
    const cur = normalizeTheme(currentTheme);
    const layout = (opts && opts.layout) ? opts.layout : "sidebar";
    const dayIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>`;
    const nightIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;

    if (layout === "sheet") {
      const card4 = (t) => {
        const active = t.id === cur;
        const metaInner = t.eyecare
          ? `<span class="eyecare-badge">护眼</span>`
          : `<span class="theme-card-sub">${t.shortDesc}</span>`;
        const ck = active
          ? `<span class="theme-card-check" aria-hidden="true"><svg viewBox="0 0 24 24" width="10" height="10" fill="none" stroke="currentColor" stroke-width="3.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg></span>`
          : "";
        return `
          <button type="button" class="theme-card-3 theme-card-4 ${active ? "active" : ""}" aria-pressed="${active ? "true" : "false"}" title="${t.name}（${t.desc}）" onclick="setTheme('${t.id}', event)">
            ${ck}
            <span class="swatch swatch-lg ${t.swatch}" aria-hidden="true"></span>
            <span class="theme-card-title-row">
              <span class="theme-card-name">${t.name}</span>
            </span>
            <span class="theme-card-meta-row">${metaInner}</span>
          </button>`;
      };
      const dayRow = THEMES.filter((t) => t.mode === "day").map(card4).join("");
      const nightRow = THEMES.filter((t) => t.mode === "night").map(card4).join("");
      return `
        <div class="theme-group">
          <div class="theme-group-head">${dayIcon}<span>日间主题</span></div>
          <div class="theme-row-3 theme-row-4">${dayRow}</div>
        </div>
        <div class="theme-group">
          <div class="theme-group-head">${nightIcon}<span>夜间主题</span></div>
          <div class="theme-row-3 theme-row-4">${nightRow}</div>
        </div>`;
    }

    const chip = (t) => `
      <button type="button" class="theme-chip ${t.id === cur ? "active" : ""}" aria-pressed="${t.id === cur ? "true" : "false"}" title="${t.name}（${t.desc}）" onclick="setTheme('${t.id}', event)">
        <span class="swatch ${t.swatch}" aria-hidden="true"></span>
        <span class="truncate">${t.name}</span>
        ${t.eyecare ? '<span class="eyecare-badge-sm">护眼</span>' : ""}
      </button>`;
    const dayChips = THEMES.filter((t) => t.mode === "day").map(chip).join("");
    const nightChips = THEMES.filter((t) => t.mode === "night").map(chip).join("");
    return `
      <div class="theme-col">
        <div class="theme-col-head">${dayIcon}<span>白天</span></div>
        ${dayChips}
      </div>
      <div class="theme-col">
        <div class="theme-col-head">${nightIcon}<span>黑夜</span></div>
        ${nightChips}
      </div>`;
  }

  /* Apply saved fx-paused state immediately on script load */
  applyFxPaused(isFxPaused());

  global.AP2A_THEMES = {
    THEMES,
    LEGACY_MAP,
    normalizeTheme,
    resolveInitialTheme,
    getThemeMeta,
    syncThemeColorMeta,
    isFxPaused,
    applyFxPaused,
    renderThemeFx,
    renderHeroStages,
    setSceneTab,
    renderThemePickerHtml,
    spawnThemeSwitchBurst,
    transitionTheme
  };
})(window);
