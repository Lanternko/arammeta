const REFUND_RATIO = 0.3;

// Subtract the haste already available before rounding up. At an exact integer
// boundary, allow for rounding error in the division and subtraction only.
function hasteGap(target, available) {
    const tolerance = 8 * Number.EPSILON * Math.max(target, available);
    return Math.max(0, Math.ceil(target - available - tolerance));
}

// Each cast refunds the other spell from its own base cooldown. Elapsed time
// covers the full interval between consecutive casts of the same spell.
export function solvePair(a, b, haste, extraA = 0, extraB = 0, elapsed = 0, flatA = 0, flatB = 0) {
    if (![a, b, haste, extraA, extraB, elapsed, flatA, flatB].every(n => Number.isFinite(n) && n >= 0)
        || a <= 0 || b <= 0) {
        return null;
    }

    function side(base, other, extra, flat) {
        const refund = REFUND_RATIO * other + flat;
        const available = 100 + extra + haste;
        const cd = 100 * base / available;
        const target = 100 * base / (refund + elapsed);
        const required = hasteGap(target, 100 + extra);
        const missing = hasteGap(target, available);
        const remaining = missing ? Math.max(0, cd - refund - elapsed) : 0;
        return { spell: { cd, refund, remaining, required }, missing };
    }

    const left = side(a, b, extraA, flatA);
    const right = side(b, a, extraB, flatB);
    const required = Math.max(left.spell.required, right.spell.required);
    const missing = Math.max(left.missing, right.missing);
    if (!Number.isSafeInteger(required) || !Number.isSafeInteger(missing)) return null;
    return { required, missing, ready: missing === 0, a: left.spell, b: right.spell };
}

export function bestRanks(cdsA, cdsB, ...modifiers) {
    if (!Array.isArray(cdsA) || !Array.isArray(cdsB)) return null;
    let best = null;
    // Prefer more total ranks, then the higher A rank, at the same threshold.
    for (let rankA = cdsA.length; rankA >= 1; rankA--) {
        for (let rankB = cdsB.length; rankB >= 1; rankB--) {
            const pair = solvePair(cdsA[rankA - 1], cdsB[rankB - 1], ...modifiers);
            if (!pair) continue;
            if (!best || pair.required < best.required
                || (pair.required === best.required && rankA + rankB > best.rankA + best.rankB)) {
                best = { rankA, rankB, required: pair.required };
            }
        }
    }
    return best;
}
