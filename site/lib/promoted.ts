/**
 * Paid placements: a sponsored repository card on the site, and the same repository as a
 * block in the newsletter.
 *
 * A placement names a GitHub repository and nothing else. The sponsor supplies one
 * sentence; every number and link on the card is read from the GitHub API by the pipeline,
 * so a sponsor cannot buy a claim about how popular or how new their project is.
 *
 * Every placement is bounded by a start and an end date and disappears on its own, so an
 * expired campaign can never keep running because somebody forgot to delete it. Anything
 * missing a valid window is treated as inactive rather than as "runs forever", because the
 * cost of a silent no-show is an email, and the cost of an ad that never stops is a refund.
 */

export type Placement = "site" | "newsletter";

export type Promotion = {
  /** Who is paying, shown on the card. */
  sponsor: string;
  /** The repository being placed, as owner/name. */
  repo: string;
  /** One sentence from the sponsor, in their words. */
  pitch: string;
  /** Optional landing page. Without one the card points at the repository itself. */
  url?: string;
  starts: string;
  ends: string;
  placements?: Placement[];
};

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const REPO = /^[A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9][A-Za-z0-9._-]*$/;
/** A pitch is a line on a card, not a paragraph. Anything longer is a configuration error. */
export const MAX_PITCH = 200;

export function problem(p: Promotion): string | null {
  if (!p || typeof p !== "object") return "not a placement";
  if (!p.sponsor) return "no sponsor name";
  if (!REPO.test(p.repo || "")) return `'${p.repo ?? ""}' is not a GitHub repository (owner/name)`;
  if (!p.pitch) return "no pitch";
  if (p.pitch.length > MAX_PITCH) return `the pitch is ${p.pitch.length} characters, over the ${MAX_PITCH} limit`;
  if (!DATE.test(p.starts || "")) return "the start date is missing or not YYYY-MM-DD";
  if (!DATE.test(p.ends || "")) return "the end date is missing or not YYYY-MM-DD";
  if (p.ends < p.starts) return "it ends before it starts";
  return null;
}

/** A placement runs from the start date to the end date, both inclusive. */
export function isActive(p: Promotion, today: string, placement: Placement): boolean {
  if (problem(p)) return false;
  const where = p.placements?.length ? p.placements : (["site", "newsletter"] as Placement[]);
  if (!where.includes(placement)) return false;
  return p.starts <= today && today <= p.ends;
}

export function activePromotions(all: Promotion[], today: string, placement: Placement): Promotion[] {
  return (all || []).filter((p) => isActive(p, today, placement));
}

/** Entries that are configured but will never show, so the status page can flag a typo. */
export function brokenPromotions(all: Promotion[]): { promo: Promotion; why: string }[] {
  const out: { promo: Promotion; why: string }[] = [];
  for (const p of all || []) {
    const why = problem(p);
    if (why) out.push({ promo: p, why });
  }
  return out;
}
