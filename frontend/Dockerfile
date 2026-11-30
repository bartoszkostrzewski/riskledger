# Cele budowania (target): deps (wspólny), dev (docker-compose.yml: serwer Vite), build (statyczne pliki), web (Caddy z aplikacją).
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# Development: serwer Vite z przeładowaniem, kod montowany z hosta.
FROM deps AS dev
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev"]

# Produkcja: build aplikacji. API pod tym samym adresem co aplikacja (/api przez Caddy), więc adres pusty.
FROM deps AS build
COPY . .
ENV VITE_API_URL=""
RUN npm run build

# Reverse proxy z HTTPS: statyczna aplikacja, /api → backend, /idp → Keycloak (frontend/Caddyfile).
FROM caddy:2.11.9-alpine AS web
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
