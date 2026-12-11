import type {
  BrandingConfig,
  SeasonalConfig,
  ThemeConfig,
} from "../types/anime";

export const DEFAULT_BRANDING: BrandingConfig = {
  name: "gorlex-anime-proxy",
  short_name: "GORLEX",
  tagline: "Умный прокси-навигатор с прямым стримингом от первоисточника",
  tagline_en: "Smart anime proxy with direct-to-origin streaming",
  logo_text: "✦",
  footer_note: "Видеопоток идет напрямую: Клиент → Сервер первоисточника",
  footer_note_en: "Direct video stream: Client → Origin Server",
  default_language: "ru",
};

export const DEFAULT_THEME: ThemeConfig = {
  background: "#4D3443",
  foreground: "#F2E6EA",
  accent: "#C98A9A",
  surface: "#3F2936",
  surface_elevated: "#5A3D4F",
  border: "#704E63",
};

export const DEFAULT_SEASONAL: SeasonalConfig = {
  enabled: true,
  theme: "winter",
};

export const GITHUB_URL = "https://github.com/mhlks/gorlex-anime-proxy";
export const GARLAND_BULB_COUNT = 22;

export const POPULAR_VOICES = [
  "",
  "AniLiberty",
  "SHIZA Project",
  "AniDUB",
  "Dream Cast",
  "Студийная Банда",
  "Subtitles (EN)",
];

export interface SnowflakeSpec {
  id: number;
  left: number;
  size: number;
  duration: number;
  delay: number;
  drift: number;
  opacity: number;
  isCrystal: boolean;
}

// Deterministic snowflake particles so renders are stable and silky smooth
export const SNOWFLAKES: SnowflakeSpec[] = Array.from(
  { length: 28 },
  (_, idx) => {
    const left = ((idx * 37 + 11) % 96) + 2;
    const size = 2.5 + ((idx * 17) % 4);
    const duration = 5.5 + ((idx * 13) % 6);
    const delay = -((idx * 1.35) % 10);
    const drift = (idx % 2 === 0 ? 1 : -1) * (8 + ((idx * 7) % 14));
    const opacity = 0.28 + ((idx * 19) % 45) / 100;
    const isCrystal = idx % 5 === 0;
    return { id: idx, left, size, duration, delay, drift, opacity, isCrystal };
  }
);
