import type { Action } from 'svelte/action';

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

let observer: IntersectionObserver | undefined;

function getObserver() {
	observer ??= new IntersectionObserver(
		(entries) => {
			for (const entry of entries) {
				if (!entry.isIntersecting) continue;
				entry.target.classList.add('in');
				observer?.unobserve(entry.target);
			}
		},
		{ rootMargin: '0px 0px -8% 0px' }
	);
	return observer;
}

/**
 * Fades an element in when it scrolls into view (`.rv` / `.rv.in` in layout.css).
 * The class is only added in the browser, so prerendered content stays visible without JS.
 */
export const reveal: Action = (node) => {
	if (reduced() || typeof IntersectionObserver === 'undefined') return;
	node.classList.add('rv');
	// already on screen: show on the next frame (still animated), no observer needed
	const rect = node.getBoundingClientRect();
	if (rect.top < innerHeight && rect.bottom > 0) {
		requestAnimationFrame(() => node.classList.add('in'));
		return;
	}
	getObserver().observe(node);
	return {
		destroy() {
			observer?.unobserve(node);
		}
	};
};
