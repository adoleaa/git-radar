import SavedList from "./SavedList";

export const metadata = { title: "Saved", robots: { index: false } };

export default function Saved() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-bold tracking-tight">Saved projects</h1>
      <p className="mt-1 text-sm text-muted">Kept in this browser only.</p>
      <div className="mt-6"><SavedList /></div>
    </div>
  );
}
