/**
 * The black hole of /aio/, computed and not painted: light rays are traced once through the
 * Schwarzschild geometry (u = 1/r, u'' = 3u² − u, in units of the hole's mass), and every pixel of
 * the screen learns once what it sees: which part of the sky, bent around the hole, or the shadow,
 * and which rings of the disk, in front and bent over the top. Drawing a frame is then only looking
 * things up, so all of this costs nothing while it runs.
 *
 * No DOM here, so the node tests can check the physics.
 */

/** Rays closer to the hole than this never come back: the radius of its shadow. */
export const CRITICAL = 3 * Math.sqrt(3);

export const DISK_IN = 4.4;
export const DISK_OUT = 21;
export const RINGS = 48;
export const NO_RING = 255;
export const TURN = 256;

const STEP = 0.015;
const LAST = Math.ceil((3.4 * Math.PI) / STEP);
const RAYS_PER_SIDE = 260;
const HORIZON_U = 0.5;
/** how far from the hole the images of the sky are known, in pixels, and how finely */
const SKY_REACH = 400;
const SKY_STEPS = 2;

export type Ray = { b: number; u: Float32Array; end: number; captured: boolean };

/** One ray, followed from the camera: `u[i]` at the angle `i · STEP` it has swept around the hole. */
export function trace(b: number): Ray {
	const u = new Float32Array(LAST + 1);
	const slope = (y: number) => 3 * y * y - y;
	let y = 0;
	let v = 1 / b;
	for (let i = 0; i < LAST; i++) {
		u[i] = y;
		const k1y = v;
		const k1v = slope(y);
		const k2y = v + (k1v * STEP) / 2;
		const k2v = slope(y + (k1y * STEP) / 2);
		const k3y = v + (k2v * STEP) / 2;
		const k3v = slope(y + (k2y * STEP) / 2);
		const k4y = v + k3v * STEP;
		const k4v = slope(y + k3y * STEP);
		y += (STEP / 6) * (k1y + 2 * k2y + 2 * k3y + k4y);
		v += (STEP / 6) * (k1v + 2 * k2v + 2 * k3v + k4v);
		if (y >= HORIZON_U) return { b, u, end: (i + 1) * STEP, captured: true };
		if (y <= 0) {
			// the last stretch to infinity, for a deflection that doesn't jump by whole steps
			return { b, u, end: i * STEP + (STEP * u[i]) / (u[i] - y), captured: false };
		}
	}
	return { b, u, end: LAST * STEP, captured: false };
}

/** How far a passing ray is bent, in radians. */
export const deflection = (ray: Ray) => ray.end - Math.PI;

/** Many rays, dense where the light starts to circle the hole. */
function rays() {
	const list: Ray[] = [];
	for (let i = 0; i < RAYS_PER_SIDE; i++) {
		const near = 0.0015 * Math.pow(CRITICAL / 0.0015, i / (RAYS_PER_SIDE - 1));
		list.push(trace(Math.max(0.03, CRITICAL - near)));
	}
	list.reverse();
	for (let i = 0; i < RAYS_PER_SIDE; i++) list.push(trace(CRITICAL + 0.0015 * Math.pow(60 / 0.0015, i / (RAYS_PER_SIDE - 1))));
	return list;
}

function around(list: Ray[], b: number) {
	let low = 0;
	let high = list.length - 1;
	while (high - low > 1) {
		const mid = (low + high) >> 1;
		if (list[mid].b < b) low = mid;
		else high = mid;
	}
	return { low: list[low], high: list[high] };
}

function nearest(list: Ray[], b: number) {
	const { low, high } = around(list, b);
	return b - low.b < high.b - b ? low : high;
}

/** The deflection between two rays, so what moves past the hole moves without steps. */
function bending(list: Ray[], b: number) {
	const { low, high } = around(list, b);
	if (low.captured) return deflection(high);
	const part = Math.min(1, Math.max(0, (b - low.b) / (high.b - low.b)));
	return deflection(low) + (deflection(high) - deflection(low)) * part;
}

export type LensOptions = {
	W: number;
	H: number;
	cx: number;
	cy: number;
	/** pixels per mass of the hole */
	M: number;
	/** tilt of the disk's plane against the camera, 90° is edge-on */
	tilt: number;
	/** rotation of the whole picture */
	roll: number;
	/** how far behind the hole the sky is, in pixels per radian of deflection and mass */
	depth: number;
};

export type Lens = {
	/** where in the sky each pixel looks, relative to the screen */
	skyX: Int16Array;
	skyY: Int16Array;
	shadow: Uint8Array;
	/** shadow or disk: what hides the stars in front of the sky */
	solid: Uint8Array;
	/** distance to the hole and direction away from it */
	dist: Float32Array;
	outX: Float32Array;
	outY: Float32Array;
	/** ring of the disk, place on the ring (0 to TURN), brightness: the first image and the one bent around */
	ringA: Uint8Array;
	turnA: Uint8Array;
	lightA: Float32Array;
	ringB: Uint8Array;
	turnB: Uint8Array;
	lightB: Float32Array;
	/** the other way round: where a point of the sky shows up (`skyImages`) */
	images: Float32Array;
};

function brightness(r: number) {
	const inner = Math.min(1, 0.25 + (r - DISK_IN) / 1.4);
	const outer = Math.min(1, (DISK_OUT - r) / 8);
	return Math.pow(DISK_IN / r, 1.25) * inner * outer * outer;
}

/**
 * Every pixel knows which point of the sky it sees; this is the same bend read backwards. For a
 * signed distance on the sky, how far from the hole its image is on the screen.
 */
