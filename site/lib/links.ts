/** A repo's homepage as an absolute web link, or "" when it is not one.
 *
 *  GitHub returns the field exactly as the owner typed it. A bare "example.com" used as an
 *  href is read as a path on this site and lands on a 404. */
export function webUrl(raw: string | null | undefined): string {
  const s = (raw || "").trim();
  if (!s) return "";
  // "example.com:8080" is a host and port, not a scheme.
  const hasScheme = /^[a-z][a-z0-9+.-]*:(?!\d)/i.test(s);
  try {
    const u = new URL(hasScheme ? s : `https://${s.replace(/^\/+/, "")}`);
    if (!/^https?:$/.test(u.protocol) || !u.hostname.includes(".")) return "";
    return hasScheme ? s : u.href;
  } catch {
    return "";
  }
}
