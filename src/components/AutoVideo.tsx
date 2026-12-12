import { useEffect, useRef, useState, type CSSProperties } from "react";
import { handleImageError, VAEL_IMAGE_FALLBACK } from "./mediaFallback";

type AutoVideoProps = {
  src: string;
  poster?: string;
  alt?: string;
  className?: string;
  style?: CSSProperties;
};

export function AutoVideo({
  src,
  poster,
  alt = "VAEL Atelier weave showcase",
  className,
  style,
}: AutoVideoProps) {
  const ref = useRef<HTMLVideoElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
    const el = ref.current;
    if (!el) return;
    el.defaultMuted = true;
    el.muted = true;
    el.playsInline = true;
    el.loop = true;
    el.autoplay = true;
    void el.play().catch(() => {});
  }, [src]);

  if (failed) {
    return (
      <img
        src={poster || VAEL_IMAGE_FALLBACK}
        alt={alt}
        className={className}
        style={style}
        onError={handleImageError}
      />
    );
  }

  return (
    <video
      ref={ref}
      src={src}
      poster={poster}
      autoPlay
      loop
      muted
      playsInline
      preload="auto"
      className={className}
      style={style}
      onError={() => {
        console.warn("[VAEL media] Video failed to load:", src);
        setFailed(true);
      }}
      onLoadedData={(e) => {
        const el = e.currentTarget;
        el.muted = true;
        if (el.paused) void el.play().catch(() => {});
      }}
    />
  );
}
