# syntax=docker/dockerfile:1

# Build stage
FROM node:20-alpine AS build
WORKDIR /app

# Install dependencies
COPY frontend/package*.json /app/
COPY frontend/tsconfig*.json /app/
COPY frontend/vite.config.ts /app/
RUN npm ci

# Copy source and build
COPY frontend/src /app/src
COPY frontend/index.html /app/index.html
RUN npm run build

# Runtime stage (Nginx static server with proxy to backend)
FROM nginx:1.25-alpine AS runtime

# Copy built assets
COPY --from=build /app/dist /usr/share/nginx/html

# Nginx config to serve SPA and proxy API/WebSocket to backend
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
