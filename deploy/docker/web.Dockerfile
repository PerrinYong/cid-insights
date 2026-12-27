FROM node:24-bookworm-slim AS builder

WORKDIR /build/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web ./
ARG VITE_CID_API_BASE_URL=https://cidinsight.cn
ARG VITE_CID_ICP_NUMBER
ENV VITE_CID_API_BASE_URL=${VITE_CID_API_BASE_URL}
ENV VITE_CID_ICP_NUMBER=${VITE_CID_ICP_NUMBER}
RUN npm run build \
    && node scripts/build-html.mjs \
    && find dist -type f -name '*.map' -delete

FROM nginx:1.28-alpine AS runtime

COPY --from=builder /build/apps/web/dist /usr/share/nginx/html
COPY --from=builder /build/apps/web/node_modules/.tmp/cid-html/pages.js /etc/nginx/cid/pages.js
EXPOSE 80 443
