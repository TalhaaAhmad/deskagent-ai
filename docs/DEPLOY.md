# Putting DeskAgent online

> **Closed on 28 December 2026.** The AWS server and its saved settings were deleted, and the GitHub variable `AWS_ROLE_ARN` was removed, so pushes to `main` skip the backend. To put it online again, follow every step below.

After this one-time setup, every push to `main` updates both parts by itself.

```text
                     ┌─> Vercel builds frontend/ ──────────────────> the website
push to main ────────┤
                     └─> GitHub Actions: test ─> build the image ──> the server on AWS EC2

customer ──https──> Vercel ──/api, https──> Caddy ──> the backend ──> Supabase and Claude
                    (website)               └──── one EC2 server in Mumbai ────┘
```

GitHub Actions does the work of AWS CodeBuild here. There is one less service to set up, and you see the tests and the deployment in one place.

## What you need

| Account | For | Cost |
|---|---|---|
| [AWS](https://aws.amazon.com) | The backend | About $13 a month: server $8, address $4, disk $1. New accounts get up to $200 in credits for 6 months |
| [Vercel](https://vercel.com), signed in with GitHub | The website | Free on Hobby, which is for personal, non-commercial projects |
| [DuckDNS](https://www.duckdns.org) | A free name, needed for https | Free. With a domain of your own, use that instead |

Plan about 45 minutes. **Your keys and passwords go only into AWS (step 4).** Never put them in GitHub, Vercel or a chat.

## Setup, once

### 1. Create the server on AWS

1. Sign in to the [AWS console](https://console.aws.amazon.com). At the top right, choose the region **Asia Pacific (Mumbai) ap-south-1**. The database is there too.
2. Search for **CloudFormation**, then **Create stack**, **With new resources**.
3. Choose **Upload a template file** and pick `deploy/aws.yml` from this project. **Next**.
4. Stack name: `viano-shield`. Leave every other field as it is. **Next**.
5. Tick **I acknowledge that AWS CloudFormation might create IAM resources with custom names**. **Next**, then **Submit**.
6. Wait until it says `CREATE_COMPLETE`, about 3 minutes. Open the **Outputs** tab and leave it open.

Also set an alarm for costs: search for **Budgets**, **Create budget**, and use the monthly template with $15.

### 2. Give the server a name

1. Sign in to [DuckDNS](https://www.duckdns.org), complete its reCaptcha, and add a name, such as `viano-shield`.
2. In **current ip**, enter `ServerAddress` from the Outputs tab, and press **update ip**.

Your backend is now `viano-shield.duckdns.org`. The steps below call it `YOUR-NAME.duckdns.org`.

### 3. Tell GitHub where to deploy

On GitHub, open the repository, then **Settings**, **Secrets and variables**, **Actions**, and the **Variables** tab. Add these with **New repository variable**. None of them is a secret.

| Name | Value |
|---|---|
| `AWS_ROLE_ARN` | `AwsRoleArn` from the Outputs tab |
| `ECR_REPOSITORY` | `EcrRepository` from the Outputs tab |
| `EC2_INSTANCE_ID` | `Ec2InstanceId` from the Outputs tab |
| `BACKEND_DOMAIN` | `YOUR-NAME.duckdns.org`, without `https://` |
| `ACME_EMAIL` | Optional: your email. Caddy can then use a second certificate company if the first one fails |

### 4. Save the settings in AWS

1. In the AWS console, still in Mumbai, search for **Parameter Store**, then **Create parameter**.
2. Name: `/viano-shield/env`, exactly like that. Tier: **Standard**. Type: **SecureString**. Leave the key as it is.
3. Value: paste everything from your own `backend/.env`. Check two lines first:
   - `AI_MODE=live`
   - `DATABASE_URL` is the Supabase address, not `127.0.0.1`
4. **Create parameter**.

### 5. Deploy the backend

1. On GitHub, open **Actions**, **Deploy the backend**, **Run workflow**, on `main`. It takes about 4 minutes.
2. When it is green, open `https://YOUR-NAME.duckdns.org/api/health`. It says `"status": "ok"` and `"ai_mode": "live"`.

The first deployment also creates the tables and loads the sample data, including the help guide in `backend/app/db/sample_data.json`. Its warranty, return and delivery rules are made up, so correct them before this step.

### 6. Deploy the website

1. On Vercel: **Add New**, **Project**, and import this repository. If it isn't listed, press **Adjust GitHub App Permissions**.
2. Vercel finds two apps. Next to **frontend**, press **Import single project**. **Root Directory** then says `frontend`, and the preset **Next.js**.
3. **Environment Variables:** add `BACKEND_URL` with the value `https://YOUR-NAME.duckdns.org`.
4. Press **Deploy**. After a minute or two, open the address it shows, and write in the chat.

### 7. Create your owner account

Skip this if you can already sign in on your own computer: the database is the same.

```powershell
uv run --directory backend python -m app.db.add_owner
```

### 8. Protect your money

The chat is public now, and every message costs a little. In the [Claude Console](https://platform.claude.com), set a monthly spend limit that you can afford.

## Check that it is automatic

1. Make a small change on a branch, such as one word of the website, and open a pull request. **Check** runs all tests and tries a whole deployment.
2. Merge it into `main`.
3. Watch both: **Actions** on GitHub for the backend, and **Deployments** on Vercel for the website.

## Voice (optional)

Customers and the owner can send voice messages, and get voice messages back. Without these steps, everything else works and the microphone stays hidden.

1. Create an account at [ElevenLabs](https://elevenlabs.io), then an API key. Allow it only text to speech and speech to text, and give it a credit limit, because the chat is public.
2. Choose a voice there and copy its voice ID. ElevenLabs switches off its old "default" voices on 31 December 2026, so don't take one of those. On the free plan, voices from the Voice Library don't work through the API, so make your own with Voice Design.
3. Put both into `backend/.env` as `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`, and into `/viano-shield/env` for the website online. Then **Run workflow**.

December 2026: writing down speech costs about $0.20 an hour, and reading aloud about $0.04 for 1,000 characters. Recordings go to ElevenLabs to be written down. Those of customers and the AI's answers to them are kept in our database with the chat, in the table `recordings`: about 0.4 MB for a minute. The owner's own recordings aren't kept. ElevenLabs writes Urdu in Hindi letters, so a small Claude model then changes them to Roman Urdu.

## Every day

| You want to | Do this |
|---|---|
| Release something | Merge a green pull request into `main` |
| Change a key or setting | Edit `/viano-shield/env` in Parameter Store, then **Run workflow** as in step 5 |
| Change `BACKEND_URL` | Change it on Vercel, then **Redeploy**. It is built into the website |
| Go back | On GitHub, open the merged pull request, press **Revert**, and merge that. Both parts follow. Changes to the database stay |
| Read the backend's log | AWS console, **EC2**, **Instances**, `viano-shield-api-backend`, **Connect**, **Session Manager**. Then: `sudo docker logs --tail 100 -f $(sudo docker ps -qf label=app=viano-shield)` |

## What happens in a deployment

1. **Check** runs the backend and frontend tests, and `deploy/test.sh` tries the server script, on two free ports instead of 80 and 443. If one fails, the backend isn't deployed.
2. GitHub builds `backend/Dockerfile` and stores the image in AWS (ECR).
3. `deploy/server.sh` updates the database, and starts the new version **beside** the old one.
4. Once the new version is healthy, it takes over, and the old one finishes the answers it is writing. If it never gets healthy, the old one stays.

Vercel starts at the same moment and doesn't wait for the tests, but a website that doesn't build never replaces the old one. For a few minutes the new website can talk to the old backend. So when an endpoint changes, keep the old way working for one release.

## When something goes wrong

| You see | Do this |
|---|---|
| The **deploy** job is skipped | `AWS_ROLE_ARN` is missing in step 3, or it ran on another branch than `main` |
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | The repository was renamed or copied. Run `gh api repos/OWNER/REPO/actions/oidc/customization/sub`, and update the stack's `GitHubSubject` with that prefix and `:ref:refs/heads/main` |
| The stack fails at `GitHubProvider`, "already exists" | Delete the stack, and create it again with `CreateGitHubProvider` set to `no` |
| `InvalidInstanceId` | The server is still starting. Wait 5 minutes and run it again |
| `Can't read /viano-shield/env` | Check the name, and that Parameter Store is in the Mumbai region |
| `SESSION_SECRET ... is too short` | The value in step 4 isn't your real `backend/.env` |
| `the server runs, but https://... doesn't answer` | The DuckDNS name doesn't have `ServerAddress`. Correct it and run it again |
| `Caddy didn't start` | The lines above it show which program uses the port. If it happened in **Check**, press **Re-run failed jobs**. On the server, stop that program and run it again |
| Vercel: `Set BACKEND_URL` | Add it as in step 6, then redeploy |
| The website opens, but says there is no connection | Open the backend's `/api/health`. If that works, `BACKEND_URL` is wrong. It needs `https://` and no `/` at the end |
| Everything fails after some quiet weeks | Supabase pauses unused free projects. Open the project there and restore it |

## How it is protected

- There are no AWS keys anywhere. GitHub signs in for a few minutes at a time, and only from `main` of this repository.
- The server has no SSH and no password. Only ports 80 and 443 are open.
- The settings are encrypted in AWS, and never in the image, in Git or in a log.
- The app runs without root rights, and can't use the server's AWS permissions.

## Remove everything

1. AWS: **CloudFormation**, `viano-shield`, **Delete**. Then delete `/viano-shield/env` in Parameter Store. This ends the costs.
2. Vercel: the project's **Settings**, **Delete Project**.
3. Remove the name on DuckDNS.
