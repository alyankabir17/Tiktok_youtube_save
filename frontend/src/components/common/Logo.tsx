import { Link } from "wouter";

export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2 rounded-md">
      <img src="/favicon.svg" alt="" width={28} height={28} />
      <span className="text-lg font-bold tracking-tight">VideoSave</span>
    </Link>
  );
}
