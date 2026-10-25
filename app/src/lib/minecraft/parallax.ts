import type { Action } from 'svelte/action';

// Scroll parallax for decoration (never for text: text on fractional offsets is blurry).
// Each element moves by `depth` × the distance scrolled since it reached the middle of the
// screen: depth > 0 lags behind (far away), depth < 0 runs ahead (close up). Positions are
// measured once (and on resize), each frame only writes transforms, rounded to whole pixels.

interface Item {
	node: HTMLElement;
	depth: number;
	/** scroll position from which the element moves */
	start: number;
	top: number;
	bottom: number;
}

const items = new Set<Item>();
let frame = 0;
let listening = false;

/** Document offset of an element, unaffected by its own transform. */
function offsetTop(node: HTMLElement) {
	let top = 0;
	for (let el: HTMLElement | null = node; el; el = el.offsetParent as HTMLElement | null) top += el.offsetTop;
	return top;
}

function measure() {
	const vh = innerHeight;
	for (const item of items) {
		const top = offsetTop(item.node);
		const height = item.node.offsetHeight;
		item.top = top;
		item.bottom = top + height;
		// elements visible on load (page header) sit exactly in place at the top of the page and
		// move from there; all others start when they are centred, wherever the page loads
		item.start = top < vh ? 0 : top + height / 2 - vh / 2;
	}
	update();
}

function update() {
	frame = 0;
	const y = scrollY;
	const vh = innerHeight;
	for (const item of items) {
		// off screen (with some margin): leave it alone
		if (item.bottom < y - vh || item.top > y + vh * 2) continue;
		const shift = Math.round((y - item.start) * item.depth);
		item.node.style.transform = `translate3d(0, ${shift}px, 0)`;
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
	// content above an element can change its position (data loading, toggles)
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

export const parallax: Action<HTMLElement, number> = (node, depth = 0.2) => {
	if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
	const item: Item = { node, depth, start: 0, top: 0, bottom: 0 };
	node.style.willChange = 'transform';
	items.add(item);
	listen();
	requestAnimationFrame(measure);
	return {
		update(next: number) {
			item.depth = next;
			update();
		},
		destroy() {
			items.delete(item);
			unlisten();
		}
	};
};
