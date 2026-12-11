import { useEffect, useState } from "react";

interface AnimePosterProps {
  url?: string | null;
  title: string;
  lazy?: boolean;
}

export function AnimePoster({ url, title, lazy = false }: AnimePosterProps) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [url]);

  if (!url || failed) {
    return <div className="poster-fallback">{title}</div>;
  }

  return (
    <img
      src={url}
      alt={title}
      className="poster-img"
      loading={lazy ? "lazy" : undefined}
      onError={() => setFailed(true)}
    />
  );
}
