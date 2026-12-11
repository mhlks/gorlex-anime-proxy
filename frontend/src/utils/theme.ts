import type { SeasonalTheme, ThemeConfig } from "../types/anime";

export function applyThemeCss(theme: ThemeConfig): void {
  const root = document.documentElement;
  root.style.setProperty("--bg", theme.background);
  root.style.setProperty("--fg", theme.foreground);
  root.style.setProperty("--accent", theme.accent);
  root.style.setProperty("--surface", theme.surface);
  root.style.setProperty("--surface-elevated", theme.surface_elevated);
  root.style.setProperty("--border", theme.border);
}

export function updateThemedFavicon(
  theme: ThemeConfig,
  season: SeasonalTheme = "none"
): void {
  const isWinter = season === "winter";
  const viewBox = isWinter ? "0 -18 120 138" : "0 0 120 120";
  const winterHat = isWinter
    ? `<g transform="translate(0, -1)"><path d="M30 14 C36 -10, 66 -18, 88 -4 C96 2, 99 10, 96 14 L84 15 C74 8, 44 8, 30 14 Z" fill="${theme.accent}" stroke="#22121C" stroke-width="2.4" stroke-linejoin="round"/><rect x="25" y="8" width="64" height="13" rx="6.5" transform="rotate(-4 57 14)" fill="${theme.foreground}" stroke="#22121C" stroke-width="2.3"/><circle cx="97" cy="11" r="8.5" fill="${theme.foreground}" stroke="#22121C" stroke-width="2.3"/></g>`
    : "";

  const svg = `<svg width="120" height="120" viewBox="${viewBox}" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="60" cy="60" r="56" fill="${theme.accent}"/><circle cx="60" cy="60" r="53" stroke="#22121C" stroke-width="2.5"/><circle cx="60" cy="60" r="49" stroke="#22121C" stroke-width="1.2" opacity="0.7"/><path d="M35 28 C46 23, 74 23, 85 28 L89 44 L83 62 L71 78 L60 82 L49 78 L37 62 L31 44 Z" fill="#22121C" stroke="${theme.foreground}" stroke-width="1.2" stroke-opacity="0.22"/><path d="M60 25 L60 58" stroke="${theme.accent}" stroke-width="1.6" stroke-linecap="round"/><path d="M40 42 L51 44 L48 52 L39 50 Z" fill="${theme.accent}"/><path d="M80 42 L69 44 L72 52 L81 50 Z" fill="${theme.accent}"/><path d="M55 61 L59 57 L60 63 Z" fill="${theme.accent}"/><path d="M65 61 L61 57 L60 63 Z" fill="${theme.accent}"/><path d="M36 62 L44 77 L60 83 L76 77 L84 62 L79 70 L74 64 L70 72 L65 65 L60 73 L55 65 L50 72 L46 64 L41 70 Z" fill="#22121C"/><path d="M41 64 L44 71 L47 64 L50 72 L53 65 L57 73 L60 66 L63 73 L67 65 L70 72 L73 64 L76 71 L79 64" stroke="${theme.accent}" stroke-width="1.8" stroke-linejoin="round"/><g stroke="#22121C" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M18 52 L24 48 L27 56 L21 59 L23 54"/><rect x="20" y="65" width="7" height="7" transform="rotate(-20 23.5 68.5)"/><path d="M29 81 L35 77 L38 83 L32 87 Z"/><path d="M96 49 L102 52 L99 59 L93 56 Z"/><rect x="92" y="65" width="7" height="7" transform="rotate(20 95.5 68.5)"/><path d="M82 82 L88 78 L91 84 L85 88 Z"/></g>${winterHat}</svg>`;
  const encoded = `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;

  let link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    document.head.appendChild(link);
  }
  link.type = "image/svg+xml";
  link.href = encoded;
}
