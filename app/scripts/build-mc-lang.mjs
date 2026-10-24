// Generates stats-exporter/minecraft-de.json: German names of blocks, items, entities and
// advancements, death message templates (English → German) and the list of placeable blocks.
//
//   node scripts/build-mc-lang.mjs <server.jar> [version]
//
// <server.jar>  a vanilla or Paper server jar (contains en_us.json and the advancement data),
//               e.g. /home/server/worlds/minecraft-craft-attack-1/versions/26.3/paper-26.3.jar
// [version]     Minecraft version whose German language file is downloaded from Mojang
//               (default: the latest release)
//
// Needs `unzip` and internet access. Run it again after a Minecraft update.

import { execFileSync } from 'node:child_process';
import { writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const [jar, wanted] = process.argv.slice(2);
if (!jar) {
	console.error('usage: node scripts/build-mc-lang.mjs <server.jar> [version]');
	process.exit(1);
}

const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'stats-exporter', 'minecraft-de.json');
const MANIFEST = 'https://piston-meta.mojang.com/mc/game/version_manifest_v2.json';

const getJson = async (url) => {
	const res = await fetch(url);
	if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
	return res.json();
};

const unzip = (...args) => execFileSync('unzip', args, { maxBuffer: 256 * 1024 ** 2 }).toString();
const fromJar = (path) => JSON.parse(unzip('-p', jar, path));
const listJar = (prefix) =>
	unzip('-Z1', jar)
		.split('\n')
		.filter((p) => p.startsWith(prefix) && p.endsWith('.json'));

// German language file from Mojang's asset index
const manifest = await getJson(MANIFEST);
const version = wanted ?? manifest.latest.release;
const entry = manifest.versions.find((v) => v.id === version);
if (!entry) throw new Error(`unknown version ${version}`);
const assetIndex = await getJson((await getJson(entry.url)).assetIndex.url);
const hash = assetIndex.objects['minecraft/lang/de_de.json'].hash;
const de = await getJson(`https://resources.download.minecraft.net/${hash.slice(0, 2)}/${hash}`);
const en = fromJar('assets/minecraft/lang/en_us.json');

const byPrefix = (lang, prefix) =>
	Object.fromEntries(
		Object.entries(lang)
			.filter(([k]) => k.startsWith(prefix) && !k.slice(prefix.length).includes('.'))
			.map(([k, v]) => [k.slice(prefix.length), v])
	);

const blocks = byPrefix(de, 'block.minecraft.');
const items = byPrefix(de, 'item.minecraft.');
const entities = byPrefix(de, 'entity.minecraft.');

// English entity name → id, to translate mob names inside death messages
const entityIds = Object.fromEntries(
	Object.entries(byPrefix(en, 'entity.minecraft.')).map(([id, name]) => [name, id])
);
// English item/block name → id, for "[Diamond Sword]" in death messages
const itemIds = Object.fromEntries(
	[...Object.entries(byPrefix(en, 'block.minecraft.')), ...Object.entries(byPrefix(en, 'item.minecraft.'))].map(
		([id, name]) => [name, id]
	)
);

// Advancements that are announced in chat (root advancements and recipes are not)
const advancements = {};
for (const path of listJar('data/minecraft/advancement/')) {
	const id = path.slice('data/minecraft/advancement/'.length, -'.json'.length);
	if (id.startsWith('recipes/')) continue;
	const { display } = fromJar(path);
	if (!display || display.announce_to_chat === false) continue;
	const key = display.title?.translate;
	advancements[id] = {
		title: de[key] ?? en[key] ?? id,
		description: de[display.description?.translate] ?? '',
		frame: display.frame ?? 'task',
		...(display.hidden ? { hidden: true } : {})
	};
}

// Death messages: every "death.*" template with the victim (%1$s) that exists in both
// languages; mob and player variants often share the English text, keep one of them
const deaths = [
	...new Map(
		Object.keys(en)
			.filter((k) => k.startsWith('death.') && de[k] && en[k].includes('%1$s'))
			.map((k) => [en[k], de[k]])
	)
];

// Blocks that can be placed: every block with a loot table (stats count placing in "used")
const placeable = listJar('data/minecraft/loot_table/blocks/')
	.map((p) => p.slice('data/minecraft/loot_table/blocks/'.length, -'.json'.length))
	.filter((id) => items[id] || blocks[id])
	.sort();

const data = { version, blocks, items, entities, entityIds, itemIds, advancements, deaths, placeable };
await writeFile(OUT, JSON.stringify(data));
console.log(
	`minecraft-de.json for ${version}: ${Object.keys(blocks).length} blocks, ${Object.keys(items).length} items, ` +
		`${Object.keys(entities).length} entities, ${Object.keys(advancements).length} advancements, ` +
		`${deaths.length} death messages, ${placeable.length} placeable blocks`
);
