import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ListTable } from "./ListView";

const people = Array.from({ length: 25 }, (_, i) => ({ id: i + 1, name: i === 24 ? "Żaneta Szukana" : `Osoba ${i + 1}` }));

function renderList(items = people) {
  render(<ListTable items={items} text={(p) => [p.name]} placeholder="Imię" head={["Imię"]}
    row={(p) => <tr key={p.id}><td>{p.name}</td></tr>} />);
}

describe("ListTable", () => {
  it("krótka lista: wszystko widać, bez wyszukiwarki i przycisków", () => {
    renderList(people.slice(0, 4));
    expect(screen.getAllByRole("row")).toHaveLength(5);   // nagłówek + 4
    expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Pokaż więcej" })).not.toBeInTheDocument();
  });

  it("długa lista: 10 pozycji, rozwijanie, zwijanie i wyszukiwanie spoza widocznych", async () => {
    const user = userEvent.setup();
    renderList();
    expect(screen.getByText("Pokazano 10 z 25")).toBeInTheDocument();
    expect(screen.queryByText("Żaneta Szukana")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Pokaż więcej" }));
    expect(screen.getByText("Pokazano 25 z 25")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Zwiń" }));
    expect(screen.getByText("Pokazano 10 z 25")).toBeInTheDocument();

    // Wielkość liter i polskie znaki bez znaczenia.
    await user.type(screen.getByRole("searchbox"), "żANETA");
    expect(await screen.findByText("Żaneta Szukana")).toBeInTheDocument();
    expect(screen.getByText("Pokazano 1 z 1 pasujących (wszystkich: 25)")).toBeInTheDocument();
  });
});
