interface BrandLogoProps {
  size?: number;
}

/**
 * Custom Gorlex emblem inspired by the circular skull-medallion mark,
 * styled to harmonize with the theme palette (--bg, --accent, --fg).
 */
export function BrandLogo({ size = 46 }: BrandLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="brand-emblem-svg"
      aria-hidden="true"
    >
      {/* Outer themed medallion */}
      <circle cx="60" cy="60" r="56" fill="var(--accent)" />
      <circle cx="60" cy="60" r="53" stroke="#22121C" strokeWidth="2.5" />
      <circle cx="60" cy="60" r="49" stroke="#22121C" strokeWidth="1.2" opacity="0.7" />

      {/* Stylized angular reptile/dragon skull */}
      <path
        d="M35 28 C46 23, 74 23, 85 28 L89 44 L83 62 L71 78 L60 82 L49 78 L37 62 L31 44 Z"
        fill="#22121C"
        stroke="var(--fg)"
        strokeWidth="1.2"
        strokeOpacity="0.22"
      />
      {/* Center cranial split */}
      <path d="M60 25 L60 58" stroke="var(--accent)" strokeWidth="1.6" strokeLinecap="round" />

      {/* Eyes */}
      <path d="M40 42 L51 44 L48 52 L39 50 Z" fill="var(--accent)" />
      <path d="M80 42 L69 44 L72 52 L81 50 Z" fill="var(--accent)" />

      {/* Nasal cavity */}
      <path d="M55 61 L59 57 L60 63 Z" fill="var(--accent)" />
      <path d="M65 61 L61 57 L60 63 Z" fill="var(--accent)" />

      {/* Jawline & sharp geometric teeth */}
      <path
        d="M36 62 L44 77 L60 83 L76 77 L84 62 L79 70 L74 64 L70 72 L65 65 L60 73 L55 65 L50 72 L46 64 L41 70 Z"
        fill="#22121C"
      />
      <path
        d="M41 64 L44 71 L47 64 L50 72 L53 65 L57 73 L60 66 L63 73 L67 65 L70 72 L73 64 L76 71 L79 64"
        stroke="var(--accent)"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />

      {/* Geometric rune accents (left & right) */}
      <g stroke="#22121C" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
        {/* Left runes */}
        <path d="M18 52 L24 48 L27 56 L21 59 L23 54" />
        <rect x="20" y="65" width="7" height="7" transform="rotate(-20 23.5 68.5)" />
        <path d="M29 81 L35 77 L38 83 L32 87 Z" />
        {/* Right runes */}
        <path d="M96 49 L102 52 L99 59 L93 56 Z" />
        <rect x="92" y="65" width="7" height="7" transform="rotate(20 95.5 68.5)" />
        <path d="M82 82 L88 78 L91 84 L85 88 Z" />
      </g>
    </svg>
  );
}
