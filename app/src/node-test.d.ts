// The few Node built-ins the logic tests use (`npm run test:games` runs them with `node --test`),
// declared here instead of pulling in @types/node.

declare module 'node:test' {
	export function test(name: string, fn: () => void | Promise<void>): void;
}

declare module 'node:assert/strict' {
	interface Assert {
		(value: unknown, message?: string): asserts value;
		ok(value: unknown, message?: string): asserts value;
		equal(actual: unknown, expected: unknown, message?: string): void;
		notEqual(actual: unknown, expected: unknown, message?: string): void;
		deepEqual(actual: unknown, expected: unknown, message?: string): void;
		match(value: string, pattern: RegExp, message?: string): void;
		throws(fn: () => unknown, message?: string): void;
	}
	const assert: Assert;
	export default assert;
}
