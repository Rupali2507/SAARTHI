import Image from "next/image";

/** Shared emblem cropped from the user-provided SAARTHI brand artwork. */
export function BrandMark({
  className,
  width = 44,
  height = 34,
}: {
  className?: string;
  width?: number;
  height?: number;
}) {
  return (
    <Image
      src="/logo-mark.png"
      alt=""
      width={width}
      height={height}
      className={className}
      aria-hidden="true"
    />
  );
}
