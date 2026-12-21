FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
# The darwin-only rolldown binding is needed for local dev but not in the Linux image.
RUN npm pkg delete devDependencies.@rolldown/binding-darwin-arm64 \
 && rm -f package-lock.json \
 && npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
