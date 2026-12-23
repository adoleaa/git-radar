/**
 * The picture a link to Git Radar shows on social sites and in chat apps (1200 x 630),
 * rendered at build time by next/og. It carries the same words as the page and no figures,
 * so a shared image can never claim more than the entry does.
 */

export const SIZE = { width: 1200, height: 630 };

const clamp = (s: string, n: number) => (s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, "") + "…");

export function ShareCard({ kicker, title, body, lines, footer }: { kicker: string; title: string; body?: string; lines?: string[]; footer: string }) {
  return (
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
      background: "#fbfaf7", color: "#16181d", padding: "64px 72px", fontFamily: "sans-serif" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <div style={{ width: 20, height: 20, borderRadius: 10, background: "#0f766e" }} />
        <div style={{ fontSize: 30, fontWeight: 700 }}>Git Radar</div>
        <div style={{ fontSize: 26, color: "#646b78", marginLeft: 12 }}>{kicker}</div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
        <div style={{ fontSize: title.length > 28 ? 60 : 76, fontWeight: 700, lineHeight: 1.05 }}>{clamp(title, 48)}</div>
        {body ? <div style={{ fontSize: 34, lineHeight: 1.35, color: "#3a3f48" }}>{clamp(body, 170)}</div> : null}
        {lines ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 32, color: "#3a3f48" }}>
            {lines.map((l) => <div key={l}>{clamp(l, 60)}</div>)}
          </div>
        ) : null}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 24, color: "#646b78", borderTop: "2px solid #e7e4dd", paddingTop: 24 }}>
        <div>{footer}</div>
        <div style={{ color: "#0f766e" }}>git-radar.com</div>
      </div>
    </div>
  );
}
