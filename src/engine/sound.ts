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

function playFoilCrinkleNoise(duration = 0.28, startFreq = 2200, endFreq = 5200, gainVal = 0.09, delay = 0): void {
  const ctx = getCtx();
  if (!ctx) return;
  try {
    const now = ctx.currentTime + delay;
    const sampleCount = Math.max(1, Math.floor(ctx.sampleRate * duration));
    const buffer = ctx.createBuffer(1, sampleCount, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < sampleCount; i++) {
      // Crisp micro-impulse noise shaping for aluminum foil wrapper texture
      const env = Math.sin((i / sampleCount) * Math.PI);
      data[i] = (Math.random() * 2 - 1) * (0.65 + 0.35 * env);
    }

    const source = ctx.createBufferSource();
    source.buffer = buffer;

    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.Q.setValueAtTime(1.8, now);
    filter.frequency.setValueAtTime(startFreq, now);
    filter.frequency.exponentialRampToValueAtTime(endFreq, now + duration);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(gainVal, now + 0.025);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

    source.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    source.start(now);
    source.stop(now + duration + 0.02);
  } catch {
    // Ignore audio errors
  }
}

export function playPackTearSound(enabled: boolean): void {
  if (!enabled) return;
  // Tactile foil crinkle + laser tear zip + crisp stack arrival
  playFoilCrinkleNoise(0.14, 1600, 3400, 0.06, 0);
  playFoilCrinkleNoise(0.32, 2600, 6200, 0.085, 0.14);
  playTone(210, 0.11, 'sawtooth', 0.035, 0.14);
  playTone(540, 0.2, 'sine', 0.055, 0.24);
}

export function playCardFlipSound(enabled: boolean, rarityRank: number): void {
  if (!enabled) return;
  if (rarityRank >= 8) {
    // Major Hit: Certified Auto / Match-Worn Relic / /5 / 1/1 Foilfractor fanfare
    playFoilCrinkleNoise(0.1, 3200, 5800, 0.035, 0);
    playTone(523.25, 0.18, 'triangle', 0.08, 0);
    playTone(659.25, 0.18, 'triangle', 0.08, 0.065);
    playTone(783.99, 0.24, 'sine', 0.09, 0.13);
    playTone(1046.5, 0.44, 'sine', 0.1, 0.21);
    playTone(1318.5, 0.38, 'sine', 0.045, 0.26);
  } else if (rarityRank >= 4) {
    // Numbered /50, /25, /10 & Rainbow Parallel crystalline shimmer
    playFoilCrinkleNoise(0.08, 2800, 4800, 0.025, 0);
    playTone(440, 0.14, 'triangle', 0.065, 0);
    playTone(554.37, 0.18, 'triangle', 0.07, 0.055);
    playTone(659.25, 0.28, 'sine', 0.075, 0.11);
  } else if (rarityRank >= 2) {
    // Silver Prism / Red Foil
    playTone(493.88, 0.13, 'sine', 0.055, 0);
    playTone(659.25, 0.17, 'sine', 0.055, 0.05);
  } else {
    // Crisp cardstock snap
    playFoilCrinkleNoise(0.055, 1800, 3200, 0.022, 0);
    playTone(340, 0.075, 'triangle', 0.04, 0);
  }
}
