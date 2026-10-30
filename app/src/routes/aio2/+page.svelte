<script lang="ts">
	import { Space } from '$lib/aio/space';
	import Scene from '$lib/aio/Scene.svelte';
</script>

<Scene name="space" make={(canvas, hooks) => new Space(canvas, hooks)} />
