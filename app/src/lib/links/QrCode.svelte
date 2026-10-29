<script lang="ts">
	import { tr } from '$lib/i18n';
	import qrcode from 'qrcode-generator';

	/** QR code of a short link as pixel squares, with downloads as SVG and PNG. Always dark on
	 * light (also in the dark theme), or many scanners don't read it. */
	let { text, name }: { text: string; name: string } = $props();

	const QUIET = 4; // modules of white border the standard asks for
	const INK = '#16120f';
	const PAPER = '#fffdf8';

	const qr = $derived.by(() => {
		const code = qrcode(0, 'M');
		code.addData(text);
		code.make();
		return code;
	});
	const modules = $derived(qr.getModuleCount());
	const size = $derived(modules + QUIET * 2);
	const path = $derived.by(() => {
		let d = '';
		for (let row = 0; row < modules; row++)
			for (let col = 0; col < modules; col++) if (qr.isDark(row, col)) d += `M${col + QUIET} ${row + QUIET}h1v1h-1z`;
		return d;
	});
	const svg = $derived(
		`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" width="${size * 10}" height="${size * 10}" shape-rendering="crispEdges">` +
			`<rect width="${size}" height="${size}" fill="${PAPER}"/><path fill="${INK}" d="${path}"/></svg>`
	);

	function save(blob: Blob, ext: string) {
		const url = URL.createObjectURL(blob);
		Object.assign(document.createElement('a'), { href: url, download: `pixel-link-${name}.${ext}` }).click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}

	function savePng() {
		const scale = 16;
		const canvas = Object.assign(document.createElement('canvas'), { width: size * scale, height: size * scale });
		const ctx = canvas.getContext('2d')!;
		ctx.fillStyle = PAPER;
		ctx.fillRect(0, 0, canvas.width, canvas.height);
		ctx.fillStyle = INK;
		for (let row = 0; row < modules; row++)
			for (let col = 0; col < modules; col++)
				if (qr.isDark(row, col)) ctx.fillRect((col + QUIET) * scale, (row + QUIET) * scale, scale, scale);
		canvas.toBlob((blob) => blob && save(blob, 'png'));
	}
</script>

<figure class="qr">
	<svg viewBox="0 0 {size} {size}" shape-rendering="crispEdges" role="img" aria-label={tr(`QR-Code für ${text}`, `QR code for ${text}`)}>
		<rect width={size} height={size} fill={PAPER} />
		<path fill={INK} d={path} />
	</svg>
	<figcaption>
		<button class="btn small" type="button" onclick={() => save(new Blob([svg], { type: 'image/svg+xml' }), 'svg')}>SVG</button>
		<button class="btn small" type="button" onclick={savePng}>PNG</button>
	</figcaption>
</figure>

<style>
	.qr {
		display: grid;
		justify-items: center;
		gap: 8px;
		margin: 0;
	}

	svg {
		display: block;
		width: 168px;
		height: 168px;
		box-shadow: var(--outline);
		margin: var(--px);
		image-rendering: pixelated;
	}

	figcaption {
		display: flex;
		gap: 4px;
	}

	.btn {
		margin-block: 0;
	}
</style>
