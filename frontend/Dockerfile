# Two targets from one file.
#   dev  : Vite dev server with hot reload, used by docker-compose.yml
#   prod : static build served by nginx, used by docker-compose.prod.yml

# --- shared deps layer -------------------------------------------------------
FROM node:20-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
# npm ci installs exactly what the lockfile pins, which keeps image builds
# reproducible instead of silently drifting on a new minor release.
RUN npm ci

# --- development -------------------------------------------------------------
FROM deps AS dev
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# --- build -------------------------------------------------------------------
FROM deps AS build
COPY . .
RUN npm run build

# --- production --------------------------------------------------------------
FROM nginx:1.27-alpine AS prod
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
