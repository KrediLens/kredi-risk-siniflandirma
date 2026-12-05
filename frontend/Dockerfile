# KrediLens web imajı: çok aşamalı derleme. Derleme bağlamı frontend/ klasörüdür.
#   1) deps    : bağımlılıklar (package-lock.json değişmedikçe önbellekten gelir)
#   2) build   : üretim derlemesi (standalone çıktı)
#   3) runtime : yalnızca çalışmak için gereken dosyalar; node_modules ve kaynak kod taşınmaz

FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:24-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:24-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
# Arka ucun adresi imaja gömülmez; istek anında okunur (app/api/[...path]/route.ts).
# Compose içinde servis adıyla verilir: http://api:8000
ENV API_INTERNAL_URL=http://api:8000

COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static

USER node
EXPOSE 3000
CMD ["node", "server.js"]
