// Same rules as backend/app/security.py: at least 8 characters and at most 72 bytes in UTF-8
// (bcrypt ignores anything after 72 bytes; an emoji is 4 bytes).
export const PASSWORD_MIN_CHARS = 8;
export const PASSWORD_MAX_BYTES = 72;

export function passwordProblem(pw: string): string | null {
  if ([...pw].length < PASSWORD_MIN_CHARS) return `Use at least ${PASSWORD_MIN_CHARS} characters.`;
  const bytes = new TextEncoder().encode(pw).length;
  if (bytes > PASSWORD_MAX_BYTES) return `Too long: ${bytes} of ${PASSWORD_MAX_BYTES} bytes (emoji and some scripts count as 3–4 each).`;
  return null;
}
