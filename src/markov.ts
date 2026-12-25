/**
 * Zero-mean, two-state Gaussian variance model. See docs/measurement-sources.md.
 * State labels are arbitrary during fitting. Sort by variance only at output.
 */
interface Model {
  v0: number;
  v1: number;
  p00: number;
  p11: number;
}

// Given the previous posterior, mix the two transitions BEFORE observing x.
function predict(m: Model, p: number): number {
  return p * m.p11 + (1 - p) * (1 - m.p00);
}

function update(m: Model, prior: number, x: number): number {
  const logOdds =
    Math.log(prior / (1 - prior)) + 0.5 * (Math.log(m.v0 / m.v1) + x * x * (1 / m.v0 - 1 / m.v1));
  return 1 / (1 + Math.exp(-logOdds));
}

function filter(m: Model, sample: number[]): number[] {
  const post: number[] = [];
  for (const x of sample) {
    const prior = post.length ? predict(m, post[post.length - 1]!) : 0.5;
    post.push(update(m, prior, x));
  }
  return post;
}

// Baum–Welch on completed returns only. Smoothed probabilities stay inside the fit.
function fit(sample: number[]): Model | null {
  const n = sample.length;
  const scale = sample.reduce((a, x) => a + x * x, 0) / n;
  if (!(scale > 0)) return null;
  let m = { v0: scale / 2, v1: scale * 2, p00: 0.95, p11: 0.95 };
  const bound = (p: number) => Math.min(0.999, Math.max(0.001, p));
  for (let step = 0; step < 40; step++) {
    const post = filter(m, sample);
    let gamma = post[n - 1]!;
    let w1 = 0,
      ss0 = 0,
      ss1 = 0,
      stay0 = 0,
      stay1 = 0;
    for (let i = n - 1; i >= 0; i--) {
      const sq = sample[i]! ** 2;
      ss0 += (1 - gamma) * sq;
      ss1 += gamma * sq;
      w1 += gamma;
      if (i === 0) break;
      const p = post[i - 1]!;
      const prior = predict(m, p);
      // Conditional joint probabilities for states at i-1 and i.
      const both1 = (gamma * p * m.p11) / prior;
      const both0 = ((1 - gamma) * (1 - p) * m.p00) / (1 - prior);
      stay1 += both1;
      stay0 += both0;
      gamma = both1 + ((1 - gamma) * p * (1 - m.p11)) / (1 - prior);
    }
    const outgoing1 = w1 - post[n - 1]!;
    const outgoing0 = n - 1 - outgoing1;
    if (Math.min(outgoing0, outgoing1) < 1e-8) return null;
    const next = {
      v0: Math.max(scale * 1e-6, ss0 / (n - w1)),
      v1: Math.max(scale * 1e-6, ss1 / w1),
      p00: bound(stay0 / outgoing0),
      p11: bound(stay1 / outgoing1),
    };
    const change = Math.max(
      Math.abs(next.p00 - m.p00),
      Math.abs(next.p11 - m.p11),
      Math.abs(next.v0 - m.v0) / scale,
      Math.abs(next.v1 - m.v1) / scale,
    );
    m = next;
    if (change < 1e-7) break;
  }
  return Math.abs(m.v1 - m.v0) < scale * 1e-6 ? null : m;
}

/** P(high variance at t | log returns through t). Refit on the prior 504 observations every 63 sessions. */
export function filteredHighVolatility(returns: readonly number[]): (number | null)[] {
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite log returns");
  const out: (number | null)[] = Array(returns.length).fill(null);
  let model: Model | null = null;
  let p = 0.5;
  for (let i = 504; i < returns.length; i++) {
    if ((i - 504) % 63 === 0) {
      const training = returns.slice(i - 504, i);
      model = fit(training);
      if (model) p = filter(model, training)[503]!;
    }
    if (!model) continue;
    p = update(model, predict(model, p), returns[i]!);
    out[i] = model.v1 > model.v0 ? p : 1 - p;
  }
  return out;
}
