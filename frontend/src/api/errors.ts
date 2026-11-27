export function errorMessage(error: unknown): string {
  if (error instanceof TypeError) return "Network error. Try again.";
  const detail = (error as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") return detail[0].msg;
  return "Something went wrong. Try again.";
}
