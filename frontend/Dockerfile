# ==============================================================================
# Stage 1: Dependency & Build Base
# ==============================================================================
FROM node:22-alpine AS base

WORKDIR /app
COPY package.json ./
RUN npm install

# ==============================================================================
# Stage 2: Local Development Server
# ==============================================================================
FROM base AS development

COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]

# ==============================================================================
# Stage 3: Static Asset Builder
# ==============================================================================
FROM base AS builder

ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

COPY . .
RUN npm run build

# ==============================================================================
# Stage 4: Hardened Nginx Runtime (Production)
# ==============================================================================
FROM nginx:1.27-alpine AS production

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
