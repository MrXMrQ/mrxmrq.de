// Minimal Minecraft Server List Ping (Java Edition, 1.7+ protocol).
// Returns { reachable, online: [{ name, uuid }], count, max }; never throws.

import { connect } from 'node:net';

function varInt(value) {
	const bytes = [];
	let v = value >>> 0;
	do {
		let byte = v & 0x7f;
		v >>>= 7;
		if (v !== 0) byte |= 0x80;
		bytes.push(byte);
	} while (v !== 0);
	return Buffer.from(bytes);
}

function readVarInt(buf, offset) {
	let value = 0;
	for (let i = 0; i < 5; i++) {
		if (offset + i >= buf.length) return null;
		const byte = buf[offset + i];
		value |= (byte & 0x7f) << (7 * i);
		if ((byte & 0x80) === 0) return { value, size: i + 1 };
	}
	throw new Error('VarInt too long');
}

function packet(id, ...fields) {
	const body = Buffer.concat([varInt(id), ...fields]);
	return Buffer.concat([varInt(body.length), body]);
}

function string(s) {
	const b = Buffer.from(s, 'utf8');
	return Buffer.concat([varInt(b.length), b]);
}

function ushort(n) {
	const b = Buffer.alloc(2);
	b.writeUInt16BE(n);
	return b;
}

const OFFLINE = { reachable: false, online: [], count: 0, max: 0 };

export function ping(host, port = 25565, timeoutMs = 3000) {
	return new Promise((resolve) => {
		let buf = Buffer.alloc(0);
		let settled = false;
		const socket = connect({ host, port });

		const finish = (result) => {
			if (settled) return;
			settled = true;
			socket.destroy();
			resolve(result);
		};

		socket.setTimeout(timeoutMs, () => finish(OFFLINE));
		socket.on('error', () => finish(OFFLINE));
		socket.on('close', () => finish(OFFLINE));

		socket.on('connect', () => {
			socket.write(packet(0x00, varInt(-1), string(host), ushort(port), varInt(1)));
			socket.write(packet(0x00));
		});

		socket.on('data', (chunk) => {
			buf = Buffer.concat([buf, chunk]);
			try {
				const length = readVarInt(buf, 0);
				if (!length || buf.length < length.size + length.value) return;
				let offset = length.size;
				offset += readVarInt(buf, offset).size; // packet id
				const strLen = readVarInt(buf, offset);
				offset += strLen.size;
				const status = JSON.parse(buf.subarray(offset, offset + strLen.value).toString('utf8'));
				const sample = (status.players?.sample ?? [])
					.filter((p) => p.id && p.id !== '00000000-0000-0000-0000-000000000000')
					.map((p) => ({ name: p.name, uuid: p.id }));
				finish({
					reachable: true,
					online: sample,
					count: status.players?.online ?? sample.length,
					max: status.players?.max ?? 0
				});
			} catch {
				finish(OFFLINE);
			}
		});
	});
}
