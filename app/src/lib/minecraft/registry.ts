import config from '../../../projects.json';
import type { ProjectConfig, ProjectGroup } from './types';

const file = config as unknown as { groups?: ProjectGroup[]; projects: ProjectConfig[] };

/** Project categories in display order. */
export const groups: ProjectGroup[] = file.groups ?? [];

/** Registered projects, known at build time (used for prerendering). */
export const registry: ProjectConfig[] = file.projects.filter((p) => p.active !== false);

export function getProject(slug: string): ProjectConfig | undefined {
	return registry.find((p) => p.slug === slug);
}

export function getGroup(id: string | undefined): ProjectGroup | undefined {
	return groups.find((g) => g.id === id);
}

/**
 * Projects per group in the order of `groups`; running projects before archived ones.
 * Projects without a known group end up in "Weitere".
 */
export function groupedProjects(): { group: ProjectGroup; projects: ProjectConfig[] }[] {
	const sorted = [...registry.filter((p) => !p.archived), ...registry.filter((p) => p.archived)];
	const result = groups.map((group) => ({
		group,
		projects: sorted.filter((p) => p.group === group.id)
	}));
	const rest = sorted.filter((p) => !getGroup(p.group));
	if (rest.length) result.push({ group: { id: 'other', name: 'Weitere' }, projects: rest });
	return result.filter((r) => r.projects.length);
}
