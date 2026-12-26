/** Where to go after signing in: ?next=/remix, limited to pages of this app. */
export function nextPage(): string {
  const next = new URLSearchParams(window.location.search).get("next") ?? "";
  return /^\/[a-z][\w\-/]*$/.test(next) ? next : "/history";
}