function skyImages(all: Ray[], M: number, depth: number) {
	const seen = (rho: number) => rho - depth * M * Math.min(bending(all, rho / M), 7);
	const images = new Float32Array(2 * SKY_REACH * SKY_STEPS + 1);
	let low = CRITICAL * M + 0.01;
	for (let i = 0; i < images.length; i++) {
		const target = i / SKY_STEPS - SKY_REACH;
		let high = low;
		while (seen(high) < target) high += 1;
		for (let k = 0; k < 24; k++) {
			const mid = (low + high) / 2;
			if (seen(mid) < target) low = mid;
			else high = mid;
		}
		images[i] = low = high;
	}
	return images;
}

/**
 * The two images of a point of the sky, as distances from the hole: `near` on the point's own side,
 * `bent` on the far side of the hole, close to the shadow.
 */
export function imagesOf(images: Float32Array, distance: number) {
	const at = (place: number) => {
		const i = Math.min(images.length - 2, Math.max(0, Math.floor(place)));
		return images[i] + (images[i + 1] - images[i]) * (place - i);
	};
	return { near: at((SKY_REACH + distance) * SKY_STEPS), bent: at((SKY_REACH - distance) * SKY_STEPS) };
}

export function lensMap({ W, H, cx, cy, M, tilt, roll, depth }: LensOptions): Lens {
	const all = rays();
	const n = W * H;
	const lens: Lens = {
		skyX: new Int16Array(n),
		skyY: new Int16Array(n),
		shadow: new Uint8Array(n),
		solid: new Uint8Array(n),
		dist: new Float32Array(n),
		outX: new Float32Array(n),
		outY: new Float32Array(n),
		ringA: new Uint8Array(n).fill(NO_RING),
		turnA: new Uint8Array(n),
		lightA: new Float32Array(n),
		ringB: new Uint8Array(n).fill(NO_RING),
		turnB: new Uint8Array(n),
		lightB: new Float32Array(n),
		images: skyImages(all, M, depth)
	};
	const cosRoll = Math.cos(roll);
	const sinRoll = Math.sin(roll);
	const cosTilt = Math.cos(tilt);
	const sinTilt = Math.sin(tilt);
	const ringScale = RINGS / Math.log(DISK_OUT / DISK_IN);

	for (let y = 0, i = 0; y < H; y++) {
		for (let x = 0; x < W; x++, i++) {
			const dx = x + 0.5 - cx;
			const dy = cy - y - 0.5;
			const rho = Math.max(0.01, Math.hypot(dx, dy));
			lens.dist[i] = rho;
			lens.outX[i] = dx / rho;
			lens.outY[i] = -dy / rho;

			const b = rho / M;
			const ray = nearest(all, b);
			if (ray.captured) {
				lens.shadow[i] = 1;
				lens.solid[i] = 1;
			} else {
				const seen = rho - depth * M * Math.min(deflection(ray), 7);
				lens.skyX[i] = Math.round(cx + (dx / rho) * seen);
				lens.skyY[i] = Math.round(cy - (dy / rho) * seen);
			}

			// The ray's plane holds the camera and this pixel; it crosses the disk's plane every half turn
			const across = (dx * cosRoll + dy * sinRoll) / rho;
			const up = (dy * cosRoll - dx * sinRoll) / rho;
			let crossing = Math.atan2(-cosTilt, sinTilt * up);
			if (crossing <= 0) crossing += Math.PI;
			let hits = 0;
			for (let k = 0; k < 3 && hits < 2; k++) {
				const phi = crossing + k * Math.PI;
				if (phi >= ray.end) break;
				const r = 1 / ray.u[Math.min(LAST, Math.round(phi / STEP))];
				if (!(r >= DISK_IN && r < DISK_OUT)) continue;
				const onA = Math.sin(phi) * across;
				const onB = Math.sin(phi) * up * cosTilt - Math.cos(phi) * sinTilt;
				const angle = Math.atan2(onB, onA);
				// the side turning towards the camera is brighter, the depth of the well dims all of it
				const speed = Math.min(0.62, Math.sqrt(1 / r));
				const doppler = Math.sqrt(1 - speed * speed) / (1 + speed * sinTilt * Math.cos(angle));
				const light = brightness(r) * Math.pow(doppler * Math.sqrt(1 - 2 / r), 2.4) * (k === 0 ? 1 : 0.7);
				const ring = Math.min(RINGS - 1, Math.floor(Math.log(r / DISK_IN) * ringScale));
				const turn = Math.floor(((angle + Math.PI) / (2 * Math.PI)) * TURN) & (TURN - 1);
				if (hits === 0) {
					lens.ringA[i] = ring;
					lens.turnA[i] = turn;
					lens.lightA[i] = light;
				} else {
					lens.ringB[i] = ring;
					lens.turnB[i] = turn;
					lens.lightB[i] = light;
				}
				hits++;
				lens.solid[i] = 1;
			}

			// the thin ring of light that has circled the hole
			const edge = Math.abs(b - CRITICAL - 0.12);
			if (hits === 0 && edge < 0.75 / M + 0.06) {
				lens.ringA[i] = 0;
				lens.turnA[i] = Math.floor(((Math.atan2(up, across) + Math.PI) / (2 * Math.PI)) * TURN) & (TURN - 1);
				lens.lightA[i] = 0.55 * (1 - 0.5 * across);
				lens.solid[i] = 1;
			}
		}
	}
	return lens;
}

/** The speed of a ring, in turns per second, for a hole whose inner edge turns once in `period`. */
export function ringSpeed(ring: number, period: number) {
	const r = DISK_IN * Math.exp(((ring + 0.5) / RINGS) * Math.log(DISK_OUT / DISK_IN));
	return Math.pow(DISK_IN / r, 1.5) / period;
}
