<script lang="ts">
	import LegalText from '$lib/components/LegalText.svelte';
	import PageHero from '$lib/components/PageHero.svelte';
	import { OPERATOR } from '$lib/legal';
</script>

<svelte:head>
	<title>Impressum · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<PageHero eyebrow="Rechtliches" title="Impressum" />

<LegalText>
	<h2>Angaben gemäß § 5 DDG</h2>
	<address>
		{OPERATOR.name}<br />
		{OPERATOR.street}<br />
		{OPERATOR.city}<br />
		Deutschland
	</address>

	<h2>Kontakt</h2>
	<p>E-Mail: <a href="mailto:{OPERATOR.email}">{OPERATOR.email}</a></p>

	<h2>Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV</h2>
	<address>
		{OPERATOR.name}<br />
		{OPERATOR.street}<br />
		{OPERATOR.city}
	</address>

	<h2>Hinweis</h2>
	<p>
		mrxmrq.de ist eine private, nicht kommerzielle Website. Es gibt keine Werbung und keine kostenpflichtigen
		Angebote.
	</p>
	<p>
		Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt und nicht mit Mojang oder Microsoft
		verbunden. Minecraft ist eine Marke von Mojang Synergies AB.
	</p>
	<p>Wie diese Website mit Daten umgeht, steht in der <a href="/datenschutz/">Datenschutzerklärung</a>.</p>
</LegalText>
