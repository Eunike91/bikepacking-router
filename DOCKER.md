# Docker Deployment Guide

## Prerequisites

- Docker Desktop installed and running
- API keys configured in `.env` file

## Quick Start

### Using Docker Compose (Recommended)

1. Create your `.env` file from the example:
```bash
cp .env.example .env
```

2. Edit `.env` and add your API keys:
```
WINDY_API_KEY=your_windy_key_here
TOMTOM_API_KEY=your_tomtom_key_here
```

3. Start the application:
```bash
docker-compose up -d
```

4. Access the application at `http://localhost:5001`

5. Stop the application:
```bash
docker-compose down
```

### Using Docker Build Directly

1. Build the image:
```bash
docker build -t bikepacking-router:latest .
```

2. Run the container:
```bash
docker run -d \
  --name bikepacking-router \
  -p 5001:5001 \
  --env-file .env \
  bikepacking-router:latest
```

3. View logs:
```bash
docker logs -f bikepacking-router
```

4. Stop the container:
```bash
docker stop bikepacking-router
docker rm bikepacking-router
```

## Building for Production

### Build the image:
```bash
docker build -t bikepacking-router:v1.0.0 .
```

### Tag for registry:
```bash
docker tag bikepacking-router:v1.0.0 your-registry/bikepacking-router:v1.0.0
docker tag bikepacking-router:v1.0.0 your-registry/bikepacking-router:latest
```

### Push to registry:
```bash
docker push your-registry/bikepacking-router:v1.0.0
docker push your-registry/bikepacking-router:latest
```

## Health Check

The container includes a health check that pings `/health` endpoint every 30 seconds.

Check container health:
```bash
docker ps
```

The STATUS column will show "healthy" or "unhealthy".

## Troubleshooting

### Container won't start
```bash
# Check logs
docker logs bikepacking-router

# Check if port 5001 is already in use
lsof -i :5001
```

### API keys not working
Make sure your `.env` file is in the same directory and contains:
```
WINDY_API_KEY=your_actual_key
TOMTOM_API_KEY=your_actual_key
```

### Rebuild after code changes
```bash
# Stop and remove old container
docker-compose down

# Rebuild and start
docker-compose up -d --build
```

## Environment Variables

- `PORT` - Server port (default: 5001)
- `WINDY_API_KEY` - Windy.com API key for wind data
- `TOMTOM_API_KEY` - TomTom API key for traffic data

## Notes

- The application runs as non-root user (appuser) for security
- Python cache is disabled for faster startup
- All logs are sent to stdout/stderr for Docker logging
