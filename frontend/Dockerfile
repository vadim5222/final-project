FROM node:24-slim

WORKDIR /app

COPY package.json .

RUN npm install 

RUN npm i -g serve

COPY . .

ARG VITE_API_URL
RUN npm run build

EXPOSE 3000

CMD ["serve", "-s", "dist"]
