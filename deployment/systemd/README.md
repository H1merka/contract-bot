# Systemd Service Configuration

## Quick Install

```bash
# From project root
sudo cp deployment/systemd/contract-rag-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable contract-rag-bot
sudo systemctl start contract-rag-bot
```

## Service File: contract-rag-bot.service

This systemd service file is configured to:

- ✅ Run the bot as a system service
- ✅ Auto-restart on failure
- ✅ Load environment from `.env` file
- ✅ Set proper timeouts for slow operations
- ✅ Limit resource usage (2GB RAM, 200% CPU)
- ✅ Log to systemd journal

## Configuration Options

### Changing User

To run as a different user (recommended for production):

```ini
[Service]
User=botuser
Group=botuser
```

### Adjusting Resource Limits

```ini
[Service]
MemoryMax=4G          # Increase if needed
CPUQuota=400%         # 4 cores max
LimitNOFILE=131072    # More file handles
```

### Changing Working Directory

```ini
[Service]
WorkingDirectory=/path/to/your/bot
EnvironmentFile=/path/to/your/.env
```

## Environment Variables

The service loads variables from:
1. `EnvironmentFile=/opt/contract-rag-bot/.env` (primary)
2. `Environment=` directives in service file

Make sure your `.env` file exists and is readable by the service user.

## Logs

View logs with journalctl:

```bash
# Last 50 lines
journalctl -u contract-rag-bot -n 50

# Follow logs in real-time
journalctl -u contract-rag-bot -f

# Logs from last hour
journalctl -u contract-rag-bot --since "1 hour ago"

# Export logs to file
journalctl -u contract-rag-bot --since today > bot.log
```

## Troubleshooting

### Service won't start

```bash
# Check service file syntax
systemd-analyze verify /etc/systemd/system/contract-rag-bot.service

# Check for errors
journalctl -u contract-rag-bot -xe

# Check permissions
ls -la /opt/contract-rag-bot/.env
ls -la /opt/contract-rag-bot/service_account.json
```

### Service starts but fails

```bash
# Check if .env is loaded
systemctl show contract-rag-bot -p Environment

# Check working directory
systemctl show contract-rag-bot -p WorkingDirectory

# Check process status
systemctl status contract-rag-bot -l
```

## Advanced Configuration

### Email notifications on failure

Create `/etc/systemd/system/contract-rag-bot-notify@.service`:

```ini
[Unit]
Description=Email notification for %i

[Service]
Type=oneshot
ExecStart=/usr/bin/mail -s "Service %i failed" admin@example.com
```

Then in main service file:

```ini
[Unit]
OnFailure=contract-rag-bot-notify@%n.service
```

### Watchdog support

To enable systemd watchdog (auto-restart on hang):

```ini
[Service]
WatchdogSec=180
NotifyAccess=main
```

Note: Requires sd_notify support in Python code.

## Production Recommendations

1. **Use dedicated user**:
   ```bash
   sudo useradd -r -s /bin/false botuser
   sudo chown -R botuser:botuser /opt/contract-rag-bot
   ```

2. **Enable SELinux/AppArmor** (if applicable)

3. **Set up log rotation**:
   ```bash
   # /etc/systemd/journald.conf
   SystemMaxUse=1G
   SystemMaxFileSize=100M
   ```

4. **Monitor service health**:
   ```bash
   # Add to cron
   */5 * * * * /opt/contract-rag-bot/scripts/healthcheck.sh
   ```

5. **Backup before updates**:
   ```bash
   sudo systemctl stop contract-rag-bot
   tar -czf backup-$(date +%Y%m%d).tar.gz /opt/contract-rag-bot
   # Update code
   sudo systemctl start contract-rag-bot
   ```

## See Also

- [SYSTEMD_FIX.md](../../SYSTEMD_FIX.md) - Troubleshooting systemd issues
- [DEPLOYMENT.md](../../docs/DEPLOYMENT.md) - General deployment guide
- Main [README.md](../../README.md) - Project overview
