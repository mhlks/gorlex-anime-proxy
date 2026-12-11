import type { UiLang } from "../i18n/translations";
import type { BrandingConfig } from "../types/anime";

interface FooterProps {
  lang: UiLang;
  branding: BrandingConfig;
}

export function Footer({ lang, branding }: FooterProps) {
  const footerNote =
    lang === "en"
      ? branding.footer_note_en || branding.footer_note
      : branding.footer_note;

  return (
    <footer className="site-footer">
      <div className="container footer-inner">
        <span>
          <strong>{branding.name}</strong> — {footerNote}
        </span>
        <span className="mono">Made with &lt;3</span>
      </div>
    </footer>
  );
}
