# Dockerfile Nginx (serve frontend statis + reverse proxy API)
FROM nginx:1.27-alpine

RUN apk add --no-cache curl

COPY infra/nginx/nginx.conf /etc/nginx/nginx.conf
COPY infra/nginx/conf.d/ /etc/nginx/conf.d/
COPY frontend/ /usr/share/nginx/html/app/

EXPOSE 80 443
