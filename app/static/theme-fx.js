/* =====================================================================
   agentplatform2api · Shared Theme Registry, Rich Tab-Reactive Scenic
   Worlds, Ambient FX & Transitions (100% Offline, Zero CDN)
   ===================================================================== */
(function (global) {
  "use strict";

  const THEMES = [
    { id: "sky-day", name: "晴空汽水", mode: "day", swatch: "swatch-sky-day", vt: "ripple", themeColor: "#dbf4ff", desc: "波子汽水海岸" },
    { id: "paper-day", name: "宣纸茶寮", mode: "day", swatch: "swatch-paper-day", vt: "scroll", themeColor: "#ece2d0", desc: "宋韵文房茶席" },
    { id: "pop-day", name: "潮玩波普", mode: "day", swatch: "swatch-pop-day", vt: "slash", themeColor: "#fff5cc", desc: "孔版漫画海报" },
    { id: "star-night", name: "极夜星图", mode: "night", swatch: "swatch-star-night", vt: "ripple", themeColor: "#060c18", desc: "冰蓝深空星象" },
    { id: "lacquer-night", name: "黑漆绯金", mode: "night", swatch: "swatch-lacquer-night", vt: "scroll", themeColor: "#0e080b", desc: "梨地莳绘漆匣" },
    { id: "vinyl-night", name: "午夜黑胶", mode: "night", swatch: "swatch-vinyl-night", vt: "iris", themeColor: "#0f0d0b", desc: "电子管功放台" }
  ];

  const LEGACY_MAP = {
    "sakura-day": "paper-day",
    "sky-night": "star-night",
    "sakura-night": "lacquer-night",
    "hud-night": "lacquer-night"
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
     PER-TAB ORIGINAL SCENIC HORIZON ILLUSTRATIONS (6 THEMES x 4 TABS)
     Positioned across the open top-center / top-right canvas so every
     tab switch reveals bespoke artwork without obscuring card text.
     ===================================================================== */
  function buildTabSceneSvg(th, tab) {
    const t = tab || "overview";

    /* ── 1) 晴空汽水: Ramune Soda Glass · Citrus Slice · Ice Prisms · Coast ── */
    if (th === "sky-day") {
      if (t === "channel") {
        /* Optical glass prism + rainbow refraction beams + summer wave */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="skyPrismBeam" x1="0" y1="0" x2="1" y2="0.4">
              <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.34"/>
              <stop offset="48%" stop-color="#2dd4bf" stop-opacity="0.28"/>
              <stop offset="100%" stop-color="#facc15" stop-opacity="0.24"/>
            </linearGradient>
            <linearGradient id="skyGlassFill" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.88"/>
              <stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.32"/>
            </linearGradient>
          </defs>
          <polygon points="720,98 1095,18 1095,134 745,112" fill="url(#skyPrismBeam)"/>
          <line x1="510" y1="128" x2="665" y2="96" stroke="#ffffff" stroke-opacity="0.90" stroke-width="3.2" stroke-linecap="round"/>
          <polygon points="690,26 756,142 624,142" fill="url(#skyGlassFill)" stroke="#0077cc" stroke-opacity="0.40" stroke-width="2" stroke-linejoin="round"/>
          <polygon points="690,46 734,128 646,128" stroke="#ffffff" stroke-opacity="0.85" stroke-width="1.4" stroke-linejoin="round"/>
          <circle cx="842" cy="52" r="24" stroke="#0088cc" stroke-opacity="0.28" stroke-width="1.6" stroke-dasharray="4 4"/>
          <circle cx="842" cy="52" r="14" stroke="#0a9e80" stroke-opacity="0.32" stroke-width="1.4"/>
          <path d="M560 184 Q640 156 720 184 T880 184 T1040 184" stroke="#0088cc" stroke-opacity="0.22" stroke-width="2" stroke-linecap="round"/>
          <circle cx="600" cy="64" r="7" fill="#ffffff" fill-opacity="0.78" stroke="#38bdf8" stroke-width="1.5"/>
          <circle cx="788" cy="144" r="10" fill="#ffffff" fill-opacity="0.65" stroke="#0db896" stroke-width="1.5"/>
        </svg>`;
      }
      if (t === "params") {
        /* Floating translucent ice cubes + soda measuring-glass calibration ticks */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="iceFace" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.86"/>
              <stop offset="100%" stop-color="#bae6fd" stop-opacity="0.36"/>
            </linearGradient>
          </defs>
          <g transform="translate(650 26) rotate(-12)">
            <rect x="0" y="0" width="66" height="66" rx="14" fill="url(#iceFace)" stroke="#0088cc" stroke-opacity="0.34" stroke-width="2"/>
            <path d="M12 18 H34 M12 18 V36" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>
          </g>
          <g transform="translate(744 58) rotate(16)">
            <rect x="0" y="0" width="52" height="52" rx="12" fill="url(#iceFace)" stroke="#0db896" stroke-opacity="0.38" stroke-width="2"/>
            <path d="M10 14 H26" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>
          </g>
          <g transform="translate(572 74) rotate(8)">
            <rect x="0" y="0" width="38" height="38" rx="9" fill="url(#iceFace)" stroke="#38bdf8" stroke-opacity="0.42" stroke-width="1.6"/>
          </g>
          <g stroke="#0068b8" stroke-opacity="0.28" stroke-width="1.5" stroke-linecap="round">
            <line x1="836" y1="24" x2="836" y2="146"/>
            <line x1="836" y1="36" x2="854" y2="36"/><line x1="836" y1="54" x2="846" y2="54"/>
            <line x1="836" y1="72" x2="858" y2="72"/><line x1="836" y1="90" x2="846" y2="90"/>
            <line x1="836" y1="108" x2="854" y2="108"/><line x1="836" y1="126" x2="846" y2="126"/>
          </g>
          <circle cx="888" cy="54" r="13" fill="#ffffff" fill-opacity="0.72" stroke="#38bdf8" stroke-width="1.5"/>
          <circle cx="912" cy="96" r="8" fill="#ffffff" fill-opacity="0.72" stroke="#0db896" stroke-width="1.5"/>
        </svg>`;
      }
      if (t === "logs") {
        /* Sunlit coastal wave horizon + effervescent sonar bubble rings */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <circle cx="776" cy="84" r="56" stroke="#0088cc" stroke-opacity="0.20" stroke-width="1.5" stroke-dasharray="5 6"/>
          <circle cx="776" cy="84" r="36" stroke="#0db896" stroke-opacity="0.30" stroke-width="1.8"/>
          <circle cx="776" cy="84" r="14" fill="#ffffff" fill-opacity="0.78" stroke="#0077cc" stroke-opacity="0.42" stroke-width="1.6"/>
          <path d="M520 116 C590 88, 650 138, 720 108 C790 78, 860 134, 940 102 C1000 78, 1050 102, 1100 94" stroke="#0088cc" stroke-opacity="0.30" stroke-width="2.4" stroke-linecap="round"/>
          <path d="M550 140 C620 114, 680 158, 750 130 C820 104, 890 152, 970 124" stroke="#0db896" stroke-opacity="0.26" stroke-width="2" stroke-linecap="round"/>
          <circle cx="634" cy="64" r="9" fill="#ffffff" fill-opacity="0.80" stroke="#38bdf8" stroke-width="1.5"/>
          <circle cx="654" cy="44" r="5" fill="#ffffff" fill-opacity="0.85" stroke="#0db896" stroke-width="1.2"/>
          <circle cx="868" cy="52" r="11" fill="#ffffff" fill-opacity="0.76" stroke="#38bdf8" stroke-width="1.5"/>
        </svg>`;
      }
      /* overview / login: Ramune bottle neck + marble + fresh citrus lemon slice + caustic ripple */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="lemonGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#fef08a" stop-opacity="0.58"/>
            <stop offset="72%" stop-color="#34d399" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
          </radialGradient>
          <radialGradient id="marbleOrb" cx="32%" cy="28%" r="68%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>
            <stop offset="52%" stop-color="#38bdf8" stop-opacity="0.36"/>
            <stop offset="100%" stop-color="#0068b8" stop-opacity="0.42"/>
          </radialGradient>
        </defs>
        <!-- Fresh lime/lemon citrus wheel -->
        <g transform="translate(692 84)">
          <circle r="54" fill="url(#lemonGlow)"/>
          <circle r="40" fill="#ffffff" fill-opacity="0.58" stroke="#0db896" stroke-opacity="0.48" stroke-width="2.6"/>
          <circle r="33" stroke="#eab308" stroke-opacity="0.42" stroke-width="1.4" stroke-dasharray="4 3"/>
          <g stroke="#0db896" stroke-opacity="0.36" stroke-width="1.6" stroke-linecap="round">
            <line x1="0" y1="-31" x2="0" y2="31"/><line x1="-31" y1="0" x2="31" y2="0"/>
            <line x1="-22" y1="-22" x2="22" y2="22"/><line x1="22" y1="-22" x2="-22" y2="22"/>
          </g>
          <circle r="5" fill="#ffffff" stroke="#0db896" stroke-opacity="0.5" stroke-width="1.4"/>
        </g>
        <!-- Ramune glass bottleneck & marble silhouette -->
        <g transform="translate(790 12) rotate(14)">
          <path d="M18 0 H50 V26 C50 38, 62 46, 62 66 V132 H6 V66 C6 46, 18 38, 18 26 Z" fill="#ffffff" fill-opacity="0.46" stroke="#0077cc" stroke-opacity="0.38" stroke-width="2"/>
          <line x1="14" y1="12" x2="54" y2="12" stroke="#0077cc" stroke-opacity="0.34" stroke-width="2"/>
          <circle cx="34" cy="40" r="12" fill="url(#marbleOrb)" stroke="#0068b8" stroke-opacity="0.45" stroke-width="1.5"/>
          <path d="M29 35 A7 7 0 0 1 38 33" stroke="#ffffff" stroke-width="2" stroke-linecap="round"/>
          <line x1="16" y1="70" x2="16" y2="116" stroke="#ffffff" stroke-opacity="0.88" stroke-width="3" stroke-linecap="round"/>
        </g>
        <!-- Rising fizzy bubbles & caustic wave -->
        <circle cx="614" cy="54" r="11" fill="#ffffff" fill-opacity="0.74" stroke="#38bdf8" stroke-width="1.6"/>
        <circle cx="634" cy="30" r="6" fill="#ffffff" fill-opacity="0.84" stroke="#0db896" stroke-width="1.4"/>
        <circle cx="764" cy="40" r="8" fill="#ffffff" fill-opacity="0.82" stroke="#38bdf8" stroke-width="1.5"/>
        <circle cx="888" cy="68" r="14" fill="#ffffff" fill-opacity="0.65" stroke="#0088cc" stroke-opacity="0.38" stroke-width="1.6"/>
        <path d="M540 162 Q640 128 740 156 T940 144" stroke="#38bdf8" stroke-opacity="0.28" stroke-width="2" stroke-linecap="round"/>
      </svg>`;
    }

    /* ── 2) 宣纸茶寮: Moon-Gate Lattice · Clay Teapot & Steam · Folding Fan · Bamboo Scrolls ── */
    if (th === "paper-day") {
      if (t === "channel") {
        /* Celadon teacup overhead ripple rings + twin cinnabar dispatch seals */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(742 94)">
            <circle r="68" stroke="#1c644e" stroke-opacity="0.22" stroke-width="1.4" stroke-dasharray="4 5"/>
            <circle r="48" fill="#1c644e" fill-opacity="0.08" stroke="#1c644e" stroke-opacity="0.38" stroke-width="2"/>
            <circle r="36" fill="#d8c7a8" fill-opacity="0.28" stroke="#8c7a62" stroke-opacity="0.36" stroke-width="1.2"/>
            <path d="M-16 -6 C-8 -18, 12 -16, 18 -4 C10 8, -10 8, -16 -6 Z" fill="#1c644e" fill-opacity="0.26"/>
            <path d="M-24 14 Q0 24 24 12" stroke="#1c644e" stroke-opacity="0.34" stroke-width="1.4" stroke-linecap="round"/>
          </g>
          <g transform="translate(612 46) rotate(-7)">
            <rect x="0" y="0" width="38" height="38" rx="3" stroke="#b0381a" stroke-opacity="0.46" stroke-width="2"/>
            <rect x="4" y="4" width="30" height="30" rx="1.5" stroke="#b0381a" stroke-opacity="0.28" stroke-width="1"/>
            <path d="M12 12 H26 M19 12 V26 M13 20 H25" stroke="#b0381a" stroke-opacity="0.44" stroke-width="1.6" stroke-linecap="round"/>
          </g>
          <path d="M510 158 Q660 132 820 154 T1080 140" stroke="#82725c" stroke-opacity="0.22" stroke-width="1.4"/>
        </svg>`;
      }
      if (t === "params") {
        /* Unfurled Song-dynasty folding fan ribs + classical woodblock margin rule */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(756 154)">
            <path d="M-112 -46 A122 122 0 0 1 112 -46 L68 -14 A70 70 0 0 0 -68 -14 Z" fill="#1c644e" fill-opacity="0.11" stroke="#1c644e" stroke-opacity="0.40" stroke-width="1.8"/>
            <g stroke="#82725c" stroke-opacity="0.38" stroke-width="1.2">
              <line x1="0" y1="0" x2="-112" y2="-46"/><line x1="0" y1="0" x2="-82" y2="-88"/>
              <line x1="0" y1="0" x2="-42" y2="-114"/><line x1="0" y1="0" x2="0" y2="-122"/>
              <line x1="0" y1="0" x2="42" y2="-114"/><line x1="0" y1="0" x2="82" y2="-88"/>
              <line x1="0" y1="0" x2="112" y2="-46"/>
            </g>
            <circle cx="0" cy="0" r="5" fill="#b0381a" fill-opacity="0.55"/>
            <path d="M-38 -74 Q0 -96 42 -68" stroke="#b0381a" stroke-opacity="0.44" stroke-width="1.6" stroke-linecap="round"/>
          </g>
          <g stroke="#82725c" stroke-opacity="0.24" stroke-width="1.2">
            <line x1="560" y1="22" x2="560" y2="156"/><line x1="566" y1="22" x2="566" y2="156"/>
            <line x1="910" y1="22" x2="910" y2="156"/>
          </g>
        </svg>`;
      }
      if (t === "logs") {
        /* Ancient bound bamboo slips + pine needle spray + inkstone wash */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(650 22)">
            <rect x="0" y="6" width="14" height="112" rx="2" fill="#1c644e" fill-opacity="0.12" stroke="#1c644e" stroke-opacity="0.36" stroke-width="1.4"/>
            <rect x="20" y="2" width="14" height="120" rx="2" fill="#1c644e" fill-opacity="0.16" stroke="#1c644e" stroke-opacity="0.40" stroke-width="1.4"/>
            <rect x="40" y="6" width="14" height="112" rx="2" fill="#1c644e" fill-opacity="0.12" stroke="#1c644e" stroke-opacity="0.36" stroke-width="1.4"/>
            <rect x="60" y="10" width="14" height="104" rx="2" fill="#b0381a" fill-opacity="0.12" stroke="#b0381a" stroke-opacity="0.36" stroke-width="1.4"/>
            <path d="M-8 34 H82 M-8 90 H82" stroke="#b0381a" stroke-opacity="0.45" stroke-width="1.6"/>
          </g>
          <!-- Pine branch needles -->
          <g transform="translate(768 38)" stroke="#1c644e" stroke-opacity="0.40" stroke-linecap="round">
            <path d="M128 0 C88 22, 46 38, 0 58" stroke-width="2.4"/>
            <path d="M36 44 L16 24 M36 44 L28 18 M36 44 L44 20 M36 44 L12 40" stroke-width="1.4"/>
            <path d="M78 24 L62 6 M78 24 L76 2 M78 24 L92 6 M78 24 L60 22" stroke-width="1.4"/>
          </g>
          <ellipse cx="606" cy="114" rx="34" ry="12" fill="#241e18" fill-opacity="0.09" stroke="#82725c" stroke-opacity="0.32" stroke-width="1.4"/>
        </svg>`;
      }
      /* overview / login: Moon-gate traditional lattice window + clay teapot + rising tea steam + distant birds */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <!-- Classical moon-gate lattice window -->
        <g transform="translate(778 86)">
          <circle r="72" fill="#1c644e" fill-opacity="0.07" stroke="#82725c" stroke-opacity="0.38" stroke-width="2"/>
          <circle r="64" stroke="#1c644e" stroke-opacity="0.28" stroke-width="1.2"/>
          <g stroke="#82725c" stroke-opacity="0.28" stroke-width="1.2">
            <line x1="-64" y1="0" x2="64" y2="0"/><line x1="0" y1="-64" x2="0" y2="64"/>
            <rect x="-32" y="-32" width="64" height="64"/>
            <line x1="-32" y1="-32" x2="-46" y2="-46"/><line x1="32" y1="-32" x2="46" y2="-46"/>
            <line x1="-32" y1="32" x2="-46" y2="46"/><line x1="32" y1="32" x2="46" y2="46"/>
          </g>
          <circle cx="24" cy="-24" r="14" fill="#b0381a" fill-opacity="0.22"/>
        </g>
        <!-- Handcrafted Zisha clay teapot silhouette + rising tea steam -->
        <g transform="translate(612 52)">
          <path d="M18 36 C16 14, 62 14, 60 36 C60 54, 48 62, 39 62 C30 62, 18 54, 18 36 Z" fill="#b0381a" fill-opacity="0.18" stroke="#b0381a" stroke-opacity="0.50" stroke-width="1.8"/>
          <path d="M18 30 C4 26, 2 18, 0 14" stroke="#b0381a" stroke-opacity="0.50" stroke-width="2" stroke-linecap="round"/>
          <path d="M60 26 C74 22, 76 46, 58 46" stroke="#b0381a" stroke-opacity="0.50" stroke-width="2" stroke-linecap="round"/>
          <ellipse cx="39" cy="18" rx="14" ry="4" fill="#fdfaf3" stroke="#b0381a" stroke-opacity="0.50" stroke-width="1.5"/>
          <circle cx="39" cy="12" r="3" fill="#b0381a" fill-opacity="0.56"/>
          <!-- Rising fragrant tea wisps -->
          <path d="M32 4 C26 -8, 42 -18, 34 -32" stroke="#1c644e" stroke-opacity="0.44" stroke-width="1.6" stroke-linecap="round"/>
          <path d="M46 2 C54 -10, 40 -22, 48 -38" stroke="#82725c" stroke-opacity="0.38" stroke-width="1.4" stroke-linecap="round"/>
        </g>
        <!-- Soaring ink birds -->
        <path d="M532 54 Q540 46 548 54 Q556 46 564 54" stroke="#241e18" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>
        <path d="M566 36 Q572 30 578 36 Q584 30 590 36" stroke="#241e18" stroke-opacity="0.26" stroke-width="1.4" stroke-linecap="round"/>
      </svg>`;
    }

    /* ── 3) 潮玩波普: Comic Speed-Lines · Lightning Bolts · Vinyl Toy Blocks · Arcade Waves ── */
    if (th === "pop-day") {
      if (t === "channel") {
        /* Dual-channel comic plug + electric bolt bridge + speech bubble */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(612 36)">
            <rect x="6" y="6" width="128" height="62" rx="14" fill="#1c192b" fill-opacity="0.16"/>
            <rect x="0" y="0" width="128" height="62" rx="14" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.5"/>
            <polygon points="28,62 18,82 48,62" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.46" stroke-width="2.5" stroke-linejoin="round"/>
            <path d="M24 24 H98 M24 40 H72" stroke="#2450e3" stroke-opacity="0.50" stroke-width="4" stroke-linecap="round"/>
          </g>
          <polygon points="794,16 766,76 794,76 774,132 832,62 802,62 824,16" fill="#ffd43b" fill-opacity="0.72" stroke="#1c192b" stroke-opacity="0.50" stroke-width="2.6" stroke-linejoin="round"/>
          <path d="M520 132 L560 108 L600 132 L640 108 L680 132" stroke="#ff476c" stroke-opacity="0.44" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="888" cy="78" r="26" fill="#0c8f59" fill-opacity="0.28" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.5"/>
          <circle cx="888" cy="78" r="10" fill="#ffd43b" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2"/>
        </svg>`;
      }
      if (t === "params") {
        /* Designer toy geometric blocks + pop gear + calibration ruler */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(616 32) rotate(-10)">
            <rect x="5" y="5" width="54" height="54" rx="10" fill="#1c192b" fill-opacity="0.18"/>
            <rect x="0" y="0" width="54" height="54" rx="10" fill="#ffd43b" fill-opacity="0.68" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.5"/>
            <circle cx="27" cy="27" r="12" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.42" stroke-width="2"/>
          </g>
          <g transform="translate(708 54) rotate(12)">
            <polygon points="34,0 68,58 0,58" fill="#ff476c" fill-opacity="0.46" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.5" stroke-linejoin="round"/>
          </g>
          <g transform="translate(806 24)">
            <circle cx="44" cy="44" r="36" fill="#e8f0ff" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.5" stroke-dasharray="10 6"/>
            <circle cx="44" cy="44" r="16" fill="#2450e3" fill-opacity="0.48" stroke="#1c192b" stroke-opacity="0.48" stroke-width="2.2"/>
          </g>
          <rect x="546" y="122" width="320" height="14" rx="4" fill="#0c8f59" fill-opacity="0.26" stroke="#1c192b" stroke-opacity="0.34" stroke-width="2"/>
        </svg>`;
      }
      if (t === "logs") {
        /* Retro arcade pixel pulse wave + pop halftone target */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <polyline points="540,94 600,94 620,44 646,124 672,56 698,94 756,94 780,34 808,128 836,68 860,94 920,94" stroke="#2450e3" stroke-opacity="0.42" stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round"/>
          <polyline points="546,100 606,100 626,50 652,130 678,62 704,100 762,100 786,40 814,134 842,74 866,100 926,100" stroke="#ffd43b" stroke-opacity="0.65" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
          <rect x="860" y="24" width="22" height="22" fill="#ff476c" fill-opacity="0.54" stroke="#1c192b" stroke-opacity="0.42" stroke-width="2"/>
          <rect x="888" y="42" width="16" height="16" fill="#0c8f59" fill-opacity="0.54" stroke="#1c192b" stroke-opacity="0.42" stroke-width="2"/>
        </svg>`;
      }
      /* overview / login: Comic radial speed-lines + jagged pop burst + bold lightning bolt + tape banner */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <!-- Diagonal pop graphic ribbon across upper-right -->
        <path d="M580 -10 L1110 -10 L1110 74 L650 74 Z" fill="#ffd43b" fill-opacity="0.22"/>
        <line x1="650" y1="74" x2="1110" y2="74" stroke="#1c192b" stroke-opacity="0.16" stroke-width="2" stroke-dasharray="10 8"/>
        <!-- Comic star-burst medallion -->
        <g transform="translate(838 78)">
          <polygon points="0,-64 16,-24 58,-38 30,-4 68,22 24,26 30,68 -4,38 -36,70 -34,26 -74,26 -42,-4 -68,-40 -24,-24" fill="#ffd43b" fill-opacity="0.62" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.4" stroke-linejoin="round"/>
          <circle r="22" fill="#ffffff" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.2"/>
          <polygon points="4,-14 -8,2 2,2 -4,15 10,-2 0,-2" fill="#ff476c" stroke="#1c192b" stroke-opacity="0.48" stroke-width="1.4" stroke-linejoin="round"/>
        </g>
        <!-- Secondary pop sticker shapes -->
        <g transform="translate(658 34) rotate(-14)">
          <rect x="4" y="4" width="44" height="44" rx="8" fill="#1c192b" fill-opacity="0.16"/>
          <rect x="0" y="0" width="44" height="44" rx="8" fill="#0c8f59" fill-opacity="0.38" stroke="#1c192b" stroke-opacity="0.44" stroke-width="2.2"/>
        </g>
        <polygon points="742,102 768,148 716,148" transform="rotate(14 742 126)" fill="#2450e3" fill-opacity="0.36" stroke="#1c192b" stroke-opacity="0.42" stroke-width="2.2" stroke-linejoin="round"/>
        <!-- Comic speed-lines -->
        <g stroke="#1c192b" stroke-opacity="0.18" stroke-width="2" stroke-linecap="round">
          <line x1="560" y1="22" x2="628" y2="22"/><line x1="582" y1="36" x2="632" y2="36"/>
          <line x1="544" y1="50" x2="612" y2="50"/>
        </g>
      </svg>`;
    }

    /* ── 4) 极夜星图: Lunar Phase Arc · Radio Telescope · Optical Lens · Pulsar Radar (ZERO GOLD) ── */
    if (th === "star-night") {
      if (t === "channel") {
        /* Deep-space radio telescope dish + twin orbital relay arcs */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <ellipse cx="770" cy="94" rx="185" ry="44" transform="rotate(-14 770 94)" stroke="#5cc4ff" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="4 6"/>
          <ellipse cx="770" cy="94" rx="132" ry="30" transform="rotate(18 770 94)" stroke="#c8dcf4" stroke-opacity="0.30" stroke-width="1"/>
          <g transform="translate(744 62)">
            <path d="M-36 10 A48 48 0 0 0 44 26" stroke="#e2eeff" stroke-opacity="0.72" stroke-width="2.4" stroke-linecap="round"/>
            <line x1="4" y1="18" x2="26" y2="-18" stroke="#5cc4ff" stroke-opacity="0.78" stroke-width="1.6"/>
            <circle cx="26" cy="-18" r="4" fill="#5cc4ff"/>
            <circle cx="26" cy="-18" r="14" stroke="#5cc4ff" stroke-opacity="0.42" stroke-width="1.1"/>
            <circle cx="26" cy="-18" r="26" stroke="#5cc4ff" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 4"/>
          </g>
          <circle cx="604" cy="116" r="4" fill="#5eead4"/><circle cx="916" cy="54" r="3.5" fill="#e2eeff"/>
        </svg>`;
      }
      if (t === "params") {
        /* Optical telescope lens focal rings + precision degree vernier caliper arc */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(772 86)">
            <circle r="76" stroke="#c8dcf4" stroke-opacity="0.32" stroke-width="1.2" stroke-dasharray="2 6"/>
            <circle r="58" stroke="#5cc4ff" stroke-opacity="0.50" stroke-width="1.5"/>
            <circle r="38" stroke="#5eead4" stroke-opacity="0.38" stroke-width="1.1" stroke-dasharray="8 5"/>
            <circle r="18" stroke="#e2eeff" stroke-opacity="0.58" stroke-width="1.2"/>
            <path d="M-92 0 H-24 M24 0 H92 M0 -92 V-24 M0 24 V92" stroke="#5cc4ff" stroke-opacity="0.38" stroke-width="1"/>
            <path d="M-46 -46 L-36 -36 M46 -46 L36 -36 M-46 46 L-36 36 M46 46 L36 36" stroke="#e2eeff" stroke-opacity="0.55" stroke-width="1.4"/>
          </g>
          <path d="M556 44 H658 M556 38 V50 M607 40 V48 M658 38 V50" stroke="#c8dcf4" stroke-opacity="0.34" stroke-width="1.1"/>
        </svg>`;
      }
      if (t === "logs") {
        /* Pulsar gravitational wave radar rings + glacial spectral pulse peaks */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(778 82)">
            <circle r="72" stroke="#5cc4ff" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 6"/>
            <circle r="48" stroke="#5cc4ff" stroke-opacity="0.38" stroke-width="1.2"/>
            <circle r="24" stroke="#e2eeff" stroke-opacity="0.56" stroke-width="1.3"/>
            <line x1="-110" y1="-24" x2="110" y2="24" stroke="#5eead4" stroke-opacity="0.34" stroke-width="1" stroke-dasharray="4 4"/>
            <circle r="5" fill="#e2eeff"/>
          </g>
          <polyline points="520,126 588,126 604,104 618,132 634,86 650,126 710,126 728,112 742,126 880,126" stroke="#5cc4ff" stroke-opacity="0.46" stroke-width="1.5" stroke-linejoin="round"/>
        </svg>`;
      }
      /* overview / login: 7-phase lunar cycle orbital arc + astrolabe crosshairs + star cluster */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <!-- Orbital lunar phase arc -->
        <path d="M524 128 Q736 28 952 114" stroke="#c8dcf4" stroke-opacity="0.28" stroke-width="1.2" stroke-dasharray="3 6"/>
        <!-- 5 crisp lunar phases along the celestial arc -->
        <g stroke="#c8dcf4" stroke-opacity="0.65" stroke-width="1.3">
          <!-- New / thin crescent -->
          <circle cx="578" cy="108" r="10" fill="#091326"/>
          <path d="M578 98 A10 10 0 0 1 578 118 A6 10 0 0 0 578 98 Z" fill="#5cc4ff" fill-opacity="0.72" stroke="none"/>
          <!-- First quarter -->
          <circle cx="654" cy="84" r="12" fill="#091326"/>
          <path d="M654 72 A12 12 0 0 1 654 96 Z" fill="#c8dcf4" fill-opacity="0.78" stroke="none"/>
          <!-- Full moon luminous center -->
          <circle cx="738" cy="72" r="24" fill="#5cc4ff" fill-opacity="0.14" stroke="none"/>
          <circle cx="738" cy="72" r="15" fill="#e2eeff" fill-opacity="0.88" stroke="#5cc4ff" stroke-width="1.5"/>
          <path d="M738 46 V54 M738 90 V98 M712 72 H720 M756 72 H764" stroke="#5cc4ff" stroke-opacity="0.75" stroke-width="1.2"/>
          <!-- Last quarter -->
          <circle cx="822" cy="82" r="12" fill="#091326"/>
          <path d="M822 70 A12 12 0 0 0 822 94 Z" fill="#c8dcf4" fill-opacity="0.78" stroke="none"/>
          <!-- Waning crescent -->
          <circle cx="896" cy="102" r="10" fill="#091326"/>
          <path d="M896 92 A10 10 0 0 0 896 112 A6 10 0 0 1 896 92 Z" fill="#5eead4" fill-opacity="0.72" stroke="none"/>
        </g>
        <!-- Crisp coordinate degree ticks along top horizon -->
        <g stroke="#c8dcf4" stroke-opacity="0.30" stroke-width="1">
          <line x1="520" y1="16" x2="960" y2="16"/>
          <line x1="560" y1="12" x2="560" y2="22"/><line x1="640" y1="10" x2="640" y2="24"/>
          <line x1="720" y1="12" x2="720" y2="22"/><line x1="800" y1="10" x2="800" y2="24"/>
          <line x1="880" y1="12" x2="880" y2="22"/>
        </g>
      </svg>`;
    }

    /* ── 5) 黑漆绯金: Gilded Maki-e Folding Fan · Cranes & Auspicious Clouds · Lotus Mirror · Gold Rain ── */
    if (th === "lacquer-night") {
      if (t === "channel") {
        /* Gilded twin interlocking lacquer medallions + soaring crane silhouette */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(756 84)">
            <circle cx="-34" cy="0" r="46" stroke="#d4af70" stroke-opacity="0.48" stroke-width="1.6"/>
            <circle cx="-34" cy="0" r="38" stroke="#e25a70" stroke-opacity="0.34" stroke-width="1"/>
            <circle cx="34" cy="0" r="46" stroke="#d4af70" stroke-opacity="0.48" stroke-width="1.6"/>
            <circle cx="34" cy="0" r="38" stroke="#e25a70" stroke-opacity="0.34" stroke-width="1"/>
            <path d="M0 -30 L12 0 L0 30 L-12 0 Z" fill="#e25a70" fill-opacity="0.28" stroke="#d4af70" stroke-opacity="0.72" stroke-width="1.4"/>
          </g>
          <!-- Stylized gilded crane wings -->
          <path d="M582 88 C602 64, 628 60, 648 76 C666 56, 694 56, 712 72" stroke="#d4af70" stroke-opacity="0.54" stroke-width="2" stroke-linecap="round"/>
          <path d="M594 94 C612 76, 634 74, 648 84" stroke="#e25a70" stroke-opacity="0.46" stroke-width="1.4" stroke-linecap="round"/>
          <!-- Auspicious cloud ribbon -->
          <path d="M520 146 Q620 124 720 144 T940 132" stroke="#d4af70" stroke-opacity="0.28" stroke-width="1.4"/>
        </svg>`;
      }
      if (t === "params") {
        /* Mother-of-pearl 8-petal bronze mirror frame + gilded arabesque scrolls */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(772 86)">
            <circle r="66" stroke="#d4af70" stroke-opacity="0.42" stroke-width="1.5"/>
            <circle r="54" stroke="#e25a70" stroke-opacity="0.34" stroke-width="1.2" stroke-dasharray="6 4"/>
            <path d="M0 -48 L12 -14 L48 0 L12 14 L0 48 L-12 14 L-48 0 L-12 -14 Z" fill="#e25a70" fill-opacity="0.16" stroke="#d4af70" stroke-opacity="0.62" stroke-width="1.4"/>
            <circle r="10" fill="#140c0f" stroke="#d4af70" stroke-opacity="0.78" stroke-width="1.5"/>
          </g>
          <path d="M540 72 C580 42, 624 98, 666 64 C682 52, 692 58, 686 70" stroke="#d4af70" stroke-opacity="0.38" stroke-width="1.6" stroke-linecap="round"/>
          <path d="M862 66 C896 40, 934 86, 974 56" stroke="#d4af70" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>
        </svg>`;
      }
      if (t === "logs") {
        /* Layered gilded cloud bands + vertical gold-leaf dust curtain */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g stroke="#d4af70" stroke-opacity="0.36" stroke-width="1.2" stroke-dasharray="2 8">
            <line x1="604" y1="12" x2="604" y2="148"/><line x1="664" y1="24" x2="664" y2="156"/>
            <line x1="744" y1="8" x2="744" y2="140"/><line x1="824" y1="20" x2="824" y2="152"/>
            <line x1="896" y1="14" x2="896" y2="138"/>
          </g>
          <path d="M520 116 C560 92, 608 92, 646 112 C682 88, 738 92, 774 114 C812 88, 868 92, 916 112" stroke="#d4af70" stroke-opacity="0.52" stroke-width="1.8" stroke-linecap="round"/>
          <path d="M560 136 C606 114, 660 118, 704 134 C748 112, 804 118, 858 134" stroke="#e25a70" stroke-opacity="0.44" stroke-width="1.5" stroke-linecap="round"/>
        </svg>`;
      }
      /* overview / login: Grand Maki-e gilded folding fan + crimson auspicious cloud + gold leaf squares */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="lacqFanFill" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e25a70" stop-opacity="0.34"/>
            <stop offset="55%" stop-color="#d4af70" stop-opacity="0.24"/>
            <stop offset="100%" stop-color="#140c0f" stop-opacity="0.12"/>
          </linearGradient>
        </defs>
        <!-- Grand Maki-e Folding Fan -->
        <g transform="translate(788 158) rotate(-8)">
          <path d="M-128 -52 A140 140 0 0 1 128 -52 L74 -16 A78 78 0 0 0 -74 -16 Z" fill="url(#lacqFanFill)" stroke="#d4af70" stroke-opacity="0.62" stroke-width="1.8"/>
          <g stroke="#d4af70" stroke-opacity="0.38" stroke-width="1.1">
            <line x1="0" y1="0" x2="-128" y2="-52"/><line x1="0" y1="0" x2="-96" y2="-100"/>
            <line x1="0" y1="0" x2="-50" y2="-130"/><line x1="0" y1="0" x2="0" y2="-140"/>
            <line x1="0" y1="0" x2="50" y2="-130"/><line x1="0" y1="0" x2="96" y2="-100"/>
            <line x1="0" y1="0" x2="128" y2="-52"/>
          </g>
          <circle cx="0" cy="-92" r="18" fill="#e25a70" fill-opacity="0.36" stroke="#d4af70" stroke-opacity="0.68" stroke-width="1.3"/>
          <circle cx="0" cy="0" r="5" fill="#d4af70"/>
        </g>
        <!-- Crimson & Gold Auspicious Cloud Swirl -->
        <path d="M540 88 C568 62, 608 64, 628 84 C644 68, 672 72, 682 90 C662 104, 622 104, 592 98" stroke="#d4af70" stroke-opacity="0.46" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M556 106 C588 92, 626 96, 656 112" stroke="#e25a70" stroke-opacity="0.46" stroke-width="1.5" stroke-linecap="round"/>
        <!-- Scattered gold-leaf squares (Kirikane) -->
        <rect x="616" y="34" width="7" height="7" transform="rotate(22 616 34)" fill="#d4af70" fill-opacity="0.56"/>
        <rect x="644" y="54" width="5" height="5" transform="rotate(-18 644 54)" fill="#e25a70" fill-opacity="0.58"/>
        <rect x="912" y="42" width="6" height="6" transform="rotate(36 912 42)" fill="#d4af70" fill-opacity="0.50"/>
      </svg>`;
    }

    /* ── 6) 午夜黑胶: Turntable & Tube Glow · Dual VU Meters · Rotary Preamp Dial · Twin Vacuum Tubes ── */
    if (th === "vinyl-night") {
      if (t === "channel") {
        /* Dual stereo analog VU meter needle arcs (-20dB to +3dB red zone) */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(652 124)">
            <rect x="-86" y="-88" width="172" height="98" rx="4" fill="#171410" fill-opacity="0.72" stroke="#e5a738" stroke-opacity="0.42" stroke-width="1.5"/>
            <path d="M-64 -18 A68 68 0 0 1 26 -72" stroke="#e5a738" stroke-opacity="0.62" stroke-width="2.2"/>
            <path d="M26 -72 A68 68 0 0 1 64 -18" stroke="#ea775d" stroke-opacity="0.78" stroke-width="2.6"/>
            <line x1="0" y1="2" x2="36" y2="-62" stroke="#f5c463" stroke-width="2" stroke-linecap="round"/>
            <circle cx="0" cy="2" r="5" fill="#e5a738"/>
          </g>
          <g transform="translate(848 124)">
            <rect x="-86" y="-88" width="172" height="98" rx="4" fill="#171410" fill-opacity="0.72" stroke="#e5a738" stroke-opacity="0.42" stroke-width="1.5"/>
            <path d="M-64 -18 A68 68 0 0 1 26 -72" stroke="#56c2a5" stroke-opacity="0.62" stroke-width="2.2"/>
            <path d="M26 -72 A68 68 0 0 1 64 -18" stroke="#ea775d" stroke-opacity="0.78" stroke-width="2.6"/>
            <line x1="0" y1="2" x2="18" y2="-68" stroke="#f5c463" stroke-width="2" stroke-linecap="round"/>
            <circle cx="0" cy="2" r="5" fill="#e5a738"/>
          </g>
        </svg>`;
      }
      if (t === "params") {
        /* Machined Hi-Fi rotary preamp potentiometer dial + calibrated gain notches */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <g transform="translate(766 86)">
            <circle r="68" stroke="#e5a738" stroke-opacity="0.34" stroke-width="1.4" stroke-dasharray="2 7"/>
            <path d="M-48 48 A68 68 0 1 1 48 48" stroke="#e5a738" stroke-opacity="0.54" stroke-width="2" stroke-linecap="round"/>
            <circle r="40" fill="#181512" stroke="#e5a738" stroke-opacity="0.62" stroke-width="2"/>
            <circle r="32" stroke="#f5c463" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="3 3"/>
            <line x1="0" y1="0" x2="22" y2="-24" stroke="#f5c463" stroke-width="2.6" stroke-linecap="round"/>
            <circle cx="0" cy="0" r="5" fill="#e5a738"/>
          </g>
          <g stroke="#56c2a5" stroke-opacity="0.40" stroke-width="2" stroke-linecap="round">
            <line x1="564" y1="54" x2="646" y2="54"/><line x1="564" y1="78" x2="628" y2="78"/>
            <line x1="564" y1="102" x2="656" y2="102"/><line x1="564" y1="126" x2="612" y2="126"/>
          </g>
        </svg>`;
      }
      if (t === "logs") {
        /* Glowing twin vacuum tubes + stereo Lissajous oscilloscope loop */
        return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
          <defs>
            <radialGradient id="tubeAmber" cx="50%" cy="52%" r="50%">
              <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.55"/>
              <stop offset="60%" stop-color="#ea775d" stop-opacity="0.20"/>
              <stop offset="100%" stop-color="#0f0d0b" stop-opacity="0"/>
            </radialGradient>
          </defs>
          <!-- Twin glass vacuum tubes -->
          <g transform="translate(650 20)">
            <circle cx="24" cy="64" r="44" fill="url(#tubeAmber)"/>
            <path d="M8 104 V34 A16 16 0 0 1 40 34 V104 Z" fill="#181512" fill-opacity="0.62" stroke="#e5a738" stroke-opacity="0.58" stroke-width="1.6"/>
            <rect x="4" y="104" width="40" height="14" rx="2" fill="#2a241d" stroke="#e5a738" stroke-opacity="0.55" stroke-width="1.4"/>
            <path d="M18 92 V48 L24 40 L30 48 V92" stroke="#f5c463" stroke-width="1.8" stroke-linecap="round"/>
            <circle cx="24" cy="54" r="4" fill="#ea775d"/>
          </g>
          <g transform="translate(724 20)">
            <circle cx="24" cy="64" r="44" fill="url(#tubeAmber)"/>
            <path d="M8 104 V34 A16 16 0 0 1 40 34 V104 Z" fill="#181512" fill-opacity="0.62" stroke="#e5a738" stroke-opacity="0.58" stroke-width="1.6"/>
            <rect x="4" y="104" width="40" height="14" rx="2" fill="#2a241d" stroke="#e5a738" stroke-opacity="0.55" stroke-width="1.4"/>
            <path d="M18 92 V48 L24 40 L30 48 V92" stroke="#f5c463" stroke-width="1.8" stroke-linecap="round"/>
            <circle cx="24" cy="54" r="4" fill="#ea775d"/>
          </g>
          <!-- Stereo Lissajous figure-8 oscilloscope -->
          <g transform="translate(860 82)">
            <circle r="48" stroke="#56c2a5" stroke-opacity="0.26" stroke-width="1.2"/>
            <path d="M-38 0 C-38 -36, 38 36, 38 0 C38 -36, -38 36, -38 0 Z" stroke="#56c2a5" stroke-opacity="0.68" stroke-width="1.8"/>
            <path d="M-28 0 C-28 -22, 28 22, 28 0 C28 -22, -28 22, -28 0 Z" stroke="#e5a738" stroke-opacity="0.52" stroke-width="1.3"/>
          </g>
        </svg>`;
      }
      /* overview / login: Warm vacuum-tube glow + cassette reel + calibration dB rail (pairs with spinning vinyl disc & brass tonearm) */
      return `<svg class="fx-scene-svg" viewBox="0 0 1100 240" preserveAspectRatio="xMaxYMin slice" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id="vinylGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#e5a738" stop-opacity="0.34"/>
            <stop offset="65%" stop-color="#ea775d" stop-opacity="0.12"/>
            <stop offset="100%" stop-color="#0f0d0b" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <circle cx="888" cy="54" r="145" fill="url(#vinylGlow)"/>
        <!-- Retro twin cassette / reel-to-reel deck contour -->
        <g transform="translate(612 36)" stroke="#e5a738" stroke-opacity="0.44" stroke-width="1.5">
          <rect x="0" y="0" width="156" height="84" rx="5" fill="#171411" fill-opacity="0.55"/>
          <circle cx="46" cy="42" r="22"/><circle cx="46" cy="42" r="8" stroke-dasharray="3 3"/>
          <circle cx="110" cy="42" r="22"/><circle cx="110" cy="42" r="8" stroke-dasharray="3 3"/>
          <line x1="46" y1="64" x2="110" y2="64" stroke="#56c2a5" stroke-opacity="0.62" stroke-width="1.8"/>
        </g>
        <!-- Calibrated horizontal dB scale ticks -->
        <g stroke="#e5a738" stroke-opacity="0.30" stroke-width="1.2">
          <line x1="520" y1="146" x2="820" y2="146"/>
          <line x1="540" y1="140" x2="540" y2="152"/><line x1="600" y1="142" x2="600" y2="150"/>
          <line x1="660" y1="140" x2="660" y2="152"/><line x1="720" y1="142" x2="720" y2="150"/>
          <line x1="780" y1="140" x2="780" y2="152"/>
        </g>
      </svg>`;
    }

    return "";
  }

  /* =====================================================================
     FULL-STAGE BASE WORLDS & FOREGROUND AMBIENCE
     ===================================================================== */
  function buildBaseWorldHtml(th) {
    if (th === "sky-day") {
      return `
        <div class="fx-sunbeam"></div>
        <svg class="fx-bg-svg fx-clouds" viewBox="0 0 1200 280" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="skyCloudHi" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.94"/>
              <stop offset="65%" stop-color="#d8f3ff" stop-opacity="0.64"/>
              <stop offset="100%" stop-color="#bae6fd" stop-opacity="0.22"/>
            </linearGradient>
            <linearGradient id="skyCloudMid" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.78"/>
              <stop offset="100%" stop-color="#7dd3fc" stop-opacity="0.34"/>
            </linearGradient>
          </defs>
          <path d="M0 280V170C52 142 104 148 144 172C188 112 272 104 334 154C372 102 452 90 516 144C572 114 638 118 686 160C744 102 842 94 912 146C962 102 1054 96 1122 146C1156 126 1182 132 1200 144V280H0Z" fill="url(#skyCloudHi)"/>
          <path d="M0 280V208C86 178 168 184 238 214C318 158 432 156 516 204C602 164 714 166 798 208C892 158 1008 160 1100 200C1142 182 1178 186 1200 198V280H0Z" fill="url(#skyCloudMid)"/>
          <path d="M144 172C188 112 272 104 334 154C372 102 452 90 516 144" stroke="#ffffff" stroke-opacity="0.92" stroke-width="2.2" stroke-linecap="round"/>
        </svg>`;
    }

    if (th === "paper-day") {
      return `
        <div class="fx-seal" aria-hidden="true"><span>茶</span><span>寮</span></div>
        <div class="fx-paper-frame" aria-hidden="true"></div>
        <svg class="fx-bg-svg fx-mountains" viewBox="0 0 1200 280" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="inkFar" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#685a4a" stop-opacity="0.24"/>
              <stop offset="100%" stop-color="#ede2cf" stop-opacity="0.02"/>
            </linearGradient>
            <linearGradient id="inkMid" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#1c644e" stop-opacity="0.26"/>
              <stop offset="100%" stop-color="#ede2cf" stop-opacity="0.04"/>
            </linearGradient>
          </defs>
          <path d="M0 280V154 C120 92 220 56 340 124 C460 192 580 82 730 120 C870 156 970 72 1090 114 C1140 132 1176 138 1200 148 V280Z" fill="url(#inkFar)"/>
          <path d="M0 198 Q280 172 560 190 T1200 176 V222 Q900 236 600 216 T0 230 Z" fill="rgba(250,245,235,0.58)"/>
          <path d="M0 280V188 C160 124 290 118 430 178 C580 238 730 130 890 164 C1020 192 1120 154 1200 178 V280Z" fill="url(#inkMid)"/>
        </svg>`;
    }

    if (th === "pop-day") {
      return `
        <svg class="fx-bg-svg fx-pop-art" viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <!-- Risograph 4-corner print registration crop marks -->
          <g stroke="rgba(28,25,43,0.28)" stroke-width="1.8">
            <path d="M22 36 H46 M34 24 V48"/><circle cx="34" cy="36" r="6"/>
            <path d="M1154 764 H1178 M1166 752 V776"/><circle cx="1166" cy="764" r="6"/>
          </g>
          <path d="M-20 718 L48 676 L112 718 L176 676 L240 718 L304 676 L368 718" stroke="rgba(36,80,227,0.34)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M840 742 L895 706 L950 742 L1005 706 L1060 742 L1115 706 L1170 742" stroke="rgba(255,71,108,0.36)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
          <circle cx="1152" cy="482" r="42" fill="rgba(255,212,59,0.42)" stroke="rgba(28,25,43,0.30)" stroke-width="2.5"/>
          <circle cx="1152" cy="482" r="20" fill="rgba(12,143,89,0.28)" stroke="rgba(28,25,43,0.30)" stroke-width="2"/>
        </svg>`;
    }

    if (th === "star-night") {
      return `
        <div class="fx-nebula-band"></div>
        <div class="fx-aurora-veil"></div>
        <svg class="fx-bg-svg fx-celestial-grid" viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <g stroke="#c8dcf4" stroke-opacity="0.11" stroke-width="1">
            <circle cx="600" cy="400" r="260" stroke-dasharray="3 7"/>
            <circle cx="600" cy="400" r="440" stroke-dasharray="2 8"/>
            <ellipse cx="600" cy="400" rx="560" ry="220" transform="rotate(-18 600 400)"/>
            <line x1="0" y1="400" x2="1200" y2="400" stroke-dasharray="2 10"/>
            <line x1="600" y1="0" x2="600" y2="800" stroke-dasharray="2 10"/>
          </g>
        </svg>
        <svg class="fx-bg-svg fx-astrolabe" viewBox="0 0 360 360" fill="none" aria-hidden="true">
          <circle cx="180" cy="180" r="168" stroke="#c8dcf4" stroke-width="1.15" stroke-dasharray="2 7"/>
          <circle cx="180" cy="180" r="156" stroke="#c8dcf4" stroke-width="0.65" stroke-opacity="0.55"/>
          <circle cx="180" cy="180" r="130" stroke="#5cc4ff" stroke-width="1.25" stroke-opacity="0.88"/>
          <circle cx="180" cy="180" r="92" stroke="#c8dcf4" stroke-width="1" stroke-dasharray="1.5 5"/>
          <circle cx="180" cy="180" r="54" stroke="#5cc4ff" stroke-width="0.9" stroke-opacity="0.72"/>
          <ellipse cx="180" cy="180" rx="156" ry="60" transform="rotate(-26 180 180)" stroke="#c8dcf4" stroke-width="0.95" stroke-opacity="0.68"/>
          <ellipse cx="180" cy="180" rx="130" ry="44" transform="rotate(34 180 180)" stroke="#5cc4ff" stroke-width="0.9" stroke-opacity="0.58" stroke-dasharray="4 4"/>
          <line x1="180" y1="8" x2="180" y2="352" stroke="#c8dcf4" stroke-width="0.7" stroke-opacity="0.54"/>
          <line x1="8" y1="180" x2="352" y2="180" stroke="#5cc4ff" stroke-width="0.7" stroke-opacity="0.54"/>
        </svg>
        <svg class="fx-bg-svg fx-constellation" viewBox="0 0 560 270" fill="none" aria-hidden="true">
          <polyline points="36,216 114,162 204,176 284,114 378,130 468,68 514,116" stroke="rgba(165,204,242,0.44)" stroke-width="1.15" stroke-dasharray="3 4"/>
          <polyline points="204,176 248,228 354,208 378,130" stroke="rgba(92,196,255,0.38)" stroke-width="1" stroke-dasharray="2 4"/>
          <circle cx="114" cy="162" r="7" fill="rgba(92,196,255,0.24)"/><circle cx="114" cy="162" r="3" fill="#5cc4ff"/>
          <circle cx="204" cy="176" r="9.5" fill="rgba(226,238,255,0.26)"/><circle cx="204" cy="176" r="3.4" fill="#e2eeff"/>
          <path d="M204 164v24M192 176h24" stroke="rgba(226,238,255,0.62)" stroke-width="0.9"/>
          <circle cx="468" cy="68" r="10.5" fill="rgba(226,238,255,0.28)"/><circle cx="468" cy="68" r="3.6" fill="#e2eeff"/>
          <path d="M468 54v28M454 68h28" stroke="rgba(226,238,255,0.68)" stroke-width="0.95"/>
        </svg>`;
    }

    if (th === "lacquer-night") {
      return `
        <div class="fx-lacquer-sheen"></div>
        <div class="fx-lacquer-seal" aria-hidden="true"><span>漆</span><span>绘</span></div>
        <svg class="fx-bg-svg fx-seigaiha" viewBox="0 0 680 300" preserveAspectRatio="xMaxYMax slice" fill="none" aria-hidden="true">
          <g stroke="rgba(212,175,112,0.28)" stroke-width="1.2">
            <path d="M250 300 A96 96 0 0 1 442 300"/><path d="M278 300 A68 68 0 0 1 414 300"/><path d="M306 300 A40 40 0 0 1 386 300"/>
            <path d="M410 300 A96 96 0 0 1 602 300"/><path d="M438 300 A68 68 0 0 1 574 300"/><path d="M466 300 A40 40 0 0 1 546 300"/>
            <path d="M330 232 A96 96 0 0 1 522 232"/><path d="M358 232 A68 68 0 0 1 494 232"/>
          </g>
          <g stroke="rgba(226,90,112,0.32)" stroke-width="1.2">
            <path d="M90 300 A96 96 0 0 1 282 300"/><path d="M118 300 A68 68 0 0 1 254 300"/>
            <path d="M170 232 A96 96 0 0 1 362 232"/>
          </g>
        </svg>`;
    }

    if (th === "vinyl-night") {
      return `
        <div class="fx-vinyl-disc"></div>
        <svg class="fx-bg-svg fx-vinyl-arm" viewBox="0 0 160 160" fill="none" aria-hidden="true">
          <circle cx="128" cy="24" r="16" fill="#181512" stroke="rgba(229,167,56,0.68)" stroke-width="1.8"/>
          <circle cx="128" cy="24" r="7" fill="rgba(229,167,56,0.44)" stroke="rgba(245,202,118,0.82)" stroke-width="1.2"/>
          <rect x="133" y="4" width="12" height="14" rx="2" transform="rotate(32 133 4)" fill="#2a241d" stroke="rgba(229,167,56,0.56)" stroke-width="1.2"/>
          <path d="M124 34 C112 66, 98 84, 72 108 L56 122" stroke="rgba(245,202,118,0.78)" stroke-width="3.4" stroke-linecap="round"/>
          <rect x="40" y="118" width="22" height="10" rx="2" transform="rotate(-38 40 118)" fill="#29231c" stroke="rgba(229,167,56,0.82)" stroke-width="1.5"/>
          <circle cx="44" cy="130" r="2.8" fill="#ea775d"/>
          <circle cx="44" cy="130" r="7" fill="rgba(234,119,93,0.34)"/>
        </svg>
        <svg class="fx-bg-svg fx-vinyl-wave" viewBox="0 0 1200 210" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden="true">
          <line x1="0" y1="142" x2="1200" y2="142" stroke="rgba(229,167,56,0.18)" stroke-width="1" stroke-dasharray="2 10"/>
          <path d="M0 132 Q120 64 240 126 T480 112 T720 130 T960 88 T1200 124" stroke="rgba(229,167,56,0.34)" stroke-width="2"/>
          <path d="M0 156 Q150 96 300 146 T600 132 T900 152 T1200 138" stroke="rgba(86,194,165,0.28)" stroke-width="1.6"/>
        </svg>`;
    }

    return "";
  }

  function buildForegroundHtml(th, compact) {
    if (th === "sky-day") {
      return compact
        ? `<span class="fx-bubble" style="--bx:12%;--bs:22px;--bd:11s;--bdelay:-2s;--bdrift:14px"></span>
           <span class="fx-bubble" style="--bx:38%;--bs:14px;--bd:9s;--bdelay:-5.5s;--bdrift:-12px"></span>
           <span class="fx-bubble" style="--bx:74%;--bs:19px;--bd:12s;--bdelay:-3.8s;--bdrift:16px"></span>
           <span class="fx-bubble" style="--bx:90%;--bs:24px;--bd:10.5s;--bdelay:-7.5s;--bdrift:-14px"></span>`
        : `<span class="fx-bubble" style="--bx:18%;--bs:22px;--bd:11.5s;--bdelay:-1.5s;--bdrift:14px"></span>
           <span class="fx-bubble" style="--bx:34%;--bs:14px;--bd:9.4s;--bdelay:-5.4s;--bdrift:-12px"></span>
           <span class="fx-bubble" style="--bx:58%;--bs:18px;--bd:12.4s;--bdelay:-8.2s;--bdrift:12px"></span>
           <span class="fx-bubble" style="--bx:79%;--bs:21px;--bd:10.6s;--bdelay:-3.1s;--bdrift:-14px"></span>
           <span class="fx-bubble" style="--bx:93%;--bs:26px;--bd:13.2s;--bdelay:-2.2s;--bdrift:-16px"></span>`;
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
           <span class="fx-star fx-star-alt" style="--sx:84%;--sy:22%;--ss:11px;--sd:4.0s;--sdelay:-2.4s">✦</span>
           <span class="fx-star" style="--sx:76%;--sy:78%;--ss:11px;--sd:3.5s;--sdelay:-0.5s">✦</span>`
        : `<span class="fx-meteor" style="--my:10%;--mx:-6%;--md:7.4s;--mdelay:0.6s"></span>
           <span class="fx-meteor" style="--my:26%;--mx:-12%;--md:10.6s;--mdelay:4.4s"></span>
           <span class="fx-star" style="--sx:24%;--sy:15%;--ss:12px;--sd:3.2s;--sdelay:-0.8s">✦</span>
           <span class="fx-star fx-star-alt" style="--sx:88%;--sy:14%;--ss:11px;--sd:3.8s;--sdelay:-2.1s">✦</span>
           <span class="fx-star" style="--sx:93%;--sy:48%;--ss:13px;--sd:4.2s;--sdelay:-1.4s">✦</span>
           <span class="fx-star fx-star-alt" style="--sx:82%;--sy:80%;--ss:11px;--sd:3.4s;--sdelay:-0.4s">✦</span>`;
    }
    return "";
  }

  function renderThemeFx(id, opts) {
    const bg = document.getElementById("themeFxBg");
    const fg = document.getElementById("themeFx");
    if (!bg || !fg) return;
    const th = normalizeTheme(id);
    const compact = Boolean(opts && opts.compact);
    const tab = (opts && opts.tab) ? opts.tab : (compact ? "overview" : activeTabId);

    activeThemeId = th;
    activeCompact = compact;
    activeTabId = tab;

    bg.innerHTML = `
      ${buildBaseWorldHtml(th)}
      <div class="fx-scene-stage" id="fxSceneStage" data-scene-tab="${tab}">${buildTabSceneSvg(th, tab)}</div>
    `;
    fg.innerHTML = buildForegroundHtml(th, compact);
  }

  /* Smoothly swaps ONLY the tab-reactive horizon scene on tab change (zero flicker on base/ambient) */
  function setSceneTab(tab) {
    const nextTab = String(tab || "overview");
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

  /* ── Suppress Transitions Briefly for Non-ViewTransition Theme Swaps ── */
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

  function renderThemePickerHtml(currentTheme) {
    const cur = normalizeTheme(currentTheme);
    const chip = (t) => `
      <button type="button" class="theme-chip ${t.id === cur ? "active" : ""}" aria-pressed="${t.id === cur ? "true" : "false"}" title="${t.name}（${t.desc}）" onclick="setTheme('${t.id}', event)">
        <span class="swatch ${t.swatch}" aria-hidden="true"></span>
        <span class="truncate">${t.name}</span>
      </button>`;
    const dayChips = THEMES.filter((t) => t.mode === "day").map(chip).join("");
    const nightChips = THEMES.filter((t) => t.mode === "night").map(chip).join("");
    const dayIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41"/></svg>`;
    const nightIcon = `<svg aria-hidden="true" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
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
    setSceneTab,
    renderThemePickerHtml,
    spawnThemeSwitchBurst,
    transitionTheme
  };
})(window);
