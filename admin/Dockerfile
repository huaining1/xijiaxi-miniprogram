FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# 网关把后台挂在 /admin/。只在镜像构建时改写 history base，仓库里的 admin/src 仍按本地根路径开发。
RUN grep -q 'createWebHistory()' src/router/index.ts \
 && sed -i 's/createWebHistory()/createWebHistory("\/admin\/")/' src/router/index.ts \
 && grep -q 'createWebHistory("/admin/")' src/router/index.ts \
 && ./node_modules/.bin/vue-tsc --noEmit \
 && ./node_modules/.bin/vite build --base=/admin/

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html/admin
EXPOSE 80
