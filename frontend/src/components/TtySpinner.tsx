import { useEffect, useState } from "react";

// Classic pip / Rich braille spinner frames
const FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"];

interface TtySpinnerProps {
  size?: number;
  color?: string;
}

export function TtySpinner({ size = 14, color = "currentColor" }: TtySpinnerProps) {
  const [frame, setFrame] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setFrame((prev) => (prev + 1) % FRAMES.length);
    }, 80);
    return () => window.clearInterval(id);
  }, []);

  return (
    <span
      className="tty-spinner mono"
      style={{ fontSize: size, color }}
      aria-hidden="true"
    >
      {FRAMES[frame]}
    </span>
  );
}
