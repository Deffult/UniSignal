FROM node:22-alpine AS build
WORKDIR /ui
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
# Docker's embedded DNS. For podman set DNS_RESOLVER to the network's resolver (e.g. the gateway address).
ENV DNS_RESOLVER=127.0.0.11 BACKEND_URL=http://backend:8000
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /ui/dist /usr/share/nginx/html
EXPOSE 80
