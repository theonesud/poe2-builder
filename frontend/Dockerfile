# --- Stage 1: Builder ---
FROM oven/bun:1 AS builder

WORKDIR /app

# Enable telemetry disabling
ENV NEXT_TELEMETRY_DISABLED=1

# Copy dependency files
COPY package.json ./

# Install dependencies
RUN bun install

# Copy source code
COPY . .

# Build the Next.js app
RUN bun run build

# --- Stage 2: Runtime ---
FROM node:20-slim AS runner

WORKDIR /app

ENV ENV=prod
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Install curl for health check
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# Create a non-root user
RUN groupadd --system --gid 1001 nodejs
RUN useradd --system --uid 1001 nextjs

# Copy over the standalone build and static assets
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next-build/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next-build/static ./.next-build/static

USER nextjs

EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:3000/ || exit 1

# Start the application using the standalone server
CMD ["node", "server.js"]
