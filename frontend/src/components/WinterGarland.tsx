import { GARLAND_BULB_COUNT } from "../constants/defaults";

export function WinterGarland() {
  return (
    <div className="winter-garland" aria-hidden="true">
      <svg
        viewBox="0 0 1200 22"
        preserveAspectRatio="none"
        className="garland-wire"
      >
        <path
          d="M0,2 Q60,18 120,2 T240,2 T360,2 T480,2 T600,2 T720,2 T840,2 T960,2 T1080,2 T1200,2"
          fill="none"
          stroke="rgba(242, 230, 234, 0.25)"
          strokeWidth="1.5"
        />
      </svg>
      <div className="garland-bulbs">
        {Array.from({ length: GARLAND_BULB_COUNT }).map((_, i) => (
          <span
            key={i}
            className={`garland-bulb bulb-${i % 4}`}
            style={{ animationDelay: `${(i % 5) * 0.42}s` }}
          />
        ))}
      </div>
    </div>
  );
}
