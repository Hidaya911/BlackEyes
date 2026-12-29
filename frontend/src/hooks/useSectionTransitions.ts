import { useLayoutEffect } from 'react';

const STAGGER_MS = 90;
// How much of an element must be on screen before it plays, so tall panels are seen moving.
const VISIBLE_RATIO = 0.25;
// ...but never wait for more than this, or very tall panels leave a gap on phones.
const VISIBLE_PX = 120;

/**
 * Plays the homepage section transitions (see style/HomeTransitions.css) once,
 * as each `data-reveal` element scrolls into view. Elements are only hidden from
 * here, so without this hook, or with reduced motion, everything simply shows.
 */
export function useSectionTransitions(active: boolean) {
  useLayoutEffect(() => {
    if (!active || !('IntersectionObserver' in window)) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    const waiting = new Set(document.querySelectorAll<HTMLElement>('.storefront [data-reveal]:not([data-reveal-state])'));
    const observer = new IntersectionObserver(entries => {
      let order = 0;
      for (const entry of entries) {
        const element = entry.target as HTMLElement;
        const passed = entry.boundingClientRect.bottom < 0;
        const visible = entry.isIntersecting
          && (entry.intersectionRatio >= VISIBLE_RATIO - 0.01 || entry.intersectionRect.height >= VISIBLE_PX);
        if (!visible && !passed) continue;
        observer.unobserve(element);
        waiting.delete(element);
        // Already scrolled past (an anchor jump): show it without replaying.
        if (passed) { element.dataset.revealState = 'done'; continue; }
        element.style.setProperty('--reveal-delay', `${order++ * STAGGER_MS}ms`);
        element.dataset.revealState = 'in';
      }
    }, { rootMargin: '0px 0px -8% 0px', threshold: [0, 0.05, 0.1, 0.15, 0.2, VISIBLE_RATIO] });

    waiting.forEach(element => {
      element.dataset.revealState = 'waiting';
      observer.observe(element);
    });
    return () => {
      observer.disconnect();
      waiting.forEach(element => { delete element.dataset.revealState; });
    };
  }, [active]);
}
