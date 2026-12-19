const COLORS: Record<string, string> = {
  Python: "#3572A5", TypeScript: "#3178c6", JavaScript: "#d4b400", Rust: "#dea584", Go: "#00ADD8",
  "C++": "#f34b7d", C: "#555555", Java: "#b07219", Swift: "#F05138", Kotlin: "#A97BFF", Ruby: "#701516",
  "C#": "#178600", Shell: "#89e051", "Jupyter Notebook": "#DA5B0B", Zig: "#ec915c", Dart: "#00B4AB",
  PHP: "#4F5D95", HTML: "#e34c26", CSS: "#563d7c", Vue: "#41b883", Svelte: "#ff3e00", Lua: "#000080",
};

export function langColor(lang: string | null) {
  return (lang && COLORS[lang]) || "#8b8f98";
}

export default function LangBadge({ language, size = 36 }: { language: string | null; size?: number }) {
  const label = (language || "?").replace("Jupyter Notebook", "NB").replace("TypeScript", "TS").replace("JavaScript", "JS").replace("Python", "PY").slice(0, 2).toUpperCase();
  return (
    <span
      aria-hidden
      className="inline-grid shrink-0 place-items-center rounded-lg font-mono text-[11px] font-semibold text-white"
      style={{ width: size, height: size, background: langColor(language) }}
    >
      {label}
    </span>
  );
}
