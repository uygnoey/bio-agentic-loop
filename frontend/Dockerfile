FROM oven/bun:1.2

WORKDIR /app

ARG NEXT_PUBLIC_API_BASE=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE=$NEXT_PUBLIC_API_BASE

COPY . .
RUN bun install
RUN bun run build

EXPOSE 3000

CMD ["bun", "run", "start"]
