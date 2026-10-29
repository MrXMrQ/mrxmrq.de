<script lang="ts">
	import { tr } from '$lib/i18n';
	import { fmtDuration } from './format';

	/** Minutes played per hour of the day as 24 pixel bars. */
	let { hours }: { hours: number[] } = $props();

	const max = $derived(Math.max(1, ...hours));
	const best = $derived(hours.indexOf(Math.max(...hours)));
	const label = $derived(
		tr(
			`Spielzeit nach Uhrzeit. Am meisten zwischen ${best} und ${(best + 1) % 24} Uhr.`,
			`Play time by hour of day. Most between ${best}:00 and ${(best + 1) % 24}:00.`
		)
	);
</script>

<div class="chart" role="img" aria-label={label}>
	{#each hours as minutes, hour (hour)}
		<div class="col" class:best={hour === best && minutes > 0} title={`${hour}–${(hour + 1) % 24}${tr(' Uhr', ':00')}: ${fmtDuration(minutes * 60)}`}>
			<span class="bar" style:--h={minutes / max} style:--i={hour}></span>
			<span class="hour num">{hour % 3 === 0 ? hour : ''}</span>
		</div>
	{/each}
</div>

<style>
	.chart {
		display: grid;
		grid-template-columns: repeat(24, minmax(0, 1fr));
		align-items: end;
		gap: 4px;
		height: 200px;
		padding: 16px 16px 8px;
	}

	.col {
		display: flex;
		flex-direction: column;
		justify-content: flex-end;
		align-items: center;
		gap: 6px;
		height: 100%;
	}

	.bar {
		display: block;
		width: 100%;
		height: max(4px, calc(var(--h) * (100% - 22px)));
		background: linear-gradient(
			to right,
			color-mix(in srgb, var(--tone) 60%, #fff) 0 3px,
			var(--tone) 3px calc(100% - 3px),
			color-mix(in srgb, var(--tone) 70%, #000) calc(100% - 3px)
		);
		box-shadow: 0 0 0 2px var(--line);
		transform-origin: bottom;
		animation: grow-up 700ms var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
	}

	.best .bar {
		background: var(--gold);
	}

	/* small labels in the body font: Monocraft is not sharp at this size */
	.hour {
		height: 16px;
		font-family: var(--font-body);
		font-size: 0.75rem;
		font-weight: 700;
		line-height: 16px;
		opacity: 0.75;
	}

	@media (max-width: 560px) {
		.chart {
			gap: 2px;
			padding-inline: 8px;
		}
	}

	@keyframes grow-up {
		from {
			transform: scaleY(0);
		}
	}
</style>
