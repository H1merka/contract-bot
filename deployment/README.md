# Deployment Files

This directory contains all files needed for deploying the Contract RAG Bot in various environments.

## Directory Structure

```
deployment/
├── systemd/              # systemd service files for Linux servers
│   └── contract-rag-bot.service
├── docker/               # Docker deployment files (if needed)
│   └── docker-compose.yml (future)
├── nginx/                # Nginx configuration (if needed)
│   └── contract-rag-bot.conf (future)
└── README.md             # This file
```

## Systemd Deployment

### Installation

```bash
# 1. Copy service file to systemd directory
sudo cp deployment/systemd/contract-rag-bot.service /etc/systemd/system/

# 2. Reload systemd daemon
sudo systemctl daemon-reload

# 3. Enable service to start on boot
sudo systemctl enable contract-rag-bot

# 4. Start the service
sudo systemctl start contract-rag-bot

# 5. Check status
sudo systemctl status contract-rag-bot
```

### Management Commands

```bash
# Start service
sudo systemctl start contract-rag-bot

# Stop service
sudo systemctl stop contract-rag-bot

# Restart service
sudo systemctl restart contract-rag-bot

# View logs
journalctl -u contract-rag-bot -f

# Check status
sudo systemctl status contract-rag-bot
```

### Health Check

```bash
# Run health check script
/opt/contract-rag-bot/scripts/healthcheck.sh
```

## Docker Deployment (Future)

Docker deployment files will be added here when needed.

## Environment-Specific Configurations

For different environments (development, staging, production), you can:

1. Copy the service file and modify parameters
2. Use different `.env` files
3. Adjust resource limits (MemoryMax, CPUQuota)

## Best Practices

- ✅ Keep deployment files separate from source code
- ✅ Version control all deployment configurations
- ✅ Document all environment-specific settings
- ✅ Test deployment on staging before production
- ✅ Keep secrets in environment variables, not in config files

## Troubleshooting

If you encounter issues, see:
- [SYSTEMD_FIX.md](../SYSTEMD_FIX.md) - systemd-specific issues
- [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md) - general deployment guide

## Security Notes

- Never commit `.env` files
- Never commit `service_account.json`
- Use proper file permissions (systemd files should be 644)
- Run service as non-root user when possible (currently root for testing)
