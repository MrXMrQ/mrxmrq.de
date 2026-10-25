import type { Action } from 'svelte/action';

// Components fade in while they scroll into view at the bottom and fade out while they leave
// at the top (below the sticky header), coupled to the scroll position in both directions.
//
// Browsers with scroll timelines do this in CSS on the compositor (.rv in layout.css). All
// others get the same curve from here: positions are measured once (and on resize), each
// frame only writes opacity and translate of the elements near the screen.

/** distance the elements travel while fading, in px (matches layout.css) */
const SHIFT = 56;

interface Item {
	node: HTMLElement;
	top: number;
	height: number;
	/** column, staggers the fade in (style --i) */
	i: number;
}

const items = new Set<Item>();
let frame = 0;
let listening = false;
/** where the fade out starts: header height + --fade-out, in px */
let fadeLine = 66;

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const scrollTimelines = () => typeof CSS !== 'undefined' && CSS.supports('animation-timeline: view()');
const clamp = (v: number) => Math.min(1, Math.max(0, v));

/** Document offset of an element, unaffected by its own translate. */
function offsetTop(node: HTMLElement) {
	let top = 0;
	for (let el: HTMLElement | null = node; el; el = el.offsetParent as HTMLElement | null) top += el.offsetTop;
	return top;
}

function measure() {
	const root = getComputedStyle(document.documentElement);
	const header = parseFloat(root.getPropertyValue('--header-h')) || 66;
	const fadeOut = parseFloat(root.getPropertyValue('--fade-out')) || 12; // vh
	fadeLine = header + (innerHeight * fadeOut) / 100;
	for (const item of items) {
		item.top = offsetTop(item.node);
		item.height = item.node.offsetHeight || 1;
		item.i = Number(item.node.style.getPropertyValue('--i')) || 0;
	}
	update();
}

function update() {
	frame = 0;
	const y = scrollY;
	const vh = innerHeight;
	for (const item of items) {
		const top = item.top - y;
		const bottom = top + item.height;
		if (bottom < -vh || top > vh * 2) continue;
		// same ranges as the CSS: in from "top at the bottom edge" until 70 % of the element
		// (capped at the screen) is in, out from "top at the fade line" until 80 % has passed it
		const size = Math.min(item.height, vh);
		const start = item.i * 0.08;
		const entered = clamp(((vh - top) / size - start) / 0.7);
		const left = clamp((fadeLine - top) / (item.height * 0.8));
		const opacity = entered * (1 - left);
		const shift = Math.round((1 - entered) * SHIFT - left * SHIFT);
		item.node.style.opacity = opacity.toFixed(3);
		item.node.style.translate = shift ? `0 ${shift}px` : '';
	}
}

const onScroll = () => {
	frame ||= requestAnimationFrame(update);
};

let resizeObserver: ResizeObserver | undefined;

function listen() {
	if (listening) return;
	listening = true;
	addEventListener('scroll', onScroll, { passive: true });
	addEventListener('resize', measure);
	resizeObserver = new ResizeObserver(() => measure());
	resizeObserver.observe(document.body);
}

function unlisten() {
	if (!listening || items.size) return;
	listening = false;
	removeEventListener('scroll', onScroll);
	removeEventListener('resize', measure);
	resizeObserver?.disconnect();
	cancelAnimationFrame(frame);
	frame = 0;
}

/**
 * Fades an element in and out with the scroll (see above). The class is only added in the
 * browser, so prerendered content stays visible without JS. `use:reveal={false}` keeps an
 * element still; the value may change (e.g. a list that is opened to its full length).
 */
export const reveal: Action<HTMLElement, boolean | undefined> = (node, enabled = true) => {
	if (reduced()) return;
	let item: Item | null = null;

	function on() {
		node.classList.add('rv');
		if (scrollTimelines() || item) return;
		item = { node, top: 0, height: 1, i: 0 };
		items.add(item);
		listen();
		requestAnimationFrame(measure);
	}

	function off() {
		node.classList.remove('rv');
		node.style.opacity = '';
		node.style.translate = '';
		if (item) {
			items.delete(item);
			item = null;
			unlisten();
		}
	}

	if (enabled) on();
	return {
		update: (next = true) => (next ? on() : off()),
		destroy: off
	};
};
