<script lang="ts">
	import { Campfire } from '$lib/aio/campfire';
	import Scene from '$lib/aio/Scene.svelte';
</script>

<Scene name="house" make={(canvas, hooks) => new Campfire(canvas, hooks)} />
