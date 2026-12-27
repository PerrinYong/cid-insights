FROM node:24-bookworm-slim AS builder

WORKDIR /build/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web ./
ARG VITE_CID_API_BASE_URL=https://cidinsight.cn
ARG VITE_CID_ICP_NUMBER
ARG CID_FORMAMI_PRODUCTION_ID
ARG CID_FORMAMI_VERSION
ENV VITE_CID_API_BASE_URL=${VITE_CID_API_BASE_URL}
ENV VITE_CID_ICP_NUMBER=${VITE_CID_ICP_NUMBER}
RUN if [ -n "$CID_FORMAMI_PRODUCTION_ID" ]; then \
        npm run build:formami-production && mv node_modules/.tmp/formami-production dist; \
    else npm run build; fi \
    && node scripts/build-html.mjs \
    && find dist -type f -name '*.map' -delete

FROM nginx:1.28-alpine AS runtime

COPY --from=builder /build/apps/web/dist /usr/share/nginx/html
COPY --from=builder /build/apps/web/node_modules/.tmp/cid-html/pages.js /etc/nginx/cid/pages.js
EXPOSE 80 443
