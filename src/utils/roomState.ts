// Trạng thái phòng dùng chung: sinh id nguồn ổn định, handle vai trò duy nhất,
// và văn bản phục vụ kiểm đếm trích dẫn (chỉ tính những gì AI thực sự viết).

const SOURCE_ID_RE = /^S(\d+)$/i;

export function nextSourceIds(existing: { id: string }[], count: number): string[] {
  if (!Number.isFinite(count) || count <= 0) return [];
  let highest = 0;
  for (const source of existing) {
    const match = SOURCE_ID_RE.exec(source.id);
    if (!match) continue;
    const n = Number.parseInt(match[1], 10);
    if (Number.isFinite(n) && n > highest) highest = n;
  }
  return Array.from({ length: count }, (_, i) => `S${highest + i + 1}`);
}

function normalizeHandle(handle: string): string {
  const trimmed = handle.trim();
  return (trimmed.startsWith('@') ? trimmed.slice(1) : trimmed).trim().toLowerCase();
}

export function uniqueHandle(handle: string, taken: string[]): string {
  const takenSet = new Set(taken.map(normalizeHandle).filter((h) => h.length > 0));
  if (!takenSet.has(normalizeHandle(handle))) return handle;
  let index = 2;
  while (takenSet.has(normalizeHandle(`${handle}_${index}`))) index += 1;
  return `${handle}_${index}`;
}

export function citationAuditText(
  messages: { senderType: string; content: string }[],
  executiveSummary?: string
): string {
  const parts: string[] = [];
  if (executiveSummary) parts.push(executiveSummary);
  for (const message of messages) {
    if (message.senderType === 'ai') parts.push(message.content);
  }
  return parts.join('\n');
}
