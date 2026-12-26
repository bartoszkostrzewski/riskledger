// Które aktywa dana osoba już otwierała – do znaczka „nowe” w rejestrze.
// Pamięć przeglądarki, osobno dla każdego konta: same numery aktywów, nic wrażliwego.
// Aktywa dodane przed pierwszym wejściem do rejestru liczą się jako znane, żeby nie oznaczać całej ewidencji.

interface Seen {
  since: string;
  ids: number[];
}

const MAX_IDS = 2000;
const keyOf = (userId: number) => `riskledger.seen-assets.${userId}`;

function read(userId: number): Seen | null {
  try {
    const raw = localStorage.getItem(keyOf(userId));
    return raw ? (JSON.parse(raw) as Seen) : null;
  } catch {
    return null;
  }
}

function write(userId: number, seen: Seen) {
  try {
    localStorage.setItem(keyOf(userId), JSON.stringify(seen));
  } catch {
    // Brak dostępu do localStorage (np. tryb prywatny) – znaczek po prostu się nie pokaże.
  }
}

/** Stan „co już widziałem”; przy pierwszym użyciu zapisuje punkt startowy. */
export function loadSeen(userId: number): Seen {
  const existing = read(userId);
  if (existing) return existing;
  const fresh = { since: new Date().toISOString(), ids: [] };
  write(userId, fresh);
  return fresh;
}

export function isUnseen(seen: Seen, asset: { id: number; created_at: string }): boolean {
  return new Date(asset.created_at) > new Date(seen.since) && !seen.ids.includes(asset.id);
}

export function markSeen(userId: number, assetId: number) {
  const seen = loadSeen(userId);
  if (seen.ids.includes(assetId)) return;
  write(userId, { ...seen, ids: [...seen.ids, assetId].slice(-MAX_IDS) });
}
