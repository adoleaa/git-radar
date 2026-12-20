/** Company suffixes are not part of a brand, so they do not get a letter. */
const SUFFIX = /^(inc|ltd|llc|gmbh|corp|co|company|limited|plc|bv|oy|ab)\.?$/i;

/** Two letters to stand in for a logo nobody has uploaded. */
export function initials(name: string): string {
  const words = name.trim().split(/[\s/]+/).filter((w) => w && !SUFFIX.test(w));
  if (!words.length) return (name.trim()[0] || "?").toUpperCase();
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[1][0]).toUpperCase();
}
