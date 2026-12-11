import type { CSSProperties } from "react";
import { SNOWFLAKES } from "../constants/defaults";

export function WinterHeroEffects() {
  return (
    <>
      <div className="hero-snowfall" aria-hidden="true">
        {SNOWFLAKES.map((flake) => (
          <span
            key={flake.id}
            className={`snow-particle ${flake.isCrystal ? "crystal" : ""}`}
            style={
              {
                left: `${flake.left}%`,
                width: flake.isCrystal ? "auto" : `${flake.size}px`,
                height: flake.isCrystal ? "auto" : `${flake.size}px`,
                fontSize: flake.isCrystal ? `${flake.size + 5}px` : undefined,
                animationDuration: `${flake.duration}s`,
                animationDelay: `${flake.delay}s`,
                opacity: flake.opacity,
                "--drift": `${flake.drift}px`,
              } as CSSProperties
            }
          >
            {flake.isCrystal ? "❄" : ""}
          </span>
        ))}
      </div>

      <div className="winter-frost-corners" aria-hidden="true" />

      <div className="winter-snow-cap" aria-hidden="true">
        <svg viewBox="0 0 1000 18" preserveAspectRatio="none" className="snow-cap-svg">
          <path
            d="M0,0 L1000,0 L1000,7 C950,14 910,4 855,9 C800,15 745,5 690,10 C635,16 580,4 520,9 C460,14 405,4 345,10 C285,15 225,5 170,9 C110,14 55,5 0,8 Z"
            fill="rgba(242, 230, 234, 0.86)"
          />
        </svg>
      </div>
    </>
  );
}
