# Saarthi Cloud 0.6

[Portfolio setup](../PORTFOLIO.md) describes private ledger transfer, dated warning records and aggregate alerts.

This is an end-of-day research service. It has no order endpoints. Start in synthetic mode. Review [the historical study](../Validation.html) before interpreting a breakout. The default strategy lost money after estimated costs on the study panel.

## Try the worker locally

From the repository root on Linux, use Python 3.11 or later. The first run creates local secrets. Do not commit the runtime directory. No broker or Oracle login is needed.

    python3 cloud/bootstrap.py
    python3 -m cloud.worker once
    python3 -m cloud.worker verify

Open cloud/runtime/reports/latest.html in your browser. Running twice on the same IST day returns the original result. Without PGHOST, the CLI uses a local SQLite database for testing. The Docker worker uses PostgreSQL. Never treat the two databases as interchangeable. Run bash cloud/ops/check with Python and Node installed to test the source in isolation.

## Deploy on Oracle Cloud

You need an existing OCI account, a home region with A1 capacity, an SSH key pair and a machine with Terraform and OCI provider credentials. Use an authorized compartment. Existing Ubuntu servers can skip Terraform entirely.

1. Review cloud/terraform/main.tf. It creates one VCN, a public subnet, a gateway, a route table, a security list and one 2 OCPU, 12 GB Arm A1 VM with a 50 GB boot disk. Only SSH from the administrator’s IPv4 /32 is allowed inbound. Outbound traffic is unrestricted. Budget for possible compute, public IP, disk, backup and network charges. Verify available quotas in the console. A free quota is not an uptime guarantee.
2. Copy cloud/terraform/example.tfvars.sample to cloud/terraform/terraform.tfvars. Use your tenancy’s home region, correct availability domain, compartment, **Ubuntu 24.04 Arm64** image OCID and public key. Keep private keys and OCI credentials outside this repository.
3. Run the following from the repository root. Review the plan and pricing before applying. Nothing here runs Terraform automatically.

        terraform -chdir=cloud/terraform init
        terraform -chdir=cloud/terraform validate
        terraform -chdir=cloud/terraform plan -out=review.tfplan
        terraform -chdir=cloud/terraform apply review.tfplan
        terraform -chdir=cloud/terraform output -raw public_ip

4. SSH to the VM as ubuntu. Wait for cloud-init with sudo cloud-init status --wait. Check sudo docker compose version. The cloud-init file installs Docker, Compose v2, Git, age, Python and curl. If package installation failed check /var/log/cloud-init-output.log before proceeding. Use a read-only GitHub deploy key or securely copy a clean release. Never copy your personal GitHub or OCI private key to the VM.
5. From the extracted project root on the VM, initialize the runtime as ubuntu. Run Docker commands through sudo if required. Bootstrap records the unprivileged UID for the worker.

        python3 cloud/bootstrap.py
        sudo bash cloud/ops/smoke
        sudo sh cloud/ops/compose ps

   The demo smoke script starts the stack, checks Prometheus and Alertmanager configs, verifies the audit chain, queries a scraped worker metric, probes Grafana and confirms an HTML report. It leaves the stack running. If a check fails inspect sudo sh cloud/ops/compose logs --tail 80. Confirm the database is healthy and the image versions are available for Arm64. No passwords belong in issue reports.
