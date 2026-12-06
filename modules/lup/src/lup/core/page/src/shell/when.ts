// What a span that names a moment says (`Span.when`): the time since it, said again as time passes, or the moment
// itself, in the operator's own zone and language, so no view is answered again for a clock and no module formats a
// time. The page draws such a span as it says now, and says it again every so often.

import type { Span, When } from "../generated/read";

/** Say how long `seconds` is, as Python's text form says it (`lup.core.shell.blocks.passed`): `3s`, `5m`, `2h`, `4d`. */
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

/** How a moment itself is said: its month, day and time, in the operator's own zone and language. */
const MOMENT = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

/** Return what `when` says at `now`, in milliseconds since the epoch: what it says for its first minute where it says other, else the time since its moment, or the moment, between what goes before and after it. */
export function said(when: When, now: number): string {
    const at = Date.parse(when.at);
    if (when.first !== null && now - at < 60_000) {
        return when.first;
    }
    const time = when.says === "moment" ? MOMENT.format(at) : passed((now - at) / 1000);
    return `${when.before}${time}${when.after}`;
}

/** Return what `span` says at `now`: what its moment says then where it names one, else its text. */
export function told(span: Span, now: number): string {
    return span.when === null ? span.text : said(span.when, now);
}
