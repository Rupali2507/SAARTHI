"use client";

import { useEffect, useRef } from "react";

/** A quiet particle form for SAARTHI's voice presence. */
export function SaarthiOrb({ size = "hero" }: { size?: "hero" | "avatar" }) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    const context = element?.getContext("2d");
    if (!element || !context) return;

    const small = size === "avatar";
    const particles = Array.from({ length: small ? 150 : 1500 }, () => {
      const latitude = Math.acos(2 * Math.random() - 1);
      const longitude = Math.random() * Math.PI * 2;
      const grain = 0.88 + Math.random() * 0.15;
      const fold = Math.sin(longitude * 3 + latitude * 1.8) * 0.08;
      const radius = grain + fold;
      return {
        x: Math.sin(latitude) * Math.cos(longitude) * radius,
        y: Math.cos(latitude) * radius * 0.94,
        z: Math.sin(latitude) * Math.sin(longitude) * radius,
        seed: Math.random(),
      };
    });

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let stopped = false;
    const render = (time: number) => {
      if (stopped) return;
      const box = element.getBoundingClientRect();
      if (!box.width || !box.height) {
        frame = requestAnimationFrame(render);
        return;
      }
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      const width = box.width;
      const height = box.height;
      if (element.width !== Math.round(width * ratio) || element.height !== Math.round(height * ratio)) {
        element.width = Math.round(width * ratio);
        element.height = Math.round(height * ratio);
      }
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, width, height);

      const angle = reduced ? 0.28 : time * 0.00012;
      const cosine = Math.cos(angle);
      const sine = Math.sin(angle);
      const scale = Math.min(width, height) * (small ? 0.34 : 0.38);
      const cx = width / 2;
      const cy = height / 2;

      const glow = context.createRadialGradient(cx, cy, 0, cx, cy, scale * 1.2);
      glow.addColorStop(0, small ? "rgba(210, 215, 235, .08)" : "rgba(210, 215, 235, .075)");
      glow.addColorStop(1, "rgba(10, 10, 15, 0)");
      context.fillStyle = glow;
      context.fillRect(0, 0, width, height);

      for (const point of particles) {
        const x = point.x * cosine - point.z * sine;
        const z = point.x * sine + point.z * cosine;
        const perspective = 1 / (1.55 - z * 0.22);
        const px = cx + x * scale * perspective;
        const py = cy + point.y * scale * perspective;
        const face = Math.max(0, (z + 0.7) / 1.7);
        const shimmer = 0.38 + 0.62 * Math.abs(Math.sin(time * 0.0007 + point.seed * 9));
        const alpha = (0.12 + face * 0.58) * shimmer;
        const radius = (small ? 0.42 : 0.42 + point.seed * 0.62) * perspective;
        context.beginPath();
        context.arc(px, py, radius, 0, Math.PI * 2);
        context.fillStyle = `rgba(224, 226, 237, ${alpha})`;
        context.fill();
      }

      if (!reduced) frame = requestAnimationFrame(render);
    };
    frame = requestAnimationFrame(render);
    return () => {
      stopped = true;
      cancelAnimationFrame(frame);
    };
  }, [size]);

  return (
    <span className={`saarthi-orb saarthi-orb-${size}`} role="img" aria-label="SAARTHI voice assistant">
      <canvas ref={canvas} aria-hidden="true" />
    </span>
  );
}
