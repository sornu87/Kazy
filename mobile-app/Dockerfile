# Build the approved Expo Web frontend and serve it locally, without Node on the host.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS build
WORKDIR /app
COPY mobile-app/package.json mobile-app/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY mobile-app/ .
ENV CI=1 EXPO_PUBLIC_API_URL=/api/v1
RUN npx expo export --clear --platform web --output-dir dist

FROM nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce AS web
# Alpine 3.24 signed main repository fixes CVE-2026-124747, CVE-2026-140044 and CVE-2026-38754.
RUN apk add --no-cache --upgrade busybox=1.37.0-r35 busybox-binsh=1.37.0-r35 ssl_client=1.37.0-r35
COPY mobile-app/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
COPY admin-portal/index.html admin-portal/styles.css admin-portal/app.js /usr/share/nginx/html/admin/
EXPOSE 8080
