/* =====================================================================
   agentplatform2api · 8-Theme Offline Bespoke SVG Icon Library (Zero CDN)
   Matches 8 Material Themes across Nav, Page Titles, Sheet & Card Slots
   ===================================================================== */
(function (global) {
  "use strict";

  const ICONS = {
    /* 1) 晴空汽水: rounded liquid strokes + translucent aqua wash + white optical specular glints */
    "sky-day": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="3" width="8" height="8" rx="3" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.8"/>
        <circle cx="17" cy="7" r="4" fill="rgba(16,185,129,0.20)" stroke="currentColor" stroke-width="1.8"/>
        <rect x="3" y="13" width="8" height="8" rx="3" fill="rgba(14,165,233,0.12)" stroke="currentColor" stroke-width="1.8"/>
        <rect x="13" y="13" width="8" height="8" rx="4" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M5 5.5c1-0.6 2.2-0.6 3 0" stroke="#ffffff" stroke-width="1.2" stroke-linecap="round"/>
        <circle cx="15.8" cy="5.6" r="0.9" fill="#ffffff"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 9c0-2.5 2-4 5-4h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M15 3l3 2-3 2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20 15c0 2.5-2 4-5 4H7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M9 17l-3 2 3 2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="10.5" cy="9" r="2.1" fill="rgba(14,165,233,0.24)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="14.5" cy="14" r="1.4" fill="rgba(16,185,129,0.30)" stroke="currentColor" stroke-width="1.5"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="5" width="18" height="4" rx="2" fill="rgba(14,165,233,0.14)" stroke="currentColor" stroke-width="1.7"/>
        <circle cx="9" cy="7" r="2.7" fill="#ffffff" stroke="currentColor" stroke-width="1.8"/>
        <rect x="3" y="15" width="18" height="4" rx="2" fill="rgba(16,185,129,0.16)" stroke="currentColor" stroke-width="1.7"/>
        <circle cx="15.5" cy="17" r="2.7" fill="#ffffff" stroke="currentColor" stroke-width="1.8"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4" width="17" height="16" rx="4.5" fill="rgba(14,165,233,0.14)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M7.5 9.5l3 2.5-3 2.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12.5 14.5h4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M6.5 6.3h6" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round" opacity="0.85"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="11.5" cy="12.5" r="7.5" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M8.5 9c1.2-1.4 3.4-1.6 4.8-0.6" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="18.5" cy="5.5" r="2.5" fill="rgba(16,185,129,0.28)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M8 14.5l2.2-2.2 2.1 1.7 2.8-3.3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.2c3.2 2 5.6 2.7 7 3v5.4c0 4.6-2.9 7.8-7 9.2-4.1-1.4-7-4.6-7-9.2V6.2c1.4-0.3 3.8-1 7-3z" fill="rgba(16,185,129,0.18)" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
        <path d="M7.8 12.4h2l1.4-2.8 2 5.4 1.3-2.6h1.7" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M8 6.4c1.2-0.4 2.4-0.9 3.6-1.5" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M9.5 3.5h5v3l4.2 8.8c0.8 1.8-0.4 4.2-2.4 4.7H7.7c-2-0.5-3.2-2.9-2.4-4.7L9.5 6.5v-3z" fill="rgba(14,165,233,0.16)" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
        <path d="M8.5 3.5h7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M7.2 14.2c2.2 1 5.6-1 9.6 0.4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="10.5" cy="17" r="1.1" fill="#10B981"/>
        <circle cx="14" cy="11.5" r="0.9" fill="currentColor"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="11" width="4" height="9" rx="2" fill="rgba(14,165,233,0.22)" stroke="currentColor" stroke-width="1.7"/>
        <rect x="10" y="5" width="4" height="15" rx="2" fill="rgba(16,185,129,0.24)" stroke="currentColor" stroke-width="1.7"/>
        <rect x="16" y="8.5" width="4" height="11.5" rx="2" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.7"/>
        <circle cx="12" cy="7.5" r="0.9" fill="#ffffff"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8" cy="12" r="4.5" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.8"/>
        <circle cx="7.2" cy="11.2" r="1.2" fill="#ffffff"/>
        <path d="M12.5 12H21" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M17.5 12v3.2M20 12v2.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(14,165,233,0.16)" stroke="currentColor" stroke-width="1.8"/>
        <circle cx="9.2" cy="9.5" r="1.2" fill="currentColor"/>
        <circle cx="14.8" cy="10.2" r="1" fill="#10B981"/>
        <circle cx="11.8" cy="15.2" r="1.3" fill="currentColor"/>
        <path d="M7.2 7.2c1.4-1.3 3.2-1.8 5-1.5" stroke="#ffffff" stroke-width="1.3" stroke-linecap="round"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.5l2.3 5.5L20 11.3l-5.7 2.3L12 19.2l-2.3-5.6L4 11.3 9.7 9 12 3.5z" fill="rgba(14,165,233,0.18)" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>
        <circle cx="18.2" cy="5.5" r="1.4" fill="rgba(16,185,129,0.35)" stroke="currentColor" stroke-width="1.2"/>
        <circle cx="6.2" cy="18.2" r="1.1" fill="currentColor"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="4.5" width="18" height="15" rx="4" fill="rgba(14,165,233,0.14)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M3.5 8.8h17" stroke="currentColor" stroke-width="1.4" opacity="0.5"/>
        <path d="M7.5 12l2.7 2.1-2.7 2.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12.2 16.2h4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        <circle cx="6.2" cy="6.6" r="0.8" fill="#10B981"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.2" y="4" width="17.6" height="16" rx="4" fill="rgba(14,165,233,0.15)" stroke="currentColor" stroke-width="1.8"/>
        <circle cx="8.8" cy="9.2" r="1.7" fill="rgba(16,185,129,0.32)" stroke="currentColor" stroke-width="1.4"/>
        <path d="M4.5 17.6l4.6-4.4 3.2 2.8 3.5-3.8 3.8 4.4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M6.4 6.2h4.2" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round" opacity="0.85"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.4" fill="rgba(14,165,233,0.15)" stroke="currentColor" stroke-width="1.8"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.4" stroke="currentColor" stroke-width="1.5"/>
        <path d="M3.8 12h16.4M5.4 8.2h13.2M5.4 15.8h13.2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <circle cx="15.8" cy="8.2" r="1.3" fill="#10B981"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.5" y="6.5" width="11" height="11" rx="2.8" fill="rgba(16,185,129,0.18)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 3.5l-4.2 4.2M16.3 4.2v3.5h3.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" opacity="0.72"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="4.5" fill="rgba(14,165,233,0.14)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M6.2 12.2h3l1.6-3.6 2.3 6.8 1.6-3.2h3.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(16,185,129,0.20)" stroke="currentColor" stroke-width="1.8"/>
        <path d="M8.4 12.2l2.4 2.5 5-5.2" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M8.5 6.8c1.2-0.7 2.6-1 4-0.8" stroke="#ffffff" stroke-width="1.1" stroke-linecap="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19.2 9.5A7.5 7.5 0 0 0 6.5 7L4.8 8.7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M19.5 4.8v4.8h-4.8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M4.8 14.5A7.5 7.5 0 0 0 17.5 17l1.7-1.7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="2.2" fill="rgba(14,165,233,0.25)" stroke="currentColor" stroke-width="1.4"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.8l8.2 14.5c0.6 1.1-0.2 2.4-1.5 2.4H5.3c-1.3 0-2.1-1.3-1.5-2.4L12 3.8z" fill="rgba(225,29,72,0.14)" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
        <path d="M12 9.6v4.6M12 17v0.4" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>
      </svg>`
    },

    /* 2) 宣纸茶寮 (白天护眼): Song-dynasty woodblock hairline, scholar chops, abacus & bamboo slips */
    "paper-day": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="3.5" width="17" height="17" rx="2" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M12 3.5v17M3.5 12h17" stroke="currentColor" stroke-width="1.3" opacity="0.65"/>
        <rect x="5.8" y="5.8" width="4" height="4" rx="0.6" fill="#AD4A41"/>
        <path d="M14.5 7.5h3.5M6 16h3.5M14.5 16h3.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 9h16M4 15h16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <path d="M8 6.5v11M16 6.5v11" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="12" cy="9" r="1.4" fill="#AD4A41"/>
        <circle cx="12" cy="15" r="1.4" fill="currentColor"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4" width="17" height="16" rx="1.8" fill="rgba(42,102,82,0.07)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M8 4v16M16 4v16" stroke="currentColor" stroke-width="1.4"/>
        <rect x="5.8" y="8" width="4.4" height="2.8" rx="0.8" fill="#EFE9DC" stroke="currentColor" stroke-width="1.5"/>
        <rect x="13.8" y="13" width="4.4" height="2.8" rx="0.8" fill="#AD4A41"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="5" y="3.5" width="14" height="17" rx="1.5" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M3.5 5.5h17M3.5 18.5h17" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
        <path d="M8.5 8.5v7M12 8.5v7M15.5 8.5v4.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <rect x="14.5" y="14.5" width="2" height="2" fill="#AD4A41"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="3.5" width="17" height="17" rx="2" fill="#AD4A41"/>
        <path d="M7.2 7.5h9.6M7.2 12h4.2M14.2 10v6.5M7.5 16.5h9.2" stroke="#EFE9DC" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="9.2" cy="14.5" r="0.9" fill="#EFE9DC"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.4" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="5.4" stroke="currentColor" stroke-width="1.1" stroke-dasharray="1.5 2"/>
        <path d="M12 2.8v1.6M12 19.6v1.6M2.8 12h1.6M19.6 12h1.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        <path d="M8.2 12.2h2.1l1.2-2.5 1.4 4.6 1.2-2.1h1.7" stroke="#AD4A41" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="12.5" width="16" height="7" rx="2" fill="rgba(42,102,82,0.12)" stroke="currentColor" stroke-width="1.6"/>
        <ellipse cx="11" cy="16" rx="4.5" ry="1.6" fill="currentColor" opacity="0.8"/>
        <path d="M12 10.5c0-2 2-2.5 2-4.2 0-1.2-1-2-2-2.8M15.8 10c0-1.5 1.4-2 1.4-3.3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <circle cx="17.5" cy="16" r="1" fill="#AD4A41"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 19.5h16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <rect x="5.5" y="11" width="3" height="8.5" rx="0.6" fill="rgba(42,102,82,0.15)" stroke="currentColor" stroke-width="1.5"/>
        <rect x="10.5" y="5" width="3" height="14.5" rx="0.6" fill="rgba(42,102,82,0.28)" stroke="currentColor" stroke-width="1.5"/>
        <rect x="15.5" y="8" width="3" height="11.5" rx="0.6" fill="rgba(42,102,82,0.15)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M5.5 15h3M10.5 10h3M10.5 15h3M15.5 13.5h3" stroke="#EFE9DC" stroke-width="1"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8" cy="12" r="4.5" fill="rgba(42,102,82,0.12)" stroke="currentColor" stroke-width="1.6"/>
        <rect x="6.5" y="10.5" width="3" height="3" rx="0.4" stroke="currentColor" stroke-width="1.3"/>
        <path d="M12.5 12h8.2M17 12v3M19.8 12v2.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="rgba(42,102,82,0.10)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="5" stroke="currentColor" stroke-width="1.1"/>
        <path d="M12 8.5L15.5 12 12 15.5 8.5 12 12 8.5z" fill="rgba(173,74,65,0.2)" stroke="#AD4A41" stroke-width="1.3"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M5 19c1.5-6.5 6-11.5 13.5-14-1.2 7-5.5 12-13.5 14z" fill="rgba(42,102,82,0.14)" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>
        <path d="M6.5 17.5C9.8 14 13 10.5 17 6.8" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
        <circle cx="16.5" cy="16.5" r="1.4" fill="#AD4A41"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="1.6" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <rect x="5.3" y="6.3" width="13.4" height="11.4" rx="0.8" stroke="currentColor" stroke-width="0.9" opacity="0.55"/>
        <path d="M7.8 10l2.5 2-2.5 2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12 14h4.2" stroke="#AD4A41" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4" width="17" height="16" rx="1.8" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="8.6" cy="9" r="1.5" fill="#AD4A41"/>
        <path d="M4.6 17.5l4.4-4.6 3.1 2.7 3.6-4.1 3.7 4.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="currentColor" stroke-width="1.35"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="currentColor" stroke-width="1.25" stroke-linecap="round"/>
        <circle cx="15.4" cy="8.4" r="1.2" fill="#AD4A41"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="1.4" fill="rgba(42,102,82,0.10)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="#AD4A41" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="4" width="16" height="16" rx="1.8" fill="rgba(42,102,82,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M6.5 12.2h2.8l1.6-3.4 2.2 6.4 1.6-3h2.8" stroke="#AD4A41" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="4" width="16" height="16" rx="2" fill="rgba(42,102,82,0.12)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M8.2 12.4l2.5 2.4 5-5.2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19 9.5A7.2 7.2 0 0 0 6.8 7L5 8.8M19.2 5v4.5h-4.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5 14.5A7.2 7.2 0 0 0 17.2 17L19 15.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="1.4" fill="#AD4A41"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="4" width="16" height="16" rx="2" fill="rgba(173,74,65,0.12)" stroke="#AD4A41" stroke-width="1.6"/>
        <path d="M12 8.2v4.6M12 15.8v0.4" stroke="#AD4A41" stroke-width="1.8" stroke-linecap="round"/>
      </svg>`
    },

    /* 3) 潮玩波普: Bold 2px #1A1726 ink outlines + saturated pop-yellow / cobalt / coral / mint block fills */
    "pop-day": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="3" width="8" height="8" rx="1.6" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <rect x="13" y="3" width="8" height="8" rx="1.6" fill="#2450E3" stroke="#1A1726" stroke-width="2"/>
        <rect x="3" y="13" width="8" height="8" rx="1.6" fill="#34D399" stroke="#1A1726" stroke-width="2"/>
        <rect x="13" y="13" width="8" height="8" rx="1.6" fill="#FF476C" stroke="#1A1726" stroke-width="2"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="6" width="11" height="5.5" rx="1.5" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <path d="M15 8.8h4.5M17.5 6.5l2.5 2.3-2.5 2.3" stroke="#1A1726" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="9" y="12.8" width="11" height="5.5" rx="1.5" fill="#2450E3" stroke="#1A1726" stroke-width="2"/>
        <path d="M9 15.5H4.5M6.5 13.2L4 15.5l2.5 2.3" stroke="#1A1726" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M6 4v16M12 4v16M18 4v16" stroke="#1A1726" stroke-width="2" stroke-linecap="round"/>
        <rect x="3.5" y="13" width="5" height="4.5" rx="1" fill="#34D399" stroke="#1A1726" stroke-width="2"/>
        <rect x="9.5" y="6.5" width="5" height="4.5" rx="1" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <rect x="15.5" y="11" width="5" height="4.5" rx="1" fill="#FF476C" stroke="#1A1726" stroke-width="2"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="4" width="18" height="14" rx="2.5" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <path d="M7.5 18l-1.5 3 4.2-3" fill="#FFD43B" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
        <path d="M7.5 9l3 2-3 2" stroke="#1A1726" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12.5 13h4" stroke="#2450E3" stroke-width="2.2" stroke-linecap="round"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 2.8l2.5 5 5.5 0.8-4 3.9 1 5.5-5-2.6-5 2.6 1-5.5-4-3.9 5.5-0.8 2.5-5z" fill="#FFD43B" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
        <circle cx="12" cy="11.5" r="2.2" fill="#2450E3"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3l7.5 3.2v5.6c0 4.5-3 7.7-7.5 9.2-4.5-1.5-7.5-4.7-7.5-9.2V6.2L12 3z" fill="#34D399" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
        <path d="M7.5 12h2.2l1.4-3 1.8 6 1.5-3h2.1" stroke="#1A1726" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="13.5,3 4.5,13.5 11.5,13.5 10,21 19.5,10 12.5,10" fill="#FFD43B" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="11" width="4.8" height="9.5" rx="1" fill="#34D399" stroke="#1A1726" stroke-width="2"/>
        <rect x="9.6" y="4.5" width="4.8" height="16" rx="1" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <rect x="15.7" y="8" width="4.8" height="12.5" rx="1" fill="#2450E3" stroke="#1A1726" stroke-width="2"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8" cy="12" r="4.8" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <circle cx="8" cy="12" r="1.4" fill="#1A1726"/>
        <path d="M12.8 12h8" stroke="#1A1726" stroke-width="2.2" stroke-linecap="round"/>
        <path d="M16.8 12v3.8M19.8 12v2.8" stroke="#2450E3" stroke-width="2.2" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="#FF476C" stroke="#1A1726" stroke-width="2"/>
        <circle cx="12" cy="12" r="3.2" fill="#FFF5CE" stroke="#1A1726" stroke-width="1.8"/>
        <circle cx="7.5" cy="8.5" r="1.1" fill="#FFD43B"/>
        <circle cx="16.5" cy="15" r="1.1" fill="#FFD43B"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M9 17.5h6M10 20.5h4" stroke="#1A1726" stroke-width="2" stroke-linecap="round"/>
        <path d="M7.5 11.5a4.5 4.5 0 1 1 9 0c0 1.7-0.9 2.7-1.6 3.5-0.4 0.5-0.6 1-0.6 1.5H9.7c0-0.5-0.2-1-0.6-1.5-0.7-0.8-1.6-1.8-1.6-3.5z" fill="#FFD43B" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
        <path d="M12 3.2v1.2M4.5 6.5l1.1 1M19.5 6.5l-1.1 1" stroke="#2450E3" stroke-width="2" stroke-linecap="round"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="4.5" width="18" height="15" rx="2" fill="#2450E3" stroke="#1A1726" stroke-width="2"/>
        <path d="M7.2 10l3 2.2-3 2.2" stroke="#FFD43B" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12 14.5h4.5" stroke="#ffffff" stroke-width="2.1" stroke-linecap="round"/>
        <circle cx="17.5" cy="7.5" r="1" fill="#FF476C"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="4" width="18" height="16" rx="2.2" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <circle cx="8.6" cy="9" r="1.8" fill="#FF476C" stroke="#1A1726" stroke-width="1.6"/>
        <path d="M3.8 18.8l5-5.2 3.2 2.8 3.6-4.2 4.6 5.4V18.8z" fill="#34D399" stroke="#1A1726" stroke-width="1.8" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="#34D399" stroke="#1A1726" stroke-width="2"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" fill="#FFD43B" fill-opacity="0.55" stroke="#1A1726" stroke-width="1.8"/>
        <path d="M3.8 12h16.4" stroke="#1A1726" stroke-width="2"/>
        <circle cx="15.8" cy="8.2" r="1.5" fill="#2450E3"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="7" y="7" width="10" height="10" rx="1.6" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <path d="M3.2 3.2l4.4 4.4M7.8 3.8v4h-4" stroke="#2450E3" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.8 20.8l-4.4-4.4M16.2 20.2v-4h4" stroke="#FF476C" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="4.5" width="18" height="15" rx="2.5" fill="#FFFFFF" stroke="#1A1726" stroke-width="2"/>
        <path d="M6 12.2h3l1.5-3.6 2.2 6.8 1.6-3.2H18" stroke="#2450E3" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="#34D399" stroke="#1A1726" stroke-width="2"/>
        <path d="M8.4 12.2l2.4 2.5 5-5.2" stroke="#1A1726" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="#FFD43B" stroke="#1A1726" stroke-width="2"/>
        <path d="M16 9.5a4.5 4.5 0 0 0-7.6-1M8 14.5a4.5 4.5 0 0 0 7.6 1" stroke="#1A1726" stroke-width="2" stroke-linecap="round"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.8l8.2 15H3.8L12 3.8z" fill="#FF476C" stroke="#1A1726" stroke-width="2" stroke-linejoin="round"/>
        <path d="M12 9.8v4.2M12 16.5v0.3" stroke="#ffffff" stroke-width="2.1" stroke-linecap="round"/>
      </svg>`
    },

    /* 4) 极夜星图: Razor 1.4-1.5px ice-cyan (#56CCF2) & silver-blue (#94B8E6) + mint (#5EEAD4) star dots, ZERO warm gold */
    "star-night": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" stroke="currentColor" stroke-width="1.5"/>
        <ellipse cx="12" cy="12" rx="8" ry="3.2" transform="rotate(-24 12 12)" stroke="#5EEAD4" stroke-width="1.3"/>
        <path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <circle cx="12" cy="12" r="1.6" fill="currentColor"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="6.5" cy="15.5" r="2" fill="#5EEAD4"/>
        <circle cx="17.5" cy="8.5" r="2" fill="currentColor"/>
        <path d="M6.5 15.5C8 8.5 12 6.5 17.5 8.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        <path d="M17.5 8.5C16 15.5 12 17.5 6.5 15.5" stroke="#94B8E6" stroke-width="1.3" stroke-dasharray="2 2"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M3.5 7.5h17M3.5 16.5h17" stroke="#94B8E6" stroke-width="1.4" stroke-linecap="round"/>
        <polygon points="9,4.2 12.2,7.5 9,10.8 5.8,7.5" fill="#0C172B" stroke="currentColor" stroke-width="1.6"/>
        <polygon points="15,13.2 18.2,16.5 15,19.8 11.8,16.5" fill="#0C172B" stroke="#5EEAD4" stroke-width="1.6"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M7 4H4.2v3M17 4h2.8v3M7 20H4.2v-3M17 20h2.8v-3" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M6 12h3.2l1.6-3.5 2.4 7 1.6-3.5H18" stroke="#5EEAD4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" stroke="#94B8E6" stroke-width="1.2" stroke-dasharray="1.5 2.5"/>
        <path d="M12 4.5L13.8 10.2 19.5 12 13.8 13.8 12 19.5 10.2 13.8 4.5 12 10.2 10.2 12 4.5z" fill="rgba(86,204,242,0.18)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="1.2" fill="#5EEAD4"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3 19.5,6.5 19.5,13.8 12,20.5 4.5,13.8 4.5,6.5" fill="rgba(86,204,242,0.10)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M7.5 11.8h2l1.4-2.8 2 5.4 1.3-2.6h2.2" stroke="#5EEAD4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(30 12 12)" stroke="currentColor" stroke-width="1.4"/>
        <ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(-30 12 12)" stroke="#94B8E6" stroke-width="1.4"/>
        <circle cx="12" cy="12" r="2.2" fill="#5EEAD4"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 19.5h16M4 4.5v15" stroke="#94B8E6" stroke-width="1.3" stroke-linecap="round"/>
        <path d="M6.5 15.5l4-4 3.5 2 4.5-6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="6.5" cy="15.5" r="1.4" fill="#5EEAD4"/>
        <circle cx="10.5" cy="11.5" r="1.4" fill="currentColor"/>
        <circle cx="14" cy="13.5" r="1.4" fill="currentColor"/>
        <circle cx="18.5" cy="7.5" r="1.6" fill="#5EEAD4"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="8,7.2 12.8,12 8,16.8 3.2,12" fill="rgba(86,204,242,0.12)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <circle cx="8" cy="12" r="1.1" fill="#5EEAD4"/>
        <path d="M12.8 12H20.8M17 12v3.2M19.6 12v2.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="7.8" stroke="currentColor" stroke-width="1.5"/>
        <path d="M14.5 6.8a5.5 5.5 0 0 0 0 10.4 5.8 5.8 0 0 1 0-10.4z" fill="rgba(94,234,212,0.22)" stroke="#5EEAD4" stroke-width="1.3"/>
        <circle cx="16" cy="9" r="1" fill="#5EEAD4"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3.5 19.5,12 12,20.5 4.5,12" fill="rgba(86,204,242,0.10)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <polygon points="12,7.5 15.8,12 12,16.5 8.2,12" stroke="#5EEAD4" stroke-width="1.2" stroke-linejoin="round"/>
        <path d="M12 3.5v17M4.5 12h15" stroke="#94B8E6" stroke-width="0.9" opacity="0.6"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M7.5 5H4.2v3.2M16.5 5h3.3v3.2M7.5 19H4.2v-3.2M16.5 19h3.3v-3.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M8 9.8l2.8 2.2-2.8 2.2" stroke="#5EEAD4" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12.5 14.2h4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.2" width="17" height="15.6" rx="2.2" fill="rgba(86,204,242,0.08)" stroke="currentColor" stroke-width="1.5"/>
        <circle cx="8.6" cy="9.2" r="1.5" fill="#5EEAD4"/>
        <path d="M4.6 17.4l4.5-4.4 3 2.6 3.7-4.1 3.6 4.4" stroke="#94B8E6" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" stroke="currentColor" stroke-width="1.5"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="#94B8E6" stroke-width="1.35"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="#94B8E6" stroke-width="1.2" stroke-linecap="round"/>
        <circle cx="15.8" cy="8.3" r="1.3" fill="#5EEAD4"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="1.6" fill="rgba(86,204,242,0.10)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="#5EEAD4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="#5EEAD4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M6.5 4.5H4v3M17.5 4.5H20v3M6.5 19.5H4v-3M17.5 19.5H20v-3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <path d="M6.2 12h2.8l1.6-3.5 2.2 6.8 1.7-3.3h3.3" stroke="#5EEAD4" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" stroke="currentColor" stroke-width="1.5"/>
        <path d="M8.5 12.2l2.3 2.4 4.8-5" stroke="#5EEAD4" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M18.8 9.2A7.2 7.2 0 0 0 6.5 7l-1.7 1.7M19 4.8v4.5h-4.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5.2 14.8A7.2 7.2 0 0 0 17.5 17l1.7-1.7" stroke="#94B8E6" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="1.4" fill="#5EEAD4"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3.8 20.2,12 12,20.2 3.8,12" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M12 8.5v4.2M12 15.3v0.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
      </svg>`
    },

    /* 5) 黑漆绯金: Authentic Chinese Ming/Qing antique gold (#D4AF70 / #F2D59B) + crimson lacquer (#D85D87), ZERO Japanese motifs */
    "lacquer-night": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 4c2 0 3.2 1.2 3.5 2.5C16.8 6.8 20 8 20 12s-3.2 5.2-4.5 5.5C15.2 18.8 14 20 12 20s-3.2-1.2-3.5-2.5C7.2 17.2 4 16 4 12s3.2-5.2 4.5-5.5C8.8 5.2 10 4 12 4z" fill="rgba(216,93,135,0.18)" stroke="currentColor" stroke-width="1.5"/>
        <polygon points="12,8.5 15.5,12 12,15.5 8.5,12" stroke="#F2D59B" stroke-width="1.3"/>
        <circle cx="12" cy="12" r="1.1" fill="#D85D87"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="6.5" width="9" height="9" rx="1.6" transform="rotate(45 8.5 11)" fill="rgba(216,93,135,0.16)" stroke="currentColor" stroke-width="1.5"/>
        <rect x="11" y="8.5" width="9" height="9" rx="1.6" transform="rotate(45 15.5 13)" stroke="#F2D59B" stroke-width="1.5"/>
        <circle cx="12" cy="12" r="1.2" fill="#D85D87"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4.5 7.5h15M4.5 16.5h15" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <polygon points="9.5,4.8 12.2,7.5 9.5,10.2 6.8,7.5" fill="#D85D87" stroke="#F2D59B" stroke-width="1.2"/>
        <polygon points="14.5,13.8 17.2,16.5 14.5,19.2 11.8,16.5" fill="#1A1014" stroke="currentColor" stroke-width="1.4"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="4" width="16" height="16" rx="2" fill="rgba(216,93,135,0.12)" stroke="currentColor" stroke-width="1.5"/>
        <rect x="6" y="6" width="12" height="12" rx="1" stroke="currentColor" stroke-width="0.9" opacity="0.55"/>
        <path d="M8.5 9.8h7M8.5 12.8h5M8.5 15.5h3" stroke="#F2D59B" stroke-width="1.4" stroke-linecap="round"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3 15.5,8.5 21,12 15.5,15.5 12,21 8.5,15.5 3,12 8.5,8.5" fill="rgba(216,93,135,0.22)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="2.6" fill="#D85D87" stroke="#F2D59B" stroke-width="1.2"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="rgba(216,93,135,0.14)" stroke="currentColor" stroke-width="1.5"/>
        <circle cx="12" cy="12" r="5.6" stroke="#F2D59B" stroke-width="1" stroke-dasharray="2 1.8"/>
        <path d="M8.2 12.2h2l1.2-2.6 1.6 5.2 1.2-2.6h1.7" stroke="#D85D87" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3.5 20.5,12 12,20.5 3.5,12" fill="rgba(216,93,135,0.16)" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
        <polygon points="12,7.2 16.8,12 12,16.8 7.2,12" stroke="#F2D59B" stroke-width="1.3" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="1.5" fill="#F2D59B"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 19.5h16" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <rect x="5.2" y="11" width="3.4" height="8.5" rx="0.8" fill="rgba(216,93,135,0.35)" stroke="currentColor" stroke-width="1.4"/>
        <rect x="10.3" y="5.5" width="3.4" height="14" rx="0.8" fill="rgba(216,93,135,0.65)" stroke="#F2D59B" stroke-width="1.4"/>
        <rect x="15.4" y="8.5" width="3.4" height="11" rx="0.8" fill="rgba(216,93,135,0.40)" stroke="currentColor" stroke-width="1.4"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8" cy="12" r="4.4" fill="rgba(216,93,135,0.16)" stroke="currentColor" stroke-width="1.5"/>
        <polygon points="8,9.8 10.2,12 8,14.2 5.8,12" stroke="#F2D59B" stroke-width="1.2"/>
        <path d="M12.4 12h8.2M17 12v3M19.8 12v2.2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="rgba(216,93,135,0.18)" stroke="currentColor" stroke-width="1.5"/>
        <circle cx="12" cy="12" r="5.2" stroke="currentColor" stroke-width="1" opacity="0.7"/>
        <path d="M12 8c1.1 1.6 2.4 2.9 4 4-1.6 1.1-2.9 2.4-4 4-1.1-1.6-2.4-2.9-4-4 1.6-1.1 2.9-2.4 4-4z" fill="#D85D87" stroke="#F2D59B" stroke-width="1.1"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 4c3 3 4.5 6 4.5 9a4.5 4.5 0 0 1-9 0c0-3 1.5-6 4.5-9z" fill="rgba(216,93,135,0.18)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M6.5 14.5c2 2.5 4 3.5 5.5 3.5s3.5-1 5.5-3.5" stroke="#F2D59B" stroke-width="1.4" stroke-linecap="round"/>
        <circle cx="12" cy="11.5" r="1.2" fill="#F2D59B"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="2" fill="rgba(216,93,135,0.10)" stroke="currentColor" stroke-width="1.5"/>
        <rect x="5.4" y="6.4" width="13.2" height="11.2" rx="1" stroke="#F2D59B" stroke-width="0.9" opacity="0.5"/>
        <path d="M8 10l2.5 2-2.5 2" stroke="#D85D87" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M12.2 14h3.8" stroke="#F2D59B" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.2" width="17" height="15.6" rx="2" fill="rgba(216,93,135,0.12)" stroke="currentColor" stroke-width="1.5"/>
        <circle cx="8.6" cy="9.2" r="1.5" fill="#D85D87" stroke="#F2D59B" stroke-width="1"/>
        <path d="M4.6 17.4l4.5-4.4 3.1 2.7 3.6-4.1 3.6 4.4" stroke="#F2D59B" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(216,93,135,0.12)" stroke="currentColor" stroke-width="1.5"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="#F2D59B" stroke-width="1.3"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>
        <circle cx="15.6" cy="8.3" r="1.3" fill="#D85D87"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="1.6" fill="rgba(216,93,135,0.14)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="#F2D59B" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="#D85D87" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="4" width="16" height="16" rx="2" fill="rgba(216,93,135,0.12)" stroke="currentColor" stroke-width="1.4"/>
        <path d="M6.5 12.2h2.8l1.6-3.4 2.2 6.4 1.6-3h2.8" stroke="#F2D59B" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="rgba(216,93,135,0.14)" stroke="currentColor" stroke-width="1.4"/>
        <path d="M8.4 12.2l2.4 2.4 4.8-5" stroke="#F2D59B" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19 9.5A7.2 7.2 0 0 0 6.8 7L5 8.8M19.2 5v4.5h-4.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5 14.5A7.2 7.2 0 0 0 17.2 17L19 15.2" stroke="#F2D59B" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,4 20,12 12,20 4,12" fill="rgba(216,93,135,0.18)" stroke="#F2D59B" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M12 8.5v4.2M12 15.3v0.4" stroke="#D85D87" stroke-width="1.8" stroke-linecap="round"/>
      </svg>`
    },

    /* 6) 午夜黑胶 (黑夜护眼): Tactile matte walnut-brass Hi-Fi schematic (#CCA059 muted amber, #6BA892 sage, #DDD5C7 oat) */
    "vinyl-night": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="11.5" cy="12" r="8" fill="rgba(204,160,89,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="11.5" cy="12" r="5" stroke="currentColor" stroke-width="1.1" opacity="0.55"/>
        <circle cx="11.5" cy="12" r="2.1" fill="#CCA059"/>
        <path d="M19.5 5.5v7.5l-3 2" stroke="#DDD5C7" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="7.5" cy="12" r="3.6" fill="rgba(107,168,146,0.18)" stroke="#6BA892" stroke-width="1.6"/>
        <circle cx="7.5" cy="12" r="1.2" fill="#CCA059"/>
        <path d="M11.1 12H16M16 9.5h3.5v5H16v-5z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>
        <path d="M19.5 12H21" stroke="#DDD5C7" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="7.5" cy="12" r="4" fill="rgba(204,160,89,0.10)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M7.5 12l2.2-2.2" stroke="#CCA059" stroke-width="1.7" stroke-linecap="round"/>
        <circle cx="16.5" cy="12" r="4" fill="rgba(107,168,146,0.10)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M16.5 12l-1.8-2.5" stroke="#6BA892" stroke-width="1.7" stroke-linecap="round"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3" y="5.5" width="18" height="13" rx="2.2" fill="rgba(204,160,89,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="8" cy="11.5" r="2.2" stroke="#CCA059" stroke-width="1.5"/>
        <circle cx="16" cy="11.5" r="2.2" stroke="#CCA059" stroke-width="1.5"/>
        <path d="M8 15.5h8" stroke="#6BA892" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(204,160,89,0.10)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="5.5" stroke="#DDD5C7" stroke-width="1" stroke-dasharray="1.8 2" opacity="0.65"/>
        <circle cx="12" cy="12" r="2.4" fill="#CCA059"/>
        <circle cx="12" cy="12" r="0.8" fill="#171411"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="5" width="17" height="14" rx="2.2" fill="rgba(20,17,14,0.75)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M6.5 14a5.8 5.8 0 0 1 11 0" stroke="#6BA892" stroke-width="1.7" stroke-linecap="round"/>
        <path d="M12 16l3-4.6" stroke="#CCA059" stroke-width="1.7" stroke-linecap="round"/>
        <circle cx="12" cy="16" r="1.1" fill="#DDD5C7"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M8 8.5a4 4 0 0 1 8 0v6.5H8V8.5z" fill="rgba(204,160,89,0.10)" stroke="currentColor" stroke-width="1.6"/>
        <rect x="6.8" y="15" width="10.4" height="3" rx="0.8" stroke="#DDD5C7" stroke-width="1.4"/>
        <path d="M9.5 18v2.2M12 18v2.2M14.5 18v2.2" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
        <path d="M10.5 12v-2.2l1.5 1 1.5-1V12" stroke="#CCA059" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="16" width="4" height="3" rx="0.6" fill="#6BA892"/>
        <rect x="4" y="11.5" width="4" height="3" rx="0.6" fill="#6BA892"/>
        <rect x="10" y="16" width="4" height="3" rx="0.6" fill="#6BA892"/>
        <rect x="10" y="11.5" width="4" height="3" rx="0.6" fill="#6BA892"/>
        <rect x="10" y="7" width="4" height="3" rx="0.6" fill="#CCA059"/>
        <rect x="16" y="16" width="4" height="3" rx="0.6" fill="#6BA892"/>
        <rect x="16" y="11.5" width="4" height="3" rx="0.6" fill="#CCA059"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8" cy="12" r="4.2" fill="rgba(204,160,89,0.12)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="8" cy="12" r="1.4" fill="#CCA059"/>
        <path d="M12.2 12h8.4M17 12v3M19.8 12v2.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="7.8" fill="rgba(204,160,89,0.12)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="2.2" stroke="#CCA059" stroke-width="1.5"/>
        <path d="M12 6.8v2.2M12 15v2.2M6.8 12H9M15 12h2.2" stroke="#6BA892" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="5" width="17" height="14" rx="2.2" fill="rgba(20,17,14,0.8)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M5.5 12c1.4-4 2.8-4 4.2 0s2.8 4 4.2 0 2.8-4 4.6 0" stroke="#CCA059" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="2.2" fill="rgba(20,17,14,0.85)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M7.5 10l2.6 2-2.6 2" stroke="#CCA059" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M11.8 14h4.2" stroke="#6BA892" stroke-width="1.7" stroke-linecap="round"/>
        <circle cx="6" cy="6.8" r="0.6" fill="#DDD5C7" opacity="0.6"/>
        <circle cx="18" cy="6.8" r="0.6" fill="#DDD5C7" opacity="0.6"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.2" width="17" height="15.6" rx="2.2" fill="rgba(20,17,14,0.78)" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="8.6" cy="9.2" r="1.5" fill="#CCA059"/>
        <path d="M4.6 17.4l4.5-4.4 3.1 2.7 3.6-4.1 3.6 4.4" stroke="#6BA892" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="rgba(204,160,89,0.08)" stroke="currentColor" stroke-width="1.6"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="#DDD5C7" stroke-width="1.35"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="#6BA892" stroke-width="1.3" stroke-linecap="round"/>
        <circle cx="15.6" cy="8.3" r="1.3" fill="#CCA059"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="1.8" fill="rgba(20,17,14,0.78)" stroke="currentColor" stroke-width="1.6"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="#CCA059" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="#6BA892" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="5" width="17" height="14" rx="2.2" fill="rgba(20,17,14,0.8)" stroke="currentColor" stroke-width="1.5"/>
        <path d="M6.2 12.2h2.8l1.6-3.4 2.2 6.4 1.6-3h3.2" stroke="#CCA059" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8" fill="rgba(107,168,146,0.12)" stroke="#6BA892" stroke-width="1.5"/>
        <path d="M8.5 12.2l2.3 2.4 4.8-5" stroke="#DDD5C7" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19 9.5A7.2 7.2 0 0 0 6.8 7L5 8.8M19.2 5v4.5h-4.5" stroke="#CCA059" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5 14.5A7.2 7.2 0 0 0 17.2 17L19 15.2" stroke="#DDD5C7" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="5" width="17" height="14" rx="2.2" fill="rgba(201,115,99,0.14)" stroke="#C97363" stroke-width="1.5"/>
        <path d="M12 8.8v4.2M12 15.6v0.4" stroke="#C97363" stroke-width="1.8" stroke-linecap="round"/>
      </svg>`
    },

    /* 7) 冰川琉璃 (Day Liquid Glass): crisp 1.55px hairline strokes + translucent crystal prism facets + pure white specular edge glints */
    "glass-day": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="3.4" width="7.4" height="7.4" rx="2.4" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <rect x="13.2" y="3.4" width="7.4" height="7.4" rx="2.4" stroke="currentColor" stroke-width="1.55"/>
        <rect x="3.4" y="13.2" width="7.4" height="7.4" rx="2.4" stroke="currentColor" stroke-width="1.55"/>
        <rect x="13.2" y="13.2" width="7.4" height="7.4" rx="2.4" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <path d="M5 5h3.2M14.8 14.8h3.2" stroke="#ffffff" stroke-opacity="0.85" stroke-width="1.1" stroke-linecap="round"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="7,8.5 10.2,12 7,15.5 3.8,12" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <circle cx="17.5" cy="7.2" r="2.6" fill="currentColor" fill-opacity="0.10" stroke="currentColor" stroke-width="1.55"/>
        <circle cx="17.5" cy="16.8" r="2.6" fill="currentColor" fill-opacity="0.10" stroke="currentColor" stroke-width="1.55"/>
        <path d="M9.8 10.6l5.2-2.3M9.8 13.4l5.2 2.3" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <line x1="3.8" y1="8" x2="20.2" y2="8" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
        <line x1="3.8" y1="16" x2="20.2" y2="16" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
        <rect x="6.6" y="5.3" width="5.4" height="5.4" rx="2.7" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
        <rect x="12.2" y="13.3" width="5.4" height="5.4" rx="2.7" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="3.5" fill="currentColor" fill-opacity="0.11" stroke="currentColor" stroke-width="1.55"/>
        <polyline points="7.6 10 10.4 12.3 7.6 14.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="12.4" y1="14.6" x2="16.4" y2="14.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <line x1="6.2" y1="6.6" x2="13.5" y2="6.6" stroke="#ffffff" stroke-opacity="0.82" stroke-width="1.05" stroke-linecap="round"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,2.8 19.8,7.4 19.8,16.6 12,21.2 4.2,16.6 4.2,7.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polyline points="4.4,7.6 12,12 19.6,7.6" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>
        <line x1="12" y1="12" x2="12" y2="21" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>
        <path d="M7.2 6.2L12 3.5" stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.2" stroke-linecap="round"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.2l7.2 3.2v5.4c0 4.7-3.1 8-7.2 9.4-4.1-1.4-7.2-4.7-7.2-9.4V6.4L12 3.2z" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polyline points="8.8 12.2 11 14.4 15.4 9.8" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3 20,9.2 12,21 4,9.2" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <line x1="4.2" y1="9.2" x2="19.8" y2="9.2" stroke="currentColor" stroke-opacity="0.6" stroke-width="1.25"/>
        <polyline points="8.6,3.2 12,9.2 15.4,3.2" stroke="currentColor" stroke-opacity="0.5" stroke-width="1.15"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="11.2" width="4" height="8.8" rx="1.6" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <rect x="10" y="5" width="4" height="15" rx="1.6" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.55"/>
        <rect x="16" y="8.4" width="4" height="11.6" rx="1.6" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="8.2" cy="12" r="4.2" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <path d="M12.4 12h8.2M17.4 12v3M19.8 12v2" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <circle cx="12" cy="12" r="3.4" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.25"/>
        <path d="M7.6 7.6c1.4-1.2 3.1-1.7 4.8-1.4" stroke="#ffffff" stroke-opacity="0.85" stroke-width="1.15" stroke-linecap="round"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.2l2.1 5.7 5.7 2.1-5.7 2.1L12 18.8l-2.1-5.7-5.7-2.1 5.7-2.1L12 3.2z" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <circle cx="18.2" cy="18.2" r="1.6" fill="currentColor" fill-opacity="0.24" stroke="currentColor" stroke-width="1.25"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="4.5" width="17.2" height="15" rx="3.4" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <line x1="3.8" y1="8.5" x2="20.2" y2="8.5" stroke="currentColor" stroke-opacity="0.45" stroke-width="1.2"/>
        <polyline points="7.6 11.8 10.2 13.9 7.6 16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="12.2" y1="16" x2="16.2" y2="16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="4.2" width="17.2" height="15.6" rx="3.4" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <circle cx="8.6" cy="9.2" r="1.5" fill="currentColor" fill-opacity="0.22" stroke="currentColor" stroke-width="1.35"/>
        <path d="M4.6 17.4l4.5-4.4 3.1 2.7 3.6-4.1 3.6 4.4" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="6.4" y1="6.3" x2="12.2" y2="6.3" stroke="#ffffff" stroke-opacity="0.82" stroke-width="1.05" stroke-linecap="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="currentColor" stroke-opacity="0.72" stroke-width="1.35"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="currentColor" stroke-opacity="0.65" stroke-width="1.25" stroke-linecap="round"/>
        <path d="M7.6 6.8c1.4-1 3-1.5 4.4-1.4" stroke="#ffffff" stroke-opacity="0.82" stroke-width="1.1" stroke-linecap="round"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="2.4" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.4" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55"/>
        <path d="M7.2 12.2h2.4l1.5-3.2 2 6.2 1.5-3h2.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55"/>
        <polyline points="8.4 12.3 10.9 14.8 15.8 9.5" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19 9.8A7.4 7.4 0 0 0 6.6 7L5 8.6M19.3 5v4.6h-4.6" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5 14.2A7.4 7.4 0 0 0 17.4 17L19 15.4" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.8l8 14.4a1.5 1.5 0 0 1-1.3 2.2H5.3A1.5 1.5 0 0 1 4 18.2L12 3.8z" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <path d="M12 9.5v4.3M12 16.6v0.3" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"/>
      </svg>`
    },

    /* 8) 曜石流光 (Night Obsidian Liquid Glass): beveled obsidian lens geometry + titanium-silver hairline strokes + specular vertex glints */
    "glass-night": {
      "nav-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="3.4" width="7.4" height="7.4" rx="2" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
        <polygon points="16.9,3.2 20.8,7.1 16.9,11 13,7.1" fill="currentColor" fill-opacity="0.10" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <rect x="3.4" y="13.2" width="7.4" height="7.4" rx="2" stroke="currentColor" stroke-width="1.55"/>
        <rect x="13.2" y="13.2" width="7.4" height="7.4" rx="2" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
      </svg>`,
      "nav-channel": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="6.8" cy="12" r="3" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
        <polygon points="17.4,4.4 20.2,7.2 17.4,10 14.6,7.2" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polygon points="17.4,14 20.2,16.8 17.4,19.6 14.6,16.8" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <path d="M9.6 10.7l5-2.5M9.6 13.3l5 2.5" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
      </svg>`,
      "nav-params": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <line x1="3.8" y1="8" x2="20.2" y2="8" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
        <line x1="3.8" y1="16" x2="20.2" y2="16" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
        <polygon points="9.2,4.8 12.4,8 9.2,11.2 6,8" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polygon points="15,12.8 18.2,16 15,19.2 11.8,16" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
      </svg>`,
      "nav-logs": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.5" y="4.5" width="17" height="15" rx="3" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55"/>
        <polyline points="7.6 10 10.5 12.3 7.6 14.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="12.4" y1="14.6" x2="16.4" y2="14.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="17.6" cy="7.2" r="0.9" fill="#f1f5f9"/>
      </svg>`,
      "title-overview": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,2.6 20.4,12 12,21.4 3.6,12" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polygon points="12,6.4 16.8,12 12,17.6 7.2,12" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2" stroke-linejoin="round"/>
        <circle cx="12" cy="12" r="1.4" fill="#f1f5f9"/>
      </svg>`,
      "card-health": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3.2l7.2 3.2v5.4c0 4.7-3.1 8-7.2 9.4-4.1-1.4-7.2-4.7-7.2-9.4V6.4L12 3.2z" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polyline points="8.8 12.2 11 14.4 15.4 9.8" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-token": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,2.8 19.6,8.8 16.4,20.4 7.6,20.4 4.4,8.8" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <polyline points="4.8,9 12,13.4 19.2,9" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>
        <line x1="12" y1="13.4" x2="12" y2="20.2" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.2"/>
      </svg>`,
      "card-models": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="4" y="11.2" width="4" height="8.8" rx="1.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55"/>
        <rect x="10" y="5" width="4" height="15" rx="1.4" fill="currentColor" fill-opacity="0.20" stroke="currentColor" stroke-width="1.55"/>
        <rect x="16" y="8.4" width="4" height="11.6" rx="1.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55"/>
      </svg>`,
      "card-keys": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="8,7.6 12.4,12 8,16.4 3.6,12" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <path d="M12.4 12h8.2M17.4 12v3M19.8 12v2" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"/>
      </svg>`,
      "card-cookie": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <polygon points="12,7.8 16.2,12 12,16.2 7.8,12" stroke="currentColor" stroke-opacity="0.6" stroke-width="1.2" stroke-linejoin="round"/>
      </svg>`,
      "card-think": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2L12 3z" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <circle cx="18.4" cy="5.6" r="1.3" fill="#f1f5f9"/>
      </svg>`,
      "card-terminal": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="4.5" width="17.2" height="15" rx="3" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <line x1="3.8" y1="8.5" x2="20.2" y2="8.5" stroke="currentColor" stroke-opacity="0.45" stroke-width="1.2"/>
        <polyline points="7.6 11.8 10.2 13.9 7.6 16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="12.2" y1="16" x2="16.2" y2="16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`,
      "card-image": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.4" y="4.2" width="17.2" height="15.6" rx="3" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <circle cx="8.6" cy="9.2" r="1.4" fill="#f1f5f9"/>
        <path d="M4.6 17.4l4.5-4.4 3.1 2.7 3.6-4.1 3.6 4.4" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "card-region": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <ellipse cx="12" cy="12" rx="3.8" ry="8.2" stroke="currentColor" stroke-opacity="0.72" stroke-width="1.35"/>
        <path d="M3.8 12h16.4M5.6 8.3h12.8M5.6 15.7h12.8" stroke="currentColor" stroke-opacity="0.62" stroke-width="1.25" stroke-linecap="round"/>
        <circle cx="15.6" cy="8.3" r="1.2" fill="#f1f5f9"/>
      </svg>`,
      "card-compress": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="6.8" y="6.8" width="10.4" height="10.4" rx="2.2" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.55"/>
        <path d="M3.5 3.5l4.2 4.2M7.7 4.2v3.5H4.2" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M20.5 20.5l-4.2-4.2M16.3 19.8v-3.5h3.5" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-total": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="3.6" y="4.6" width="16.8" height="14.8" rx="3.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55"/>
        <path d="M6.8 12.2h2.5l1.5-3.2 2.1 6.2 1.5-3h2.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-ok": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="12" r="8.2" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.55"/>
        <polyline points="8.4 12.3 10.9 14.8 15.8 9.5" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-retry": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M19 9.8A7.4 7.4 0 0 0 6.6 7L5 8.6M19.3 5v4.6h-4.6" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M5 14.2A7.4 7.4 0 0 0 17.4 17L19 15.4" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`,
      "kpi-err": `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <polygon points="12,3.6 20.4,18.4 3.6,18.4" fill="currentColor" fill-opacity="0.13" stroke="currentColor" stroke-width="1.55" stroke-linejoin="round"/>
        <path d="M12 9.6v4.2M12 16.2v0.3" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"/>
      </svg>`
    }
  };

  /* Semantic slot aliases so every module card & page title gets an accurate, cohesive icon */
  const ALIAS = {
    "title-channel": "nav-channel",
    "title-params": "nav-params",
    "title-logs": "card-terminal",
    "sheet-theme": "title-overview",
    "ch-express": "card-token",
    "ch-cookie": "card-cookie",
    "card-lab": "nav-channel",
    "card-anatomy": "card-think",
    "card-scope": "nav-params",
    "card-prefill": "card-health",
    "card-retry": "kpi-retry",
    "card-stream": "kpi-total"
  };

  function getIconSvg(themeId, slotKey) {
    const pack = ICONS[themeId] || ICONS["sky-day"];
    const resolvedKey = pack[slotKey] ? slotKey : (ALIAS[slotKey] || slotKey);
    const raw = pack[resolvedKey] || ICONS["sky-day"][resolvedKey] || "";
    if (!raw) return "";
    return raw.replace("<svg ", '<svg aria-hidden="true" ');
  }

  function applyThemeIcons(themeId) {
    if (typeof document === "undefined") return;
    const nodes = document.querySelectorAll("[data-theme-icon]");
    for (let i = 0; i < nodes.length; i++) {
      const el = nodes[i];
      const slot = el.getAttribute("data-theme-icon");
      const svg = getIconSvg(themeId, slot);
      if (svg) el.innerHTML = svg;
    }
  }

  global.AP2A_ICONS = {
    ICONS: ICONS,
    ALIAS: ALIAS,
    getIconSvg: getIconSvg,
    applyThemeIcons: applyThemeIcons
  };
})(window);