6. On your Windows computer, use an SSH tunnel in PowerShell, replacing VM_IP with the address from Terraform.

        ssh -N -L 3000:127.0.0.1:3000 ubuntu@VM_IP

   Visit [Grafana](http://127.0.0.1:3000). Sign in as admin using the generated cloud/runtime/secrets/grafana_password on the VM. Do not publish port 3000. Under Dashboards → Saarthi, check all seven boards. Copy the daily private HTML to your laptop using scp with the actual project path, e.g. scp ubuntu@VM_IP:~/saarthi_trading_agent/cloud/runtime/reports/latest.html . . Verify its date and demo label. Published snapshots are static.

## Configure research

The worker reads cloud/runtime/config.json. Start with the generated file and preserve the numeric fields. For each configuration or secret change run sudo sh cloud/ops/compose up -d --build --force-recreate worker alertmanager. Recreate after atomic file replacements because bind mounts can retain an older file. Keep only one worker instance. Report dates are Indian time.

| Setting | Behavior |
|---|---|
| source = demo | Synthetic run at startup and once each IST date. Paper mode is forbidden. |
| source = files | Place authorized bars.csv and reference.csv under cloud/runtime/data. Other supported desktop CSVs are optional. |
| source = upstox | Store a read-only token in cloud/runtime/secrets/upstox and a verified symbol-to-instrument JSON object in cloud/runtime/data/mapping.json. The worker requests 540 calendar days of daily bars for up to 100 instruments. No OAuth refresh. |
| reference_host | Optional trusted public HTTPS hostname serving /YYYY-MM-DD.csv in the reference format. Otherwise supply reference.csv. No redirects, credentials or URL parameters. Only configure a feed you have permission to retrieve. |
| feeds | Set true for dated RSS 2.0 event collection. Copy the reviewed data/feeds.example.json format to the runtime data directory as feeds.json and list trusted hostnames under feed_hosts. Only administratively curated URLs are safe. No automatic company verification. |
| capture | Optional NIFTY snapshot when source is upstox. Maintain runtime/data/expiries.json as an array of objects with expiry (ISO date), lot (actual integer) and rate (decimal). At 15:15–15:24 IST, capture the nearest unexpired series once. Missed capture blocks the report. Keep manual options.csv empty. No inferred expiry roll, holiday hours, exchange timestamp guarantee or automatic lot updates. |
| paper | Enable only after two independent histories and paper parameters are verified. Journal settings lock on first run. The paper ledger advances only on consecutive checked sessions. It is separate from desktop and daily.py ledgers. |

For optional service token files, set mode 0444 inside the private 0700 runtime parent so container users can read only their designated mounts. Keep the parent private. Compose secrets are local files, not an encrypted vault. Do not use an account with trading privileges. Do not paste keys into chat.

The 17:45 IST schedule is for regular end-of-day analysis. The worker polls every 30 seconds and retries errors after two minutes. It does not backfill missed days. It requires independent, aligned histories with the same provider conventions, more than 64 observations and the requested last date. Identity and independence of feeds require human verification. Source mismatches stop publication. A failed run leaves the previous report intact. Check the date before using it.

The built-in equity calendar is limited to 2025–26. Before 2027 or for special corrections supply a sorted unique runtime/data/calendar.csv, header date, one trading date per line, covering the entire historical panel through a future session. Overrides are authoritative. Review special trading hours manually. The service stops when the calendar expires. Quarterly/yearly earnings, contracts and portfolio lots still require authorized structured data. This build does not run the optional desktop language model or auto-promote strategies.

## Stop and recovery

    touch cloud/runtime/data/HALT
    sudo sh cloud/ops/compose stop worker

The marker blocks future runs and captures. Stopping the worker interrupts an active process. Remove only your HALT marker after investigation and restart with sudo sh cloud/ops/compose start worker. A paper drawdown pause remains in the ledger. The status page tests process liveness. Alerts and the dated report reveal data failures. A journal gap requires review and reconstruction from the missing authorized sessions. Do not bypass it by changing dates.

The daily key is the mode plus session date. A repeated run republishes the original result instead of entering positions again. Mode changes can produce distinct same-day research and paper reports. A transaction stores a canonical research snapshot and the latest journal state together. Previous sessions retain their own decisions. The SHA-256 chain detects edits when checked against a trusted external checkpoint. It is not an immutable ledger. Save the following output off the VM.

    sudo sh cloud/ops/compose exec -T worker python -m cloud.worker verify

## Alerts and backups

Prometheus stores aggregate measurements for up to 30 days or 1 GB. Grafana shows observations over publication time, not historical price charts. Alertmanager initially routes locally without external delivery. For Telegram put the bot token in runtime/secrets/telegram, copy monitoring/telegram.example.yml to runtime/alerts.yml, set the actual chat ID and recreate the services. Use only a private authorized channel. No credentials or individual ticker labels appear in worker metrics. Telegram receives operational alert text, not investment recommendations.

For independent outage detection store a private HTTPS ping URL in runtime/secrets/watchdog. The service expects HTTP 200, pings every five minutes and sends no account data. Configure the external service to notify you after 15 minutes of silence. A heartbeat indicates scheduler activity, not successful data ingestion. Test alert delivery before relying on it.

The password files, runtime settings, input panel and option history need separate encrypted backups. To back up the PostgreSQL research schema, generate an age key on a separate trusted machine. Keep the private identity off the VM. From the project root substitute the public recipient below. Store the encrypted output and checksum offsite. Backups are manual unless independently scheduled.

    sudo env AGE_RECIPIENT=age1YOURPUBLICKEY bash cloud/ops/backup

On a trusted recovery host with an isolated running stack, verify the checksum and pipe decrypted bytes into bash cloud/ops/restore-test. It creates a disposable database and checks the row count. It never restores into an existing ledger. Verify the hash chain and latest checkpoint before promoting any recovered database. A restore drill is required before relying on this backup route.

Compose uses local persistent volumes. Use sudo sh cloud/ops/compose down without -v to preserve them. Terraform prevent_destroy guards the instance against accidental replacement. Stopping containers does not stop OCI billing. Review retained volumes and resources in the console.

## Verification boundaries

The development tests cover SQLite, the real Python analysis path with test data, report generation, HTTP metrics, retries via reruns, integrity checks, mocked options capture, restarts and risk gates. YAML and dashboard JSON can be checked without containers. Use the smoke script to validate real PostgreSQL, Docker images, Grafana provisioning and PromQL on the target host. Terraform, OCI capacity, remote feeds, notification delivery and restore drills require the corresponding infrastructure.

References: [OCI quotas](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [Upstox read-only token](https://upstox.com/developer/api-documentation/analytics-token/), [Prometheus alerts](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/), [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/).
