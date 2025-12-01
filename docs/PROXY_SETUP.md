# Gemini API Proxy Setup Guide

## Overview

This project supports routing Gemini API requests through an nginx proxy server to bypass regional restrictions. The proxy is configured on a HOSTKEY USA server (your-proxy-server:8888) that forwards all requests to Google's Gemini API.

## Architecture

```
┌─────────────────────┐         ┌──────────────────────┐         ┌─────────────────────┐
│  Python Application │ ------> │   nginx Proxy Server │ ------> │     Gemini API      │
│   (Timeweb Server)  │         │   (HOSTKEY USA)      │         │   (Google Cloud)    │
│   92.51.37.22       │         │   your-proxy-server:8888 │         │  googleapis.com     │
└─────────────────────┘         └──────────────────────┘         └─────────────────────┘
     Germany                            USA                          Global
```

## Benefits

| Feature | Value |
|---------|-------|
| **IP Location** | USA (HOSTKEY datacenter) ✅ |
| **Gemini Access** | Available in US region ✅ |
| **Security** | IP whitelist (92.51.37.22 only) |
| **Performance** | nginx - high performance proxy |
| **Cost** | $0 (using existing server) |
| **Logging** | Full access logs available |

## Configuration

### 1. Environment Variables

The proxy is configured via `.env` file:

```bash
# Gemini API Proxy Configuration
GEMINI_PROXY_URL=http://your-proxy-server:8888
```

**To disable proxy** (use direct connection):
```bash
GEMINI_PROXY_URL=
```

### 2. Application Code

The proxy is automatically used when `GEMINI_PROXY_URL` is set. The following components support proxy:

- `src/rag/embeddings.py` - Gemini embeddings (gemini-embedding-001)
- `src/rag/llm.py` - Gemini LLM (gemini-2.5-flash-lite)

### 3. nginx Configuration (on your-proxy-server)

The nginx proxy is configured with the following key settings:

```nginx
server {
    listen 8888;

    # Security: Allow only Timeweb server
    allow 92.51.37.22;
    deny all;

    # Health check endpoint
    location /health {
        return 200 "Gemini Proxy is running on HOSTKEY USA\n";
    }

    # Proxy all requests to Gemini API
    location / {
        proxy_pass https://generativelanguage.googleapis.com;
        proxy_set_header Host generativelanguage.googleapis.com;
        # ... additional proxy settings
    }
}
```

## Testing

### Quick Health Check

Test if the proxy server is accessible:

```bash
./check_proxy_health.sh
```

This script checks:
1. Network connectivity to proxy server
2. nginx health endpoint response
3. Current server IP verification

### Full Gemini API Test

Test both embeddings and LLM through the proxy:

```bash
python test_gemini_proxy.py
```

This script verifies:
1. Gemini embeddings API works through proxy
2. Gemini LLM API works through proxy
3. Configuration is loaded correctly

Expected output when proxy is working:

```
================================================================================
GEMINI API PROXY CONFIGURATION
================================================================================

Proxy URL: http://your-proxy-server:8888
Embedding Model: gemini-embedding-001
LLM Model: gemini-2.5-flash-lite
Temperature: 0.3

⚠️  PROXY MODE ENABLED
   All requests will be routed through: http://your-proxy-server:8888

================================================================================
TESTING GEMINI EMBEDDINGS
================================================================================

✅ SUCCESS!
   Embedding dimension: 3072

================================================================================
TESTING GEMINI LLM
================================================================================

✅ SUCCESS!

================================================================================
🎉 ALL TESTS PASSED!
================================================================================
```

### Manual Testing

You can also test the proxy manually:

```bash
# Test health endpoint
curl http://your-proxy-server:8888/health

# Test Gemini API through proxy
curl -v http://your-proxy-server:8888/v1beta/models \
  -H "x-goog-api-key: YOUR_API_KEY"
```

## Running the Application

### 1. Start Application with Proxy

Simply run your application normally:

```bash
python -m src.main
```

Look for these log messages on startup:

```
INFO | Initialized Gemini embeddings with model: gemini-embedding-001 via proxy: http://your-proxy-server:8888
INFO | Initialized Gemini LLM with model: gemini-2.5-flash-lite via proxy: http://your-proxy-server:8888
```

### 2. Start Application WITHOUT Proxy

To bypass the proxy and use direct connection:

