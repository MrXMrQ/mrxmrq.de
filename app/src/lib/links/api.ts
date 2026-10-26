/** Calls of Pixel-Link to the API (/api/links/…); errors carry the server's German message. */

import { api } from '$lib/account.svelte';
import type { CheckResult, Link, LinkList, LinkStats, Quota } from './logic';

export interface NewLink {
	target: string;
	alias?: string;
	expiresAt?: string;
}

export interface LinkChange {
	target?: string;
	enabled?: boolean;
	/** null clears the expiry date */
	expiresAt?: string | null;
}

export const listLinks = () => api<LinkList>('links');

export const createLink = (body: NewLink) => api<{ link: Link; quota: Quota }>('links', body);

export const changeLink = (id: number, body: LinkChange) => api<{ link: Link }>(`links/${id}`, body);

export const deleteLink = (id: number) => api<{ ok: true; quota: Quota }>(`links/${id}/delete`, {});

export const linkStats = (id: number, days: number) => api<LinkStats>(`links/${id}/stats?days=${days}`);

export const checkLink = (code: string) => api<CheckResult>(`links/check/${encodeURIComponent(code)}`);

export const reportLink = (code: string) => api<{ ok: true }>('links/report', { code });
