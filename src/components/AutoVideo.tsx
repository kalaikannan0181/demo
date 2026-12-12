import { useEffect, useRef, type CSSProperties } from "react";

type AutoVideoProps = {
  src: string;
  poster?: string;
  className?: string;
  style?: CSSProperties;
};

export function AutoVideo({ src, poster, className, style }: AutoVideoProps) {
  const ref = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.defaultMuted = true;
    el.muted = true;
    el.playsInline = true;
    el.loop = true;
    el.autoplay = true;
    void el.play().catch(() => {});
  }, [src]);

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
      onLoadedData={(e) => {
        const el = e.currentTarget;
        el.muted = true;
        if (el.paused) void el.play().catch(() => {});
      }}
    />
  );
}
