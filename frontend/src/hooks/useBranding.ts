import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import {
  DEFAULT_BRANDING,
  DEFAULT_SEASONAL,
  DEFAULT_THEME,
} from "../constants/defaults";
import type { UiLang } from "../i18n/translations";
import type {
  BrandingConfig,
  SeasonalConfig,
  SeasonalTheme,
} from "../types/anime";
import { applyThemeCss, updateThemedFavicon } from "../utils/theme";

export function useBranding() {
  const [lang, setLang] = useState<UiLang>(() => {
    const saved = window.localStorage.getItem("gorlex_lang");
    return saved === "en" ? "en" : "ru";
  });
  const [branding, setBranding] = useState<BrandingConfig>(DEFAULT_BRANDING);
  const [seasonal, setSeasonal] = useState<SeasonalConfig>(DEFAULT_SEASONAL);

  const toggleLang = useCallback(() => {
    setLang((prev) => {
      const next: UiLang = prev === "ru" ? "en" : "ru";
      window.localStorage.setItem("gorlex_lang", next);
      document.documentElement.lang = next;
      return next;
    });
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    api
      .getBranding()
      .then((res) => {
        const nextSeasonal = res.seasonal || DEFAULT_SEASONAL;
        const resolvedSeason: SeasonalTheme = nextSeasonal.enabled
          ? nextSeasonal.theme
          : "none";
        setBranding(res.branding);
        setSeasonal(nextSeasonal);
        applyThemeCss(res.theme);
        updateThemedFavicon(res.theme, resolvedSeason);
        document.title = `${res.branding.name} — Direct Anime Proxy`;
        if (
          !window.localStorage.getItem("gorlex_lang") &&
          res.branding.default_language === "en"
        ) {
          setLang("en");
          document.documentElement.lang = "en";
        }
      })
      .catch(() => {
        applyThemeCss(DEFAULT_THEME);
        updateThemedFavicon(DEFAULT_THEME, DEFAULT_SEASONAL.theme);
      });
  }, []);

  const activeSeason: SeasonalTheme = seasonal.enabled ? seasonal.theme : "none";

  return { lang, toggleLang, branding, activeSeason };
}
