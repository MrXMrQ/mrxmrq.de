import type { Action } from 'svelte/action';

/*
 * Scroll progress for the portfolio, written as a CSS custom property that the styles turn into
 * motion (the pieces of a picture rising into place). Coupled to the scroll position in both
 * directions, so scrolling back takes a picture apart again: 0 while the element's top is below
 * `from` × screen height, 1 once it has risen to `to` × screen height. With `out`, the value
 * falls back to 0 as the element leaves at the top (its bottom rising from `out.from` to
 * `out.to` × screen height), so a picture also comes apart while it scrolls out.
 *
 * Positions are measured once (and on resize), each frame only does arithmetic and writes the
 * value when it changed. Without JS and with reduced motion nothing is written and the CSS
 * default (complete, `var(--a, 1)`) applies.
 */

export interface Progress {
	/** custom property to write, e.g. '--a' */
	prop: string;
	/** start and end line as a share of the screen height */
	from?: number;
	to?: number;
	/** optional exit: the bottom edge rising from `from` to `to` × screen height takes it back to 0 */
	out?: { from: number; to: number };
}

interface Item extends Required<Omit<Progress, 'out'>>, Pick<Progress, 'out'> {
	node: HTMLElement;
	top: number;
	height: number;
	last: string;
}

const items = new Set<Item>();
let frame = 0;
let listening = false;
let resizeObserver: ResizeObserver | undefined;

const clamp = (v: number) => Math.min(1, Math.max(0, v));

/** Document offset of an element, unaffected by its own translate. */
function offsetTop(node: HTMLElement) {
	let top = 0;
	for (let el: HTMLElement | null = node; el; el = el.offsetParent as HTMLElement | null) top += el.offsetTop;
	return top;
}

function measure() {
	for (const item of items) {
		item.top = offsetTop(item.node);
		item.height = item.node.offsetHeight || 1;
	}
	update();
}

function value(item: Item, y: number, vh: number) {
	const top = item.top - y;
	const start = item.from * vh;
	const end = item.to * vh;
	const enter = clamp((start - top) / (start - end));
	if (!item.out) return enter;
	const bottom = top + item.height;
	const exit = clamp((bottom - item.out.to * vh) / ((item.out.from - item.out.to) * vh));
	return Math.min(enter, exit);
}

function update() {
	frame = 0;
	const y = scrollY;
	const vh = innerHeight;
	for (const item of items) {
		const v = value(item, y, vh).toFixed(3);
		if (v === item.last) continue;
		item.last = v;
		item.node.style.setProperty(item.prop, v);
	}
}

const onScroll = () => {
	frame ||= requestAnimationFrame(update);
};

function listen() {
	if (listening) return;
	listening = true;
	addEventListener('scroll', onScroll, { passive: true });
	addEventListener('resize', measure);
	// content above an element can change its position (fonts, pictures, the language switch)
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

export const progress: Action<HTMLElement, Progress> = (node, options) => {
	if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
	const item: Item = { node, from: 0.95, to: 0.4, ...options, top: 0, height: 1, last: '' };
	items.add(item);
	listen();
	// the first value right away, so a picture already on screen never flashes complete
	item.top = offsetTop(node);
	item.height = node.offsetHeight || 1;
	update();
	return {
		destroy() {
			items.delete(item);
			node.style.removeProperty(item.prop);
			unlisten();
		}
	};
};
