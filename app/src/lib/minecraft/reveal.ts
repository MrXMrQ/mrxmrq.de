import type { Action } from 'svelte/action';

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

// Browsers with scroll timelines animate .rv purely in CSS (layout.css); the observer below
// is the fallback and toggles .in both ways, so elements fade in and out again.
const scrollTimelines = () => typeof CSS !== 'undefined' && CSS.supports('animation-timeline: view()');

let observer: IntersectionObserver | undefined;

function getObserver() {
	observer ??= new IntersectionObserver(
		(entries) => {
			for (const entry of entries) entry.target.classList.toggle('in', entry.isIntersecting);
		},
		{ rootMargin: '-8% 0px -8% 0px' }
	);
	return observer;
}

/**
 * Fades an element in when it scrolls into view and out when it leaves (`.rv` / `.rv.in`
 * in layout.css). The class is only added in the browser, so prerendered content stays
 * visible without JS.
 */
export const reveal: Action = (node) => {
	if (reduced()) return;
	node.classList.add('rv');
	if (scrollTimelines() || typeof IntersectionObserver === 'undefined') {
		node.classList.add('in');
		return;
	}
	getObserver().observe(node);
	return {
		destroy() {
			observer?.unobserve(node);
		}
	};
};
