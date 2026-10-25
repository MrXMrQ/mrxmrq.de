/**
 * Pixel chess pieces, drawn for this site (no icon set to license). Each piece is a 16 × 16 mask
 * of its body ('#'; 'o' marks inner lines such as the knight's eye). The outline, a shade on the
 * right edge and a glint on top-left corners are added from the mask, so all pieces share one style.
 */

export const SPRITE_SIZE = 16;
export const PIECE_TYPES = ['k', 'q', 'r', 'b', 'n', 'p'] as const;

export const MASKS: Record<string, string[]> = {
	k: [
		'................',
		'.......##.......',
		'......####......',
		'.......##.......',
		'.....######.....',
		'....########....',
		'...##########...',
		'....########....',
		'.....######.....',
		'....########....',
		'......####......',
		'.....######.....',
		'....########....',
		'...##########...',
		'...##########...',
		'................'
	],
	q: [
		'................',
		'..#....##....#..',
		'..##..####..##..',
		'...##.####.##...',
		'...##########...',
		'....########....',
		'.....######.....',
		'......####......',
		'.....######.....',
		'......####......',
		'......####......',
		'.....######.....',
		'....########....',
		'...##########...',
		'...##########...',
		'................'
	],
	r: [
		'................',
		'................',
		'...##.####.##...',
		'...##.####.##...',
		'...##########...',
		'....########....',
		'.....######.....',
		'.....######.....',
		'.....######.....',
		'.....######.....',
		'.....######.....',
		'....########....',
		'....########....',
		'...##########...',
		'...##########...',
		'................'
	],
	b: [
		'................',
		'.......##.......',
		'.......##.......',
		'......####......',
		'.....####o#.....',
		'.....###o##.....',
		'.....######.....',
		'......####......',
		'.....######.....',
		'......####......',
		'......####......',
		'.....######.....',
		'....########....',
		'...##########...',
		'...##########...',
		'................'
	],
	n: [
		'................',
		'.......##.......',
		'......####......',
		'.....######.....',
		'....########....',
		'...##o#######...',
		'..###########...',
		'..#####o#####...',
		'..####..#####...',
		'.......######...',
		'......#######...',
		'......#######...',
		'....#########...',
		'...##########...',
		'...##########...',
		'................'
	],
	p: [
		'................',
		'................',
		'................',
		'................',
		'......####......',
		'.....######.....',
		'.....######.....',
		'.....######.....',
		'......####......',
		'.....######.....',
		'......####......',
		'......####......',
		'.....######.....',
		'....########....',
		'....########....',
		'................'
	]
};

export interface Sprite {
	/** path data per layer: outline, fill, shade, glint */
	o: string;
	f: string;
	s: string;
	h: string;
}

function build(mask: string[]): Sprite {
	const body = (x: number, y: number) => y >= 0 && y < SPRITE_SIZE && x >= 0 && x < SPRITE_SIZE && mask[y][x] === '#';
	const inner = (x: number, y: number) => y >= 0 && y < SPRITE_SIZE && x >= 0 && x < SPRITE_SIZE && mask[y][x] === 'o';
	const layers: Record<keyof Sprite, string[]> = { o: [], f: [], s: [], h: [] };
	const px = (layer: keyof Sprite, x: number, y: number) => layers[layer].push(`M${x} ${y}h1v1h-1z`);
	for (let y = 0; y < SPRITE_SIZE; y++) {
		for (let x = 0; x < SPRITE_SIZE; x++) {
			if (body(x, y)) {
				const lastRow = !body(x, y + 1) && !inner(x, y + 1);
				if (!body(x + 1, y) || lastRow) px('s', x, y);
				else if (!body(x - 1, y) && !body(x, y - 1) && !inner(x, y - 1)) px('h', x, y);
				else px('f', x, y);
			} else if (inner(x, y)) {
				px('o', x, y);
			} else {
				let edge = false;
				for (let dy = -1; dy <= 1 && !edge; dy++) for (let dx = -1; dx <= 1 && !edge; dx++) edge = body(x + dx, y + dy);
				if (edge) px('o', x, y);
			}
		}
	}
	return { o: layers.o.join(''), f: layers.f.join(''), s: layers.s.join(''), h: layers.h.join('') };
}

const SPRITES = Object.fromEntries(PIECE_TYPES.map((type) => [type, build(MASKS[type])])) as Record<string, Sprite>;

export const sprite = (type: string): Sprite => SPRITES[type.toLowerCase()];
