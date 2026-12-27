"use client";

import { useEffect, useRef, type ReactNode } from "react";

/**
 * Wraps a horizontally scrollable strip so the vertical mouse wheel scrolls it
 * sideways. It only intercepts the wheel when the strip actually overflows —
 * otherwise the page keeps scrolling normally.
 */
export default function WheelScroller({
  children,
  className,
  ariaLabel,
}: {
  children: ReactNode;
  className?: string;
  ariaLabel?: string;
}) {
  const ref = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    // React's delegated onWheel is passive, so a non-passive native listener
    // is needed for preventDefault to work.
    const onWheel = (event: WheelEvent) => {
      if (element.scrollWidth <= element.clientWidth + 1) return;
      const delta = Math.abs(event.deltaY) >= Math.abs(event.deltaX) ? event.deltaY : event.deltaX;
      if (!delta) return;
      event.preventDefault();
      element.scrollLeft += delta;
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, []);

  return (
    <nav ref={ref} className={className} aria-label={ariaLabel}>
      {children}
    </nav>
  );
}
