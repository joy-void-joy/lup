// What a span that ticks says as time passes (`Span.ticking`): the time since its moment, said again by the page, so
// no view is answered again for a clock. The page draws such a span as it says now, and says it again every so often.

import type { Span, Ticking } from "../generated/read";

/** Say how long `seconds` is, as the page says a time since a moment: `3s`, `5m`, `2h`, `4d`. */
export function passed(seconds: number): string {
    const whole = Math.max(0, Math.floor(seconds));
    if (whole < 60) {
        return `${whole}s`;
    }
    if (whole < 3600) {
        return `${Math.floor(whole / 60)}m`;
    }
    if (whole < 86400) {
        return `${Math.floor(whole / 3600)}h`;
    }
    return `${Math.floor(whole / 86400)}d`;
}

/** Return what `ticking` says at `now`, in milliseconds since the epoch: what it says for its first minute where it says other, else the time since its moment between what goes before and after it. */
export function ticked(ticking: Ticking, now: number): string {
    const seconds = (now - Date.parse(ticking.since)) / 1000;
    if (ticking.first !== null && seconds < 60) {
        return ticking.first;
    }
    return `${ticking.before}${passed(seconds)}${ticking.after}`;
}

/** Return what `span` says at `now`: what its ticking says then where it ticks, else its text. */
export function told(span: Span, now: number): string {
    return span.ticking === null ? span.text : ticked(span.ticking, now);
}
