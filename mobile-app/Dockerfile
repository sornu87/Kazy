# Build the approved Expo Web frontend and serve it locally, without Node on the host.
FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY mobile-app/package.json mobile-app/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY mobile-app/ .
ENV CI=1 EXPO_PUBLIC_API_URL=/api/v1
RUN npx expo export --clear --platform web --output-dir dist

FROM nginx:stable-alpine AS web
COPY mobile-app/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
COPY admin-portal/index.html admin-portal/styles.css admin-portal/app.js /usr/share/nginx/html/admin/
EXPOSE 8080
