/** Reactive data loader that refreshes periodically while a page is mounted. */
export class Live<T> {
	data = $state<T | undefined>();
	error = $state<string | null>(null);
	loading = $state(true);

	#load: () => Promise<T>;

	constructor(load: () => Promise<T>) {
		this.#load = load;
	}

	async refresh() {
		try {
			this.data = await this.#load();
			this.error = null;
		} catch (err) {
			this.error = err instanceof Error ? err.message : String(err);
		} finally {
			this.loading = false;
		}
	}

	/** Loads now and every `intervalMs`; returns a cleanup function for $effect. */
	start(intervalMs = 60_000) {
		this.refresh();
		const id = setInterval(() => this.refresh(), intervalMs);
		return () => clearInterval(id);
	}
}
