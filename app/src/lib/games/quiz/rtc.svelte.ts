/**
 * Camera pictures between the seats of a lobby: WebRTC, video only (voice is in Discord), small
 * (320 × 240, 15 fps) because everyone sends to everyone. The WebSocket only carries the
 * handshake ("signal"); the pictures go browser to browser. STUN from Cloudflare helps the
 * browsers find each other; there is no relay, so in rare networks a picture stays black.
 *
 * A connection shows both browsers' IP addresses to each other and to the STUN service, so a seat
 * only takes part with its consent: its camera is on, or it chose to see the others' (`watch`).
 * Without it, offers are ignored here and the server doesn't even pass them on.
 *
 * Each pair uses the "perfect negotiation" pattern: either side may switch its camera on or off
 * at any time; when both offer at once, the polite side (the larger id) gives way.
 */

import { tr } from '$lib/i18n';

const ICE: RTCIceServer[] = [{ urls: 'stun:stun.cloudflare.com:3478' }];
const VIDEO: MediaTrackConstraints = { width: { ideal: 320 }, height: { ideal: 240 }, frameRate: { ideal: 15, max: 15 } };

interface Peer {
	pc: RTCPeerConnection;
	polite: boolean;
	makingOffer: boolean;
	ignoreOffer: boolean;
	senders: RTCRtpSender[];
}

type Signal = { description?: RTCSessionDescriptionInit; candidate?: RTCIceCandidateInit };

export class Cameras {
	/** pictures by seat id, the own one included */
	streams = $state<Record<string, MediaStream>>({});
	on = $state(false);
	/** agreed to see the others' cameras without sending one */
	watching = $state(false);
	error = $state<string | null>(null);

	private local: MediaStream | null = null;
	private peers = new Map<string, Peer>();

	constructor(
		private readonly me: string,
		private readonly send: (to: string, data: Signal) => void
	) {}

	private peer(id: string): Peer {
		const known = this.peers.get(id);
		if (known) return known;
		const pc = new RTCPeerConnection({ iceServers: ICE });
		const peer: Peer = { pc, polite: this.me > id, makingOffer: false, ignoreOffer: false, senders: [] };
		pc.onnegotiationneeded = async () => {
			try {
				peer.makingOffer = true;
				await pc.setLocalDescription();
				this.send(id, { description: pc.localDescription!.toJSON() });
			} catch {
				// the next negotiation tries again
			} finally {
				peer.makingOffer = false;
			}
		};
		pc.onicecandidate = ({ candidate }) => candidate && this.send(id, { candidate: candidate.toJSON() });
		pc.ontrack = ({ streams: [stream] }) => {
			if (stream) this.streams = { ...this.streams, [id]: stream };
		};
		pc.onconnectionstatechange = () => {
			if (pc.connectionState === 'failed') pc.restartIce();
		};
		if (this.local) for (const track of this.local.getTracks()) peer.senders.push(pc.addTrack(track, this.local));
		this.peers.set(id, peer);
		return peer;
	}

	/** A handshake message from another seat (relayed by the WebSocket). */
	async signal(from: string, data: Signal) {
		if (!this.on && !this.watching) return;
		const peer = this.peer(from);
		const pc = peer.pc;
		try {
			if (data.description) {
				const offer = data.description.type === 'offer';
				const collision = offer && (peer.makingOffer || pc.signalingState !== 'stable');
				peer.ignoreOffer = !peer.polite && collision;
				if (peer.ignoreOffer) return;
				await pc.setRemoteDescription(data.description);
				if (offer) {
					await pc.setLocalDescription();
					this.send(from, { description: pc.localDescription!.toJSON() });
				}
			} else if (data.candidate) {
				try {
					await pc.addIceCandidate(data.candidate);
				} catch (err) {
					if (!peer.ignoreOffer) throw err;
				}
			}
		} catch {
			// a broken handshake: the picture of this seat stays off
		}
	}

	/** Switches the own camera on and sends it to the given seats. */
	async start(others: string[]): Promise<boolean> {
		this.error = null;
		try {
			this.local = await navigator.mediaDevices.getUserMedia({ video: VIDEO, audio: false });
		} catch {
			this.error = tr('Die Kamera ist nicht erlaubt oder nicht vorhanden.', 'The camera isn’t allowed or isn’t there.');
			return false;
		}
		this.streams = { ...this.streams, [this.me]: this.local };
		this.on = true;
		for (const peer of this.peers.values()) {
			for (const track of this.local.getTracks()) peer.senders.push(peer.pc.addTrack(track, this.local));
		}
		this.sync(others);
		return true;
	}

	stop() {
		for (const track of this.local?.getTracks() ?? []) track.stop();
		for (const peer of this.peers.values()) {
			for (const sender of peer.senders) {
				try {
					peer.pc.removeTrack(sender);
				} catch {
					// connection already closed
				}
			}
			peer.senders = [];
		}
		this.local = null;
		const { [this.me]: _own, ...rest } = this.streams;
		this.streams = rest;
		this.on = false;
		if (!this.watching) this.dropAll();
	}

	/** Agrees to see the others' cameras, or takes that back. */
	watch(on: boolean) {
		this.watching = on;
		if (!on && !this.on) this.dropAll();
	}

	/** The seats that are there now: connections to new ones (while sending), none to gone ones. */
	sync(others: string[]) {
		for (const id of this.peers.keys()) if (!others.includes(id)) this.drop(id);
		if (this.on) for (const id of others) this.peer(id);
	}

	/** A seat left or reconnected: its old connection is useless now. */
	drop(id: string) {
		this.peers.get(id)?.pc.close();
		this.peers.delete(id);
		if (this.streams[id]) {
			const { [id]: _gone, ...rest } = this.streams;
			this.streams = rest;
		}
	}

	private dropAll() {
		for (const id of [...this.peers.keys()]) this.drop(id);
	}

	destroy() {
		this.stop();
		this.dropAll();
	}
}
