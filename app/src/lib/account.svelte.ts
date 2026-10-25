/** The visitor's account: who is logged in, and the calls to the accounts API (/api/). */

export interface User {
	name: string;
	createdAt: string;
	leaderboards: boolean;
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

/** GET without a body, POST (JSON) with one. Errors carry the server's German message. */
export async function api<T>(path: string, body?: object, headers?: Record<string, string>): Promise<T> {
	let res: Response;
	try {
		res = await fetch(`/api/${path}`, {
			method: body ? 'POST' : 'GET',
			headers: { ...(body ? { 'content-type': 'application/json' } : {}), ...headers },
			body: body ? JSON.stringify(body) : undefined
		});
	} catch {
		throw new ApiError('Der Server ist gerade nicht erreichbar. Bitte versuch es gleich nochmal.', 0);
	}
	const data = await res.json().catch(() => ({}));
	if (!res.ok) {
		throw new ApiError(data.error ?? 'Der Server ist gerade nicht erreichbar. Bitte versuch es gleich nochmal.', res.status, data.field);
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

/** Message of any error, for a form's error line. */
export const errorText = (err: unknown) =>
	err instanceof ApiError ? err.message : 'Da ist etwas schiefgelaufen. Bitte versuch es gleich nochmal.';
