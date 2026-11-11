/** Mapa id → obiekt, żeby w tabelach szybko pokazywać nazwy zamiast id. */
export function byId<T extends { id: number }>(items: T[]): Map<number, T> {
  return new Map(items.map((x) => [x.id, x]));
}
