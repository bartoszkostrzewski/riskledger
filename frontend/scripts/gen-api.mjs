// Generuje typy TypeScript z OpenAPI backendu: src/api/schema.d.ts.
//
//   npm run gen:api                                     (backend na http://localhost:8000)
//   docker compose exec -e API_SCHEMA_URL=http://backend:8000/openapi.json frontend npm run gen:api
//
// Skrypt w Node, a nie w składni powłoki, żeby działał tak samo w cmd/PowerShell i w kontenerze.
import { writeFile } from "node:fs/promises";

import openapiTS, { astToString } from "openapi-typescript";

const url = process.env.API_SCHEMA_URL ?? "http://localhost:8000/openapi.json";
const target = new URL("../src/api/schema.d.ts", import.meta.url);

const ast = await openapiTS(new URL(url));
const header =
  "// Plik wygenerowany przez `npm run gen:api` z OpenAPI backendu – nie edytuj ręcznie.\n" +
  "// Po zmianie API uruchom generator ponownie; różnica w tym pliku pokazuje, co się zmieniło.\n\n";
await writeFile(target, header + astToString(ast));
console.log(`Zapisano ${target.pathname} (źródło: ${url})`);