1. Edit `.env`:
   ```bash
   GEMINI_PROXY_URL=
   ```

2. Restart application:
   ```bash
   python -m src.main
   ```

Log messages will show:
```
INFO | Initialized Gemini embeddings with model: gemini-embedding-001
INFO | Initialized Gemini LLM with model: gemini-2.5-flash-lite
```

## Troubleshooting

### Problem: "Cannot reach proxy server"

**Possible causes:**
- nginx not running on your-proxy-server
- Port 8888 blocked by firewall
- IP whitelist doesn't include your server

**Solutions:**
```bash
# On proxy server (your-proxy-server)
sudo systemctl status nginx
sudo ss -tuln | grep 8888
sudo tail -f /var/log/nginx/gemini-proxy-error.log

# Check firewall
sudo ufw status
sudo ufw allow 8888/tcp
```

### Problem: "User location is not supported"

**Possible causes:**
- Proxy not being used (GEMINI_PROXY_URL not set or wrong)
- Requests bypassing proxy

**Solutions:**
1. Verify `.env` has correct `GEMINI_PROXY_URL`
2. Restart application to reload configuration
3. Check logs for "via proxy" message

### Problem: nginx returns 403 Forbidden

**Possible causes:**
- Your server IP (92.51.37.22) not in nginx allow list
- nginx access control misconfigured

**Solutions:**
```bash
# On proxy server (your-proxy-server)
# Check nginx config
cat /etc/nginx/sites-available/gemini-proxy

# Verify allow directive includes your IP
# Should have: allow 92.51.37.22;
```

### Problem: Slow response times

**Possible causes:**
- Network latency between servers
- nginx buffer/timeout settings

**Solutions:**
Check nginx proxy settings:
```nginx
proxy_connect_timeout 60s;
proxy_read_timeout 60s;
proxy_buffer_size 128k;
```

## Security Considerations

### Access Control

The nginx proxy is configured with IP-based access control:

```nginx
allow 92.51.37.22;  # Timeweb server only
deny all;
```

**Important:** Only the Timeweb server (92.51.37.22) can access the proxy. All other connections are denied.

### API Key Security

- API key is sent in requests but never logged by nginx
- Use HTTPS between proxy and Gemini API
- Keep `.env` file permissions restrictive: `chmod 600 .env`

### Monitoring

Monitor proxy access logs:

```bash
# On proxy server (your-proxy-server)
sudo tail -f /var/log/nginx/gemini-proxy-access.log
sudo tail -f /var/log/nginx/gemini-proxy-error.log
```

## Rate Limits

The proxy does not impose additional rate limits. You are subject to standard Gemini API rate limits:

| Model | Requests/Min | Tokens/Min | Requests/Day |
|-------|--------------|------------|--------------|
| **gemini-embedding-001** | 3,000 | 1,000,000 | Unlimited |
| **gemini-2.5-flash-lite** | 1,000 | 1,000,000 | Unlimited |
| **gemini-2.5-flash** | 250 | 250,000 | 2,500 |
| **gemini-2.5-pro** | 50 | 500,000 | 2,500 |

Rate limiting and retry logic is handled by `src/utils/rate_limiter.py`.

## Maintenance

### Updating nginx Configuration

If you need to update nginx configuration on the proxy server:

```bash
# On your-proxy-server
sudo nano /etc/nginx/sites-available/gemini-proxy

# Test configuration
sudo nginx -t

# Reload if test passes
sudo systemctl reload nginx
```

### Monitoring Proxy Health

Set up a cron job to periodically check proxy health:

```bash
# Add to crontab
*/15 * * * * /opt/contract-rag-bot/check_proxy_health.sh >> /var/log/proxy_health.log 2>&1
```

### Backup Configuration

Keep a backup of nginx configuration:

```bash
# On your-proxy-server
sudo cp /etc/nginx/sites-available/gemini-proxy /root/gemini-proxy.backup
```

## References

- [Gemini API Documentation](https://ai.google.dev/docs)
- [nginx Proxy Configuration](http://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [google-genai Python SDK](https://github.com/googleapis/python-genai)

## Support

If you encounter issues:

1. Run `./check_proxy_health.sh`
2. Run `python test_gemini_proxy.py`
3. Check nginx logs on your-proxy-server
4. Verify `.env` configuration
5. Check application logs for detailed error messages
