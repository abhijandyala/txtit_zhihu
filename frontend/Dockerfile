# Bridge web: build the React app, then serve it with Caddy (automatic HTTPS, /api proxied to the backend).
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
# Same domain as the API (no backend URL); no inline runtime script, so the strict CSP needs no 'unsafe-inline' scripts.
ENV REACT_APP_BACKEND_URL="" INLINE_RUNTIME_CHUNK=false GENERATE_SOURCEMAP=false
RUN npm run build

FROM caddy:2-alpine
COPY --from=build /app/build /srv/www
COPY Caddyfile /etc/caddy/Caddyfile
