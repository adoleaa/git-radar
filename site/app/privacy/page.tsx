import { site } from "@/lib/data";

export const metadata = { title: "Privacy" };

export default function Privacy() {
  return (
    <div className="mx-auto max-w-2xl space-y-4 text-sm leading-relaxed">
      <h1 className="text-2xl font-bold tracking-tight">Privacy</h1>
      <p>{site.name} is a static website. It sets no tracking cookies and shows no third-party ads that track you.</p>
      <p><strong>Saved projects and theme.</strong> Your saved list and light or dark choice are kept in your own browser&apos;s storage. They never leave your device.</p>
      <p><strong>Newsletter.</strong> If you subscribe, your email address is stored by our newsletter provider (Buttondown) only to send you the newsletter. You can unsubscribe from any email.</p>
      <p><strong>Analytics.</strong> We use privacy-friendly, cookie-free page counts that do not identify you.</p>
      <p><strong>Contact.</strong> Questions or removal requests: <a className="text-accent underline" href={`mailto:${site.contact_email}`}>{site.contact_email}</a>.</p>
    </div>
  );
}
