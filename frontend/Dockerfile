FROM node:20-alpine

WORKDIR /app

# Install packages (cached if package.json hasn't changed)
COPY package.json package-lock.json ./
RUN npm install

# Copy config files
COPY vite.config.ts tsconfig*.json tailwind.config.js postcss.config.js index.html ./

EXPOSE 3000

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]
