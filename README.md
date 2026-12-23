# Noise Monitoring System (MVP)

A lean, privacy-first, serverless environmental noise monitoring system designed to track dBA levels and alert property owners (e.g., Airbnb hosts, property managers) of sustained noise violations.

This monorepo contains the hardware firmware, AWS cloud infrastructure, and the web visualization dashboard.

---

## Repository Structure

```text
noise-monitoring-system/
├── .ai/                     # AI Agent configuration guidelines
├── docs/                    # Complete product specifications and design steps (00 to 20)
├── firmware/                # ESP32-S3 firmware application (PlatformIO / Arduino)
├── backend/                 # Serverless AWS Lambda handlers and Terraform IaC definitions
└── dashboard/               # React Vite Tailwind PWA dashboard
```

---

## Get Started

### 1. Firmware Setup (ESP32-S3)
The firmware requires the **PlatformIO Core CLI** or the **VS Code PlatformIO extension** to compile.

#### If you saw `pio: command not found`:
1. **Option A (Recommended):** Install the **PlatformIO IDE** extension inside Visual Studio Code. It automatically manages the `pio` CLI binary inside your workspace.
2. **Option B (Command Line):** Install PlatformIO Core using Python:
   ```bash
   pip install platformio
   ```
   *Make sure python scripts are added to your system PATH.*

#### Build & Flash:
Once `pio` is installed, you can build and flash the code:
```bash
cd firmware
pio run         # Build the firmware binaries
pio run -t upload  # Flash to the connected ESP32-S3 over USB
```
*Note: Set `SIMULATE_AUDIO` to `1` in `main.cpp` if you want to test the system logs without a physical I2S microphone connected.*

---

### 2. Dashboard Sandbox (React PWA)
You can run the web dashboard locally in under a minute without needing any active AWS cloud resources. It falls back to a locally persistent sandbox mode using `localStorage`.

```bash
cd dashboard
npm ci
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser. You can modify threshold values, rename devices, and observe real-time dBA graphs refresh immediately.

---

### 3. Cloud Backend (AWS Serverless)

The REST API requires a Cognito user pool and app client. Set
`TF_VAR_cognito_user_pool_arn` and `TF_VAR_cognito_app_client_id` using local
configuration. Configure the app client so users cannot write `custom:org_id`
or `custom:device_id`. Set these attributes during trusted provisioning and
register each device under its organization's DynamoDB partition. Dashboard
identities need only the organization claim. Device identities also need the
matching device claim to poll pairing commands or report pairing results.

```bash
cd backend/terraform
terraform init
terraform plan
terraform apply
```
Use an AWS deployment role with permissions scoped to the managed resources.
API clients must send a Cognito ID token in the `Authorization` header.
The built-in dashboard sandbox runs without login. Connecting it to AWS
requires a Cognito sign-in integration that supplies the token at runtime.

## Quality and Security

GitHub Actions runs the following checks on pull requests, pushes to `main`,
and weekly. The dashboard toolchain uses Node.js 24 in CI.

- Backend: `python -m unittest discover -s backend -b`
- Dashboard (from `dashboard/`): `npm ci`, `npm test`, `npm run build`, and `npm audit --audit-level=moderate`
- Firmware: `python firmware/test/validate_alert_tuning.py`, `pio test -d firmware -e native`, and `pio run -d firmware -e esp32-s3-devkitc-1`. Native tests require GCC.
- Terraform (from `backend/terraform/`): `terraform fmt -check`, `terraform init -backend=false -input=false`, and `terraform validate`
- Secrets: `gitleaks git --log-opts="--all --full-history" --redact=100 .`. Use `gitleaks git --staged --redact=100 .` before committing.

Keep environment files, private keys, and Terraform state out of Git. Vite
variables prefixed with `VITE_` are bundled into public browser assets.
Use [GitHub private vulnerability reporting](https://github.com/multi92sb/noise-monitoring-system/security/advisories/new)
to report security issues. Revoke or rotate exposed credentials before
removing them from source or history.

For an existing AWS deployment, protect the API before reuse. Review existing
Lambda logs and remove old pairing command records that lack an expiry.
Rotate camera and speaker credentials submitted to an earlier deployment.
