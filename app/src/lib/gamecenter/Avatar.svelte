<script lang="ts">
	/**
	 * A player's pixel avatar: a mirrored 5 × 5 pattern in a tone, both taken from the name, so
	 * everyone keeps theirs without uploading anything (accounts have no pictures).
	 */
	let { name, size = 40 }: { name: string; size?: number } = $props();

	const TONES = ['grass', 'emerald', 'diamond', 'gold', 'redstone', 'lava', 'sky', 'amethyst', 'pink', 'lapis'];

	/** FNV-1a over the lower-case name: the same name, the same avatar */
	function hash(text: string): number {
		let h = 0x811c9dc5;
		for (const ch of text.toLowerCase()) {
			h ^= ch.codePointAt(0)!;
			h = Math.imul(h, 0x01000193) >>> 0;
		}
		return h;
	}

	const h = $derived(hash(name));
	const tone = $derived(TONES[h % TONES.length]);
	const d = $derived.by(() => {
		let path = '';
		for (let y = 0; y < 5; y++) {
			for (let x = 0; x < 3; x++) {
				if ((h >>> (y * 3 + x + 4)) & 1) {
					path += `M${x + 1} ${y + 1}h1v1h-1z`;
					if (x < 2) path += `M${5 - x} ${y + 1}h1v1h-1z`;
				}
			}
		}
		return path;
	});
</script>

<span class="avatar" data-tone={tone} style:--size="{size}px" aria-hidden="true">
	<svg viewBox="0 0 7 7" width={size} height={size} shape-rendering="crispEdges">
		<path fill="currentColor" {d} />
	</svg>
</span>

<style>
	.avatar {
		display: inline-grid;
		flex: none;
		width: var(--size);
		height: var(--size);
		margin: 3px;
		background: var(--tone);
		color: color-mix(in srgb, var(--tone) 35%, #1c1410);
		box-shadow: var(--bevel), var(--outline-thin);
	}
</style>
