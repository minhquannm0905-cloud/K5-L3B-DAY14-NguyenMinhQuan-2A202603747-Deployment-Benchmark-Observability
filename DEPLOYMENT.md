# Deployment Information

## Student

- Name: Nguyen Minh Quan
- Student ID: 2A202603747
- Class: L3B

## Public URL

https://empowering-surprise-production-a9890a00.up.railway.app

## Platform

- Platform: Railway
- Environment: Production
- Region observed from response: Singapore (`sin1`)
- Application source: `06-lab-complete`
- Database: Managed Redis service on Railway

## Production verification

| Test | Result |
| --- | --- |
| `GET /health` | HTTP 200 |
| `GET /ready` | HTTP 200, Redis connected |
| `POST /ask` without API key | HTTP 401 |
| `POST /ask` with valid API key | HTTP 200 |

### Health check

```bash
curl -i \
  https://empowering-surprise-production-a9890a00.up.railway.app/health
```

Expected response:

```json
{
  "status": "ok",
  "environment": "production",
  "version": "1.0.0"
}
```

### Readiness check

```bash
curl -i \
  https://empowering-surprise-production-a9890a00.up.railway.app/ready
```

Expected response:

```json
{
  "status": "ready",
  "redis": "connected"
}
```

### Request without authentication

```bash
curl -i -X POST \
  https://empowering-surprise-production-a9890a00.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Hello"}'
```

Expected status:

```text
HTTP 401 Unauthorized
```

### Authenticated request

Set the API key locally without writing it into shell history:

```bash
read -s -p "API key: " API_KEY
echo
```

Then test:

```bash
curl -i -X POST \
  https://empowering-surprise-production-a9890a00.up.railway.app/ask \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"public-test","question":"Hello"}'
```

Expected status:

```text
HTTP 200 OK
```

After testing:

```bash
unset API_KEY
```

## Environment variables configured on Railway

- `ENVIRONMENT`
- `AGENT_API_KEY`
- `REDIS_URL`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD`
- `PORT` is supplied by Railway.

No secret value is stored in this repository.
