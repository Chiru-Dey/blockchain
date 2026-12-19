import Link from "next/link";

export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center p-6 text-center">
      <div>
        <p className="text-sm font-semibold text-primary">404</p>
        <h1 className="mt-2 text-3xl font-bold">Page not found</h1>
        <p className="mt-3 text-sm text-muted-foreground">
          The requested ChainTrace page does not exist.
        </p>
        <Link href="/" className="mt-5 inline-block font-semibold text-primary">
          Return to verification
        </Link>
      </div>
    </main>
  );
}
