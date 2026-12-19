import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md py-20 text-center">
      <h1 className="text-2xl font-bold">Not on the radar</h1>
      <p className="mt-2 text-muted">That page does not exist, or the project was removed.</p>
      <Link href="/" className="mt-6 inline-block text-accent underline">Back to all projects</Link>
    </div>
  );
}
