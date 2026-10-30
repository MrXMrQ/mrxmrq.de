/**
 * Everybody with the page open flies a little ship (at the campfire: a firefly): it follows the
 * pointer and is shown on all screens, also on the LCD. Places are 0 to 1 across the window, so a
 * ship is in the same part of the picture on a phone and on the cooler.
 */

const IDLE_SECONDS = 5;
const TRAIL = 9;
const OWN = -1;

export type Ship = { id: number; x: number; y: number; toX: number; toY: number; angle: number; idle: number; trail: [number, number][] };

const PAINT = ['#7fe3ff', '#ff8fd0', '#a6ff7a', '#ffd35a', '#c6a1ff', '#ff9a5c', '#6fffd0', '#ff6f7f'];

export class Ships {
	readonly fleet = new Map<number, Ship>();
	/** this page's ship on the server */
	you = 0;

	private place(id: number, x: number, y: number) {
		const ship = this.fleet.get(id);
		if (ship) {
			ship.toX = x;
			ship.toY = y;
			ship.idle = 0;
		} else {
			this.fleet.set(id, { id, x, y, toX: x, toY: y, angle: 0, idle: 0, trail: [] });
		}
	}

	/** this page's own ship follows the pointer at once */
	own(x: number, y: number) {
		this.place(OWN, x, y);
	}

	get mine() {
		return this.fleet.get(OWN);
	}

	/** gone: the next move of the pointer brings a new one */
	loseMine() {
		this.fleet.delete(OWN);
	}

	receive(ships: [number, number, number][]) {
		for (const [id, x, y] of ships) {
			if (id !== this.you) this.place(id, x, y);
		}
	}

	/** Ease towards the last known place, and say goodbye to who stopped moving. */
	step(dt: number) {
		for (const ship of this.fleet.values()) {
			ship.idle += dt;
			if (ship.idle > IDLE_SECONDS) {
				this.fleet.delete(ship.id);
				continue;
			}
			const ease = Math.min(1, dt * (ship.id === OWN ? 16 : 7));
			const dx = (ship.toX - ship.x) * ease;
			const dy = (ship.toY - ship.y) * ease;
			if (Math.abs(dx) + Math.abs(dy) > 0.0004) {
				ship.angle = Math.atan2(dy * 9, dx * 16);
				ship.trail.push([ship.x, ship.y]);
			} else {
				ship.trail.shift();
			}
			if (ship.trail.length > TRAIL) ship.trail.shift();
			ship.x += dx;
			ship.y += dy;
		}
	}

	paint(ship: Ship) {
		return PAINT[(ship.id === OWN ? this.you : ship.id) % PAINT.length];
	}
}

const HULL: [number, number][] = [[-1, 0], [0, 0], [1, 0], [2, 0], [0, -1], [0, 1], [-1, -1], [-1, 1], [-2, -2], [-2, 2]];

export function drawShip(ctx: CanvasRenderingContext2D, ships: Ships, ship: Ship, W: number, H: number, t: number) {
	const paint = ships.paint(ship);
	const fade = Math.min(1, (IDLE_SECONDS - ship.idle) * 2);
	ctx.fillStyle = paint;
	ship.trail.forEach(([x, y], i) => {
		ctx.globalAlpha = fade * ((i + 1) / (ship.trail.length + 1)) * 0.55;
		ctx.fillRect(Math.round(x * W), Math.round(y * H), 1, 1);
	});
	ctx.globalAlpha = fade;
	const cos = Math.cos(ship.angle);
	const sin = Math.sin(ship.angle);
	const cx = Math.round(ship.x * W);
	const cy = Math.round(ship.y * H);
	for (const [x, y] of HULL) ctx.fillRect(cx + Math.round(x * cos - y * sin), cy + Math.round(x * sin + y * cos), 1, 1);
	ctx.fillStyle = '#ffffff';
	ctx.fillRect(cx + Math.round(2 * cos), cy + Math.round(2 * sin), 1, 1);
	ctx.fillStyle = Math.sin(t * 40) > 0 ? '#ffd35a' : '#ff7a3c';
	ctx.fillRect(cx - Math.round(3 * cos), cy - Math.round(3 * sin), 1, 1);
	ctx.globalAlpha = 1;
}

export function drawFirefly(ctx: CanvasRenderingContext2D, ships: Ships, ship: Ship, W: number, H: number, t: number) {
	const paint = ships.paint(ship);
	const fade = Math.min(1, (IDLE_SECONDS - ship.idle) * 2) * (0.7 + Math.sin(t * 5 + ship.id) * 0.3);
	const cx = Math.round(ship.x * W);
	const cy = Math.round(ship.y * H);
	ctx.fillStyle = paint;
	ctx.globalAlpha = fade * 0.3;
	ctx.fillRect(cx - 2, cy - 1, 5, 3);
	ctx.fillRect(cx - 1, cy - 2, 3, 5);
	ctx.globalAlpha = fade;
	ctx.fillRect(cx, cy, 2, 2);
	ctx.globalAlpha = 1;
}
