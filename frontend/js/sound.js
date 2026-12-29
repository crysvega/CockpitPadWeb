/**
 * Lightweight Web Audio API tactile click synthesizer for cockpit buttons & toggles.
 */
class CockpitSound {
  constructor() {
    this.enabled = true;
    this.ctx = null;
  }

  _ensureCtx() {
    if (!this.ctx && (window.AudioContext || window.webkitAudioContext)) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
  }

  click(heavy = false) {
    if (!this.enabled) return;
    if (navigator.vibrate) {
      navigator.vibrate(heavy ? 18 : 8);
    }
    try {
      this._ensureCtx();
      if (!this.ctx) return;
      const now = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = heavy ? "triangle" : "square";
      osc.frequency.setValueAtTime(heavy ? 240 : 620, now);
      osc.frequency.exponentialRampToValueAtTime(heavy ? 70 : 140, now + (heavy ? 0.045 : 0.025));

      gain.gain.setValueAtTime(heavy ? 0.12 : 0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + (heavy ? 0.05 : 0.028));

      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start(now);
      osc.stop(now + (heavy ? 0.055 : 0.03));
    } catch {
      // Ignore audio errors on restricted devices
    }
  }
}

export const cockpitSound = new CockpitSound();
