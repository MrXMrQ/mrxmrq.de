import { HEIGHT, WIDTH, type Game } from './engine';

/** moves before it disappears in which the super apple blinks */
const SUPER_BLINK = 10;

/** Paints the board in the site's pixel look; colours come from the page's CSS tokens (light and dark field). */
/** Sizes the board so a cell is a whole number of device pixels and narrows the field (the
 * canvas's parent) to exactly that width: the canvas is then shown 1:1. A canvas stretched by a
 * few pixels to fill the field looks blurry. Again on resize and zoom. */
export function fit(canvas: HTMLCanvasElement) {
	const field = canvas.parentElement;
	if (field) field.style.width = '';
	if (!canvas.clientWidth) return; // not laid out yet: the next draw tries again
	const ratio = devicePixelRatio || 1;
	const cell = Math.max(4, Math.floor((canvas.clientWidth * ratio) / WIDTH));
	if (field) field.style.width = `${(cell * WIDTH) / ratio}px`;
	if (canvas.width !== cell * WIDTH || canvas.height !== cell * HEIGHT) {
		canvas.width = cell * WIDTH;
		canvas.height = cell * HEIGHT;
	}
	canvas.dataset.fitted = '';
}

export function draw(canvas: HTMLCanvasElement, game: Game | null) {
	const ctx = canvas.getContext('2d');
	if (!ctx) return;
	if (!('fitted' in canvas.dataset)) fit(canvas);
	const cell = canvas.width / WIDTH;
	const css = getComputedStyle(canvas);
	const color = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;

	ctx.fillStyle = color('--snake-field', '#141425');
	ctx.fillRect(0, 0, canvas.width, canvas.height);
	// faint pixel grid like the game previews
	ctx.fillStyle = color('--snake-grid', 'rgb(255 255 255 / 0.04)');
	for (let x = 0; x < WIDTH; x++) for (let y = 0; y < HEIGHT; y++) if ((x + y) % 2 === 0) ctx.fillRect(x * cell, y * cell, cell, cell);
	if (!game) return;

	const bevel = Math.max(2, Math.round(cell / 8));
	const block = (x: number, y: number, fill: string) => {
		ctx.fillStyle = fill;
		ctx.fillRect(x * cell, y * cell, cell, cell);
		ctx.fillStyle = 'rgb(255 255 255 / 0.28)';
		ctx.fillRect(x * cell, y * cell, cell, bevel);
		ctx.fillStyle = 'rgb(0 0 0 / 0.2)';
		ctx.fillRect(x * cell, (y + 1) * cell - bevel, cell, bevel);
	};

	if (game.apple) block(game.apple[0], game.apple[1], color('--redstone', '#ff645a'));
	// the super apple: gold with a sparkle; it blinks during its last moves
	if (game.super && (game.superLeft > SUPER_BLINK || game.superLeft % 2 === 0)) {
		const [sx, sy] = game.super;
		block(sx, sy, color('--gold', '#ffd83f'));
		const spark = Math.max(2, Math.round(cell / 5));
		ctx.fillStyle = '#fffbe8';
		ctx.fillRect(sx * cell + bevel * 2, sy * cell + bevel * 2, spark, spark);
	}
	game.snake.forEach(([x, y], i) => block(x, y, i === 0 ? color('--emerald', '#4fdf98') : color('--grass', '#67e45b')));

	// eyes look where the snake goes
	const [hx, hy] = game.snake[0];
	const eye = Math.max(2, Math.round(cell / 6));
	const [dx, dy] = { u: [0, -1], d: [0, 1], l: [-1, 0], r: [1, 0] }[game.direction];
	ctx.fillStyle = '#16120f';
	const cx = hx * cell + cell / 2 + (dx * cell) / 5;
	const cy = hy * cell + cell / 2 + (dy * cell) / 5;
	const off = cell / 5;
	ctx.fillRect(Math.round(cx - eye / 2 + dy * off), Math.round(cy - eye / 2 + dx * off), eye, eye);
	ctx.fillRect(Math.round(cx - eye / 2 - dy * off), Math.round(cy - eye / 2 - dx * off), eye, eye);
}
