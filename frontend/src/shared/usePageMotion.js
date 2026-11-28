import { useRef } from "react";
import { useGSAP } from "@gsap/react";
import { gsap } from "gsap";

gsap.registerPlugin(useGSAP);

export function usePageMotion(page, selector = ":scope > *") {
  const scope = useRef(null);
  useGSAP(() => {
    if (!scope.current) return;
    const panels = [...scope.current.querySelectorAll(selector)].slice(0, 7);
    const media = gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.from(panels, {
        y: 12,
        opacity: 0.65,
        duration: 0.38,
        stagger: 0.035,
        ease: "power2.out",
        clearProps: "transform,opacity",
      });
    });
    return () => media.revert();
  }, { scope, dependencies: [page, selector], revertOnUpdate: true });
  return scope;
}
