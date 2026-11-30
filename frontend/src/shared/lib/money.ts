// Kwoty w PLN w interfejsie: bez groszy (to szacunki), z separatorami tysięcy wg polskiego zapisu.
const PLN = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const COMPACT = new Intl.NumberFormat("pl-PL", { notation: "compact", maximumFractionDigits: 1 });

export const formatPln = (value: number) => PLN.format(value);
/** Krótko na osiach wykresów: „250 tys.”, „1,2 mln”. */
export const formatPlnCompact = (value: number) => `${COMPACT.format(value)} zł`;
export const formatPercent = (value: number) => `${(value * 100).toLocaleString("pl-PL", { maximumFractionDigits: 1 })}%`;
