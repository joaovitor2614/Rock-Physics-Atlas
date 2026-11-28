# Frontend Vue no servidor de desenvolvimento do Vite (com hot reload).
# O código é montado como volume pelo docker-compose.yml.
FROM node:24-alpine

WORKDIR /app

COPY package.json package-lock.json ./
# `npm ci` falha no Linux com este lock (gerado no Windows): o npm não registra
# as dependências opcionais por plataforma dos bindings wasm do rolldown.
# `npm install` segue as versões do lock e completa só o que falta.
RUN npm install --no-audit --no-fund

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
