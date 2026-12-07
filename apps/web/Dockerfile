FROM node:22-alpine AS builder
WORKDIR /app

ENV NEXT_TELEMETRY_DISABLED=1

RUN corepack enable && corepack prepare pnpm@10.30.0 --activate

COPY .npmrc package.json pnpm-workspace.yaml pnpm-lock.yaml turbo.json ./
COPY packages ./packages
COPY apps/web/package.json ./apps/web/package.json
COPY apps/admin/package.json ./apps/admin/package.json

RUN pnpm install --frozen-lockfile

COPY apps/web ./apps/web

ARG NEXT_PUBLIC_API_URL=http://localhost:80/api/v1
ARG NEXT_PUBLIC_STORE_URL=http://localhost:3000
ARG NEXT_PUBLIC_SITE_URL=http://localhost:3000
ARG NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=false
ARG NEXT_PUBLIC_GOOGLE_CLIENT_ID=""
ARG BAKONG_ACCOUNT_ID=clothes@abaa
ARG BAKONG_MERCHANT_NAME="Clothes Apparel Co"
ARG NEXT_PUBLIC_BAKONG_ACCOUNT_ID=""
ARG NEXT_PUBLIC_BAKONG_MERCHANT_NAME=""

ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_PUBLIC_STORE_URL=$NEXT_PUBLIC_STORE_URL \
    NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL \
    NEXT_PUBLIC_ALLOW_DEMO_PAYMENT=$NEXT_PUBLIC_ALLOW_DEMO_PAYMENT \
    NEXT_PUBLIC_GOOGLE_CLIENT_ID=$NEXT_PUBLIC_GOOGLE_CLIENT_ID \
    BAKONG_ACCOUNT_ID=$BAKONG_ACCOUNT_ID \
    BAKONG_MERCHANT_NAME=$BAKONG_MERCHANT_NAME \
    NEXT_PUBLIC_BAKONG_ACCOUNT_ID=$NEXT_PUBLIC_BAKONG_ACCOUNT_ID \
    NEXT_PUBLIC_BAKONG_MERCHANT_NAME=$NEXT_PUBLIC_BAKONG_MERCHANT_NAME

RUN pnpm --filter web build

FROM node:22-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    PORT=3000 \
    HOSTNAME="0.0.0.0" \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_PATH="/app/node_modules:/app/apps/web/node_modules"

RUN apk upgrade --no-cache && \
    rm -rf /usr/local/lib/node_modules/npm \
           /usr/local/lib/node_modules/corepack \
           /usr/local/bin/npm \
           /usr/local/bin/npx \
           /usr/local/bin/corepack \
           /opt/yarn* \
           /usr/local/bin/yarn \
           /usr/local/bin/yarnpkg && \
    addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 --ingroup nodejs nextjs

COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder --chown=nextjs:nodejs /app/apps/web/public ./apps/web/public

USER nextjs
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
