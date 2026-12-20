/**
 * Paid placements: the sponsored card on the site and the sponsored block in the newsletter.
 *
 * Every placement is bounded by a start and an end date and disappears on its own, so an
 * expired campaign can never keep running because somebody forgot to delete it. Anything
 * missing a valid window is treated as inactive rather than as "runs forever", because the
 * cost of a silent no-show is an email, and the cost of an ad that never stops is a refund.
 */

export type Placement = "site" | "newsletter";

export type Promotion = {
  sponsor: string;
  title: string;
  summary: string;
  url: string;
  repo?: string;
  starts: string;
  ends: string;
  placements?: Placement[];
  /** Your own promotion rather than a paid one, so the card does not claim money changed hands. */
  house?: boolean;
};

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** A promotion runs from the start date to the end date, both inclusive. */
export function isActive(p: Promotion, today: string, placement: Placement): boolean {
  if (!p || !p.sponsor || !p.title || !p.url) return false;
  if (!DATE.test(p.starts || "") || !DATE.test(p.ends || "")) return false;
  if (p.ends < p.starts) return false;
  const where = p.placements?.length ? p.placements : (["site", "newsletter"] as Placement[]);
  if (!where.includes(placement)) return false;
  return p.starts <= today && today <= p.ends;
}

export function activePromotions(all: Promotion[], today: string, placement: Placement): Promotion[] {
  return (all || []).filter((p) => isActive(p, today, placement));
}

/** Entries that are configured but will never show, so the status page can flag a typo. */
export function brokenPromotions(all: Promotion[]): Promotion[] {
  return (all || []).filter(
    (p) => !DATE.test(p?.starts || "") || !DATE.test(p?.ends || "") || p.ends < p.starts || !p?.sponsor || !p?.title || !p?.url,
  );
}
