/** The visitor's account: who is logged in, and the calls to the accounts API (/api/). */

import { tr } from './i18n';
import { st } from './server-text';

export interface User {
	name: string;
	createdAt: string;
	leaderboards: boolean;
	/** Sudoku replays are recorded and shown (to others only with `leaderboards` too) */
	replays: boolean;
}

/** `ready` turns true once the browser knows whether someone is logged in. */
export const account = $state<{ user: User | null; ready: boolean }>({ user: null, ready: false });

export class ApiError extends Error {
	constructor(
		message: string,
		readonly status: number,
		/** the form field the message is about (name, password, current, adult) */
		readonly field?: string
	) {
		super(message);
	}
}

/** GET without a body, POST (JSON) with one. Errors carry the server's German message (errorText translates it). */
export async function api<T>(path: string, body?: object, headers?: Record<string, string>): Promise<T> {
	let res: Response;
	try {
		res = await fetch(`/api/${path}`, {
			method: body ? 'POST' : 'GET',
			headers: { ...(body ? { 'content-type': 'application/json' } : {}), ...headers },
			body: body ? JSON.stringify(body) : undefined
		});
	} catch {
		throw new ApiError(unreachable(), 0);
	}
	const data = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new ApiError(data.error ?? unreachable(), res.status, data.field);
	}
	return data as T;
}

/** Asks the API who is logged in; called once when the site loads. */
export async function loadAccount() {
	try {
		account.user = (await api<{ user: User | null }>('me')).user;
	} catch {
		account.user = null;
	} finally {
		account.ready = true;
	}
}

const unreachable = () =>
	tr('Der Server ist gerade nicht erreichbar. Bitte versuch es gleich nochmal.', 'The server can’t be reached right now. Please try again in a moment.');

/** Message of any error, for a form's error line, in the current language. */
export const errorText = (err: unknown) =>
	err instanceof ApiError ? st(err.message) : tr('Da ist etwas schiefgelaufen. Bitte versuch es gleich nochmal.', 'Something went wrong. Please try again in a moment.');
