# Douglas County Watch

A personal incident dashboard for Lawrence-Douglas County Fire Medical (PulsePoint agency `EMS1306`). The site is intended for free GitHub Pages hosting; GitHub Actions performs a scheduled connectivity diagnostic.

## Current status

The dashboard deliberately starts in **OFFLINE** state with no fabricated incidents. It will show **LIVE** only after a successful collector run produces parsed incident records. If collection stops after a successful run, the last successful snapshot should be retained and shown as **STALE**.

## Deployment

1. Open **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**, branch `main`, folder `/ (root)`, then Save.
3. Open the **Actions** tab and enable workflows if GitHub prompts you.

The scheduled workflow checks whether PulsePoint's public webapp endpoint can be reached from GitHub-hosted runners. PulsePoint's endpoint is undocumented and may return an encrypted response or block cloud requests. The diagnostic does not bypass access controls or claim encrypted payloads are usable incident data.

Dashboard URL after Pages is enabled: `https://amcurnes-lab.github.io/douglas-county-watch/`

Not an official emergency dispatch service. Do not use for emergency response.
