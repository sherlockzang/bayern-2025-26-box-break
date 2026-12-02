let audioCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  const Ctx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext })
      .webkitAudioContext;
  if (!Ctx) return null;
  if (!audioCtx) {
    audioCtx = new Ctx();
  }
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

function playTone(
  freq: number,
  duration: number,
  type: OscillatorType = 'triangle',
  gainVal = 0.08,
  delay = 0
): void {
  const ctx = getCtx();
  if (!ctx) return;
  try {
    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.exponentialRampToValueAtTime(gainVal, now + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration + 0.02);
  } catch {
    // Ignore audio errors
  }
}

export function playPackTearSound(enabled: boolean): void {
  if (!enabled) return;
  playTone(180, 0.12, 'sawtooth', 0.05, 0);
  playTone(320, 0.14, 'triangle', 0.06, 0.06);
  playTone(540, 0.18, 'sine', 0.06, 0.12);
}

export function playCardFlipSound(enabled: boolean, rarityRank: number): void {
  if (!enabled) return;
  if (rarityRank >= 8) {
    // Low numbered /5 or 1/1 fanfare
    playTone(523.25, 0.18, 'triangle', 0.08, 0);
    playTone(659.25, 0.18, 'triangle', 0.08, 0.07);
    playTone(783.99, 0.22, 'sine', 0.09, 0.14);
    playTone(1046.5, 0.4, 'sine', 0.1, 0.22);
  } else if (rarityRank >= 5) {
    // Numbered /50, /25, /10
    playTone(440, 0.14, 'triangle', 0.07, 0);
    playTone(554.37, 0.16, 'triangle', 0.07, 0.06);
    playTone(659.25, 0.26, 'sine', 0.08, 0.12);
  } else if (rarityRank >= 2) {
    // Parallel
    playTone(493.88, 0.14, 'sine', 0.06, 0);
    playTone(659.25, 0.18, 'sine', 0.06, 0.05);
  } else {
    // Base crisp snap
    playTone(340, 0.08, 'triangle', 0.045, 0);
  }
}
