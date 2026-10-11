import projects from '../../../projects.json';
import type { ProjectConfig } from './types';

/** Registered projects, known at build time (used for prerendering). */
export const registry: ProjectConfig[] = (projects as ProjectConfig[]).filter(
	(p) => p.active !== false
);

export function getProject(slug: string): ProjectConfig | undefined {
	return registry.find((p) => p.slug === slug);
}
