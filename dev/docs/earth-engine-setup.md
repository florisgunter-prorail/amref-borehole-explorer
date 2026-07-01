# Earth Engine Setup For Partners

Each partner organization needs **its own Google account and Google Cloud project** for Earth Engine. The credentials used by ProRail during development cannot be shared with you, and you should not commit or circulate service-account keys in email or chat.

Earth Engine is optional for basic local-layer viewing, but it is required for:

- Cloud map overlays (rainfall, DEM, Sentinel-2, WorldCover, and similar layers).
- Live yield prediction, because the model samples Earth Engine layers at the clicked point.

If Earth Engine is not configured, the app still starts. The sidebar shows `GEE offline` and local layers continue to work.

## Overview

Complete these steps once per organization:

1. Create or choose a Google account for your team.
2. Create a Google Cloud project.
3. Register that project for Earth Engine access.
4. Enable the Earth Engine API on the project.
5. Confirm access in the Earth Engine Code Editor.
6. Create a service account and download a JSON key for the Streamlit app.
7. Configure the app with your project id and service-account credentials.

Official Google references:

- [Earth Engine access](https://developers.google.com/earth-engine/guides/access)
- [Earth Engine noncommercial tiers](https://developers.google.com/earth-engine/guides/noncommercial_tiers)
- [Service accounts for Earth Engine](https://developers.google.com/earth-engine/guides/service_account)

## Step 1: Create Or Choose A Google Account

Use a Google account that your organization controls, for example a shared project mailbox or an institutional Google Workspace account.

Avoid using a personal Gmail account unless your organization agrees to that for production use.

## Step 2: Create A Google Cloud Project

1. Sign in to the [Google Cloud Console](https://console.cloud.google.com/).
2. Open the project picker and choose **New Project**.
3. Give the project a clear name, for example `kenya-boreholes`.
4. Note the **Project ID**. The app needs this exact id later as `gee_project`.

If your organization already has a Cloud project for GIS or Earth Engine work, you can reuse it instead of creating a new one.

## Step 3: Register The Project For Earth Engine

Earth Engine access is tied to a Cloud project, not to this repository.

1. Open the Earth Engine registration page for your project:

   ```text
   https://code.earthengine.google.com/register?project=YOUR-PROJECT-ID
   ```

   Replace `YOUR-PROJECT-ID` with the Cloud project id from Step 2.

2. Choose the project purpose:

   | Purpose | When to choose it |
   | --- | --- |
   | **Noncommercial** | Research, education, NGO, or public-benefit water and health work that qualifies for unpaid Earth Engine access. |
   | **Commercial** | Private commercial consultancy or any use that does not qualify for noncommercial access. Requires billing. |

3. If you choose **noncommercial**, complete Google's eligibility questionnaire honestly. Public-benefit water and health mapping usually fits noncommercial use, but Google makes the final decision.

4. Select a noncommercial tier if prompted:

   - **Community** – small exploratory use.
   - **Contributor** – typical nonprofit or research team usage.
   - **Partner** – larger institutional programs; approval can take longer.

5. Finish registration. Access is usually enabled immediately after registration succeeds.

If registration is blocked or requires manual review, contact your AMREF project contact and Google Earth Engine support through the registration flow. Do not wait until field deployment day to do this step.

## Step 4: Enable The Earth Engine API

1. In Google Cloud Console, open **APIs & Services > Library**.
2. Search for **Google Earth Engine API**.
3. Select your project and click **Enable**.

If the API is already enabled, you can skip this step.

Direct link template:

```text
https://console.cloud.google.com/apis/library/earthengine.googleapis.com?project=YOUR-PROJECT-ID
```

## Step 5: Confirm Access In The Code Editor

Before configuring the Streamlit app, verify that your account and project can use Earth Engine:

1. Open [code.earthengine.google.com](https://code.earthengine.google.com/).
2. In the upper-right project selector, choose **Change Cloud Project** and select your project.
3. Run a simple script, for example:

   ```javascript
   print(ee.String('Earth Engine is working').getInfo());
   ```

4. If the script runs without an authentication or permission error, your human account and project registration are working.

If this step fails, fix Earth Engine registration before creating a service account.

## Step 6: Create A Service Account For The App

The Streamlit app should authenticate with a **service account**, not with a person's daily login password.

1. In Google Cloud Console, open **IAM & Admin > Service Accounts**.
2. Select your Earth Engine project.
3. Click **Create service account**.
4. Use a name such as `kenya-borehole-explorer`.
5. Grant the service account a project role that allows Earth Engine use. For a local partner deployment, **Editor** is the simplest working option. Your organization's cloud administrator may prefer a narrower custom role.
6. Finish creating the account.

Because the Cloud project is already registered for Earth Engine and the Earth Engine API is enabled, service accounts in that project can authenticate to Earth Engine when used with the correct project id.

## Step 7: Download The Service-Account JSON Key

1. Open the service account you just created.
2. Go to **Keys > Add key > Create new key > JSON**.
3. Save the downloaded JSON file locally, for example:

   ```text
   C:\Users\YourName\secrets\kenya-boreholes-gee.json
   ```

4. Treat this file like a password:

   - Do not commit it to git.
   - Do not upload it to GitHub, WhatsApp, email, or shared drives without encryption.
   - Restrict file permissions on the machine that runs the app.

If the key is lost or exposed, delete it in Google Cloud Console and create a new one.

## Step 8: Configure This App

Choose one of the methods below.

### Option A: Point To The JSON Key File (Recommended)

This is the easiest setup because you can use Google's downloaded JSON file directly.

```powershell
$env:GEE_PROJECT = "your-google-cloud-project-id"
$env:GEE_SERVICE_ACCOUNT_JSON = "C:\Users\YourName\secrets\kenya-boreholes-gee.json"
streamlit run app.py
```

To make this persistent for your user account:

```powershell
setx GEE_PROJECT "your-google-cloud-project-id"
setx GEE_SERVICE_ACCOUNT_JSON "C:\Users\YourName\secrets\kenya-boreholes-gee.json"
```

Restart PowerShell after using `setx`.

### Option B: Use Streamlit Secrets

1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
2. Set `gee_project` to your Cloud project id.
3. Copy the fields from the downloaded JSON key into the `[gee_service_account]` table.
4. Start the app normally:

   ```powershell
   streamlit run app.py
   ```

Example:

```toml
gee_project = "your-google-cloud-project-id"

[gee_service_account]
type = "service_account"
project_id = "your-google-cloud-project-id"
private_key_id = "replace-me"
private_key = "-----BEGIN PRIVATE KEY-----\nreplace-me\n-----END PRIVATE KEY-----\n"
client_email = "kenya-borehole-explorer@your-google-cloud-project-id.iam.gserviceaccount.com"
client_id = "replace-me"
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "replace-me"
universe_domain = "googleapis.com"
```

`.streamlit/secrets.toml` is gitignored and must never be committed.

## Step 9: Verify The App Connection

1. Start the app from the repository root.
2. Check the sidebar status pill:

   - `GEE connected` means authentication succeeded.
   - `GEE offline` means credentials are missing or rejected.

3. If the status is offline, open **Connection details** in the sidebar and read the error message.
4. Toggle a GEE layer such as elevation or rainfall in the layer control.
5. If needed, click **Retry Earth Engine** after fixing credentials.

The first GEE layer load can take a little time while tile URLs are fetched. Later loads are faster because of the local cache in `.gee_cache/`.

## Optional: Test Credentials In Python

From the repository root, after activating your virtual environment:

```powershell
python -c "import json, ee; info=json.load(open(r'C:\Users\YourName\secrets\kenya-boreholes-gee.json')); creds=ee.ServiceAccountCredentials(info['client_email'], key_data=json.dumps(info)); ee.Initialize(creds, project='your-google-cloud-project-id'); print('OK')"
```

If this prints `OK`, the service account and project id are valid for Earth Engine.

## Alternative: Personal Google Login For Temporary Testing

For short local testing only, a person with Earth Engine access on the project can use Application Default Credentials:

```powershell
$env:GEE_PROJECT = "your-google-cloud-project-id"
gcloud auth application-default login
streamlit run app.py
```

This requires the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) and is not ideal for shared partner machines or long-term deployment. Prefer a service account for normal use.

## Costs, Quotas, And Access Type

- **Noncommercial** projects can use Earth Engine without paying for Earth Engine compute, subject to Google's tier quotas and eligibility rules.
- **Commercial** projects require billing and pay for usage beyond free tiers.
- Some noncommercial tiers may still ask you to link a billing account for identity verification even when Earth Engine itself remains unpaid.

Review Google's current noncommercial tier documentation before registering, because quotas and verification rules change over time.

## Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| Sidebar shows `GEE offline` | No credentials configured | Complete Steps 6 to 8. |
| `Earth Engine not authenticated` | Wrong project id | Set `gee_project`, `GEE_PROJECT`, or `GOOGLE_CLOUD_PROJECT` to your Cloud project id. |
| `Service account credentials rejected` | Bad JSON key or wrong project | Re-download the key and confirm the service account belongs to the registered Earth Engine project. |
| Code Editor works, app does not | App using different project or key | Make sure the app uses the same Cloud project id as the Code Editor. |
| `invalid_grant` | Clock skew or revoked key | Sync system time; create a new service-account key if needed. |
| Layers are slow on first load | Normal cold start | Wait for the first tile request; later loads use `.gee_cache/`. |
| Registration blocked | Manual review required | Complete Google's questionnaire or contact your AMREF project contact / Google support early. |

If you are still blocked, send your AMREF project contact:

- The Cloud project id you registered.
- Whether you chose noncommercial or commercial access.
- The exact sidebar error text from **Connection details**.
