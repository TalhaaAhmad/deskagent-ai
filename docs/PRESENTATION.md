# DeskAgent online: guide for the presentation

> **Closed on 28 December 2026.** The AWS server and its saved settings were deleted, and the GitHub variable `AWS_ROLE_ARN` was removed, so pushes to `main` skip the backend. This guide describes how it ran until then.

What runs where, why it is there, how to change it, and answers to likely questions. The setup steps are in [DEPLOY.md](DEPLOY.md).

| | Address |
|---|---|
| The website, for customers | https://deskagent-ai.vercel.app |
| The dashboard, for the owner | https://deskagent-ai.vercel.app/owner |
| The backend's health check | https://viano-shield.duckdns.org/api/health |

## The project in 30 seconds

> DeskAgent is an AI receptionist for an AC and home maintenance business. Customers write in Roman Urdu or English. It answers questions, finds free times, and shows live cards in the chat: free times, prices, a summary to confirm. The customer books with one tap. The owner sees everything in a dashboard. An AI assistant on every page there answers questions and gets work done, after the owner's yes. The website runs on Vercel and the backend on AWS. Every change on GitHub's main branch is tested and goes online by itself.

## How it fits together

```text
Customer or owner
      │ https
      v
Vercel: the website (Next.js)
      │ /api, https
      v
AWS EC2 in Mumbai: Caddy ──> Docker container: the backend (FastAPI)
                                   │                  │                  │
                                   v                  v                  v
                          Supabase: database     Claude: the AI     ElevenLabs: voice
```

**What happens when a customer writes a message**

1. The website sends it to the backend.
2. The backend loads the chat and asks Claude what to do.
3. Claude can't touch the database. It can only ask for one of eight tools, such as "find free times" or "work out the price".
4. Our code runs the tool, checks the rules, and gives Claude the result.
5. Claude writes a short answer and chooses which card to show. Our code checks both, and fills the card with real names, prices and times.
6. The customer taps a card. A simple tap, such as a time, is answered by our code at once, without waiting for Claude.
7. Only the customer's **Confirm** button saves a booking. Then the time, stock and price are checked once more.

A **voice message** takes one step more at each end. ElevenLabs writes it down before Claude reads it, and speaks the answer when somebody presses play.

## Generative UI: the AI builds the screen

Most chatbots answer with text. Here the AI also chooses **what appears**: free times, products, a form, a summary, a booking or a safety warning. The same idea works for the owner: "Who is free tomorrow?" shows the team's day, with buttons that assign a technician.

| | Who decides |
|---|---|
| Which card appears, and the words above it | The AI |
| Every name, price, time and stock count on the card | Our code, from the database |
| What is saved | The person who presses the button |

So the screen adapts to the conversation, but the AI can't invent a price or book anything.

## The screens

| Page | What it is for |
|---|---|
| `/` | The customer's chat with the live cards |
| `/form` | The same chat without the AI, with taps alone |
| `/owner` | Home: what needs the owner, and today's visits. The assistant's button is on every page |
| `/owner/requests` | Every booking and order. Send a technician, edit, pack, cancel |
| `/owner/chats` | Read chats and take over from the AI |
| `/owner/catalogue` | Services, products and the AI's answers |
| `/owner/schedule` | Who works when |

Every page works on a phone, a tablet and a computer. "Aangan" is a stand-in for the business name, set in one place: `frontend/src/lib/brand.js`, or `NEXT_PUBLIC_BUSINESS_NAME` on Vercel.

## Every service, and what it does

### AWS (region: Mumbai)

Everything is named Viano Shield.

| Service | Its name | What it does | In simple words |
|---|---|---|---|
| **CloudFormation** | `viano-shield` | Created all the parts below from one file, `deploy/aws.yml` | The building plan |
| **EC2** | `viano-shield-api-backend` | The server, size t3.micro, that runs the backend | The computer that is always on |
| **Elastic IP** | `viano-shield-api-backend` | A fixed address, 3.108.248.191 | The server's phone number |
| **Security group** | `viano-shield-web` | A firewall. Only web traffic (ports 80 and 443) gets in | The guard at the door |
| **ECR** | `viano-shield-api-backend` | Stores the newest five Docker images | The shelf with finished versions |
| **Parameter Store** | `/viano-shield/env` | Keeps the AI key and database password, encrypted | The safe |
| **Systems Manager** | (built in) | Runs the update on the server, without SSH | The remote control |
| **IAM role** | `viano-shield-server` | Lets the server read its images and its settings | The server's ID card |
| **IAM role** | `viano-shield-github-deploy` | Lets GitHub deploy, only from our `main` branch | GitHub's visitor pass |

AWS also made a storage bucket, `cf-templates-…`, with a copy of the building plan.

### The others

| Service | Its name | What it does |
|---|---|---|
| **GitHub** | `TalhaaAhmad/deskagent-ai` | Keeps the code and its history |
| **GitHub Actions** | `Check`, `Deploy the backend` | Tests every change, builds the Docker image and updates the server |
| **Vercel** | `deskagent-ai` | Builds and runs the website |
| **DuckDNS** | `viano-shield.duckdns.org` | A free name for the server. https needs a name |
| **Caddy** | on the server | Gets the https certificate, renews it, and passes requests to the backend |
| **Let's Encrypt** | | Gives out the https certificate, free |
| **Supabase** | PostgreSQL in Mumbai | The database: customers, bookings, orders, chats |
| **Claude** (Anthropic) | `claude-opus-5-6` | The AI model |
| **ElevenLabs** | `scribe_v3`, `eleven_v4_turbo` | Turns voice messages into text, and answers into speech |

## How automatic deployment works

This is called **CI/CD**: continuous integration (test every change) and continuous deployment (publish it automatically).

```text
merge into main ─┬─> Vercel builds the website ─────────────────────> online
                 └─> GitHub Actions: tests ─> Docker image ─> ECR ─> server ─> online
```

1. I change the code on a branch and open a **pull request**.
2. **Check** runs: 418 backend tests, the website's tests, and a trial deployment on GitHub's own computer.
3. When it is green, I merge it into `main`.
4. GitHub Actions tests again, builds the Docker image, stores it in ECR, and tells the server to use it.
5. The new version starts **beside** the old one and takes over only when it is healthy. If it isn't, the old one stays.

The first real deployment took 3 minutes and 20 seconds, tests included.

## How to change things

| I want to change | Where | Then |
|---|---|---|
| The code | A branch, a pull request, then merge into `main` | Both parts update by themselves |
| Prices, stock, services, the AI's answers | The dashboard, **Catalogue** | Works at once |
| Technicians, working hours, days off | The dashboard, **Schedule** | Works at once |
| The business name on the website | Vercel, **Environment Variables**, `NEXT_PUBLIC_BUSINESS_NAME` | Vercel, **Deployments**, **Redeploy** |
| The AI key, voice key or database password | AWS, **Parameter Store**, `/viano-shield/env`, **Edit** | GitHub, **Actions**, **Deploy the backend**, **Run workflow** |
| The backend's address | Vercel, **Settings**, **Environment Variables**, `BACKEND_URL` | Vercel, **Deployments**, **Redeploy** |
| The website's address | Vercel, **Settings**, **Domains** | Works at once |
| The server's size | AWS, **CloudFormation**, `viano-shield`, **Update stack**, `InstanceType` | The server restarts, so it is offline for a few minutes |
| Go back to the version before | GitHub: the merged pull request, **Revert**, merge that | Both parts go back. The database doesn't |

**Watch it work:** GitHub's **Actions** tab for the backend, and Vercel's **Deployments** for the website.

**Free times** exist for about four weeks ahead, except Sundays. Each deployment adds the next weeks. If the chat finds no free times, press **Run workflow**.

## Before the presentation

- [ ] Create the owner account, if it doesn't exist: `uv run --directory backend python -m app.db.add_owner`
- [ ] Open the website, ask one question, and sign in to the dashboard
- [ ] Set a monthly spend limit in the [Claude Console](https://platform.claude.com)
- [ ] Take screenshots of the chat, the dashboard and a green deployment, in case the internet is slow

## A demo in 8 minutes

1. **Ask:** "AC service kitne ki hai?" It answers with the price from the database.
2. **Book:** ask for a visit, tap a time, fill in the address, press **Confirm**. Use a made-up name and phone number. Point out that each card appears only when it is needed. If you type the details instead, with a mistake such as "hose numbar 14, strat 6", the form comes back filled in and spelled correctly, to check.
3. **Dashboard:** sign in at `/owner` and show the same booking. Then start a new chat, ask "Meri booking kab hai?" and give only the name and phone number: the AI finds it without the booking number.
4. **Owner's AI:** open the assistant in the corner and ask "Who is free tomorrow?". Then say "Add a technician Karim, 0300 1234567, AC, Hayatabad, 9 to 6 for four weeks". Show the steps it wants to do, and that nothing happens before **Yes, do it**.
5. **From a question to a booking:** in the chat, ask for a discount, so that it waits for the owner. Tell the assistant "Offer AC service for 2,000 tomorrow at 4. If they agree, book it", and approve. In the chat, answer "Ji theek hai": it is booked.
6. **Change a price** in the Catalogue, then ask the chat for it again. It gives the new price at once.
7. **Deployment:** open **Actions** on GitHub and show the green steps, then the server in EC2.

The strongest moment: merge a small change, such as one word on the website, and show it going online by itself.

## Questions and answers

**Why two platforms, Vercel and AWS?**
Vercel is made for Next.js and needs no server work. The backend must keep running and hold a connection open while the AI answers, so it has its own server.

**What is Docker, and why use it?**
It packs the app with everything it needs into one image. The image that passed the tests runs the same way on the server, so "it works on my computer" isn't a problem.

**Why GitHub Actions and not AWS CodeBuild?**
They do the same job. The code is already on GitHub, so there is one service less, and tests and deployment are in one place.

**What is EC2?**
A computer that we rent from Amazon by the hour. Ours is small, because the AI runs at Anthropic and the database at Supabase.

**What happens if you deploy broken code?**
The tests stop most of it. If it still gets to the server and doesn't become healthy, the old version keeps running. This is tested on every pull request.

**Is the site offline during an update?**
No. The new version starts beside the old one. The automatic test sends requests during an update, and none may fail.

**Where are your passwords and keys?**
Encrypted in AWS Parameter Store. They aren't on GitHub, in the Docker image or on Vercel.

**How does GitHub get into AWS without a password?**
With OIDC. GitHub proves which repository and branch it is, and AWS gives it access for a short time. It works only from our `main` branch.

**How do you enter the server without SSH?**
Through AWS Systems Manager. Port 22 is closed, so nobody can guess a password there.

**What if the AI is down?**
The same chat goes on with taps alone, so customers can still book, with the same rules for prices, times and stock. To show it at any time, open https://deskagent-ai.vercel.app/form. The dashboard keeps working too, except for its own AI.

**Can the AI give a wrong price or a false discount?**
Our code works out every price and total. The AI only passes it on, and its answer is checked first.

**What can the owner's AI do?**
Almost everything in the dashboard: technicians, hours, prices, stock, answers, requests, bookings, and messages to customers. It writes a plan, our code tries the whole plan out and undoes it, and the owner sees exactly what would happen. After the yes, all of it is saved together, or nothing.

**Can the owner's AI do something by mistake?**
Not without the owner's yes. If something changed between the question and the yes, nothing is saved and the owner checks again.

**What is generative UI, and why use it?**
The AI chooses the parts of the screen, not only the words. Tapping a time is faster than typing one, and there is less to misunderstand.

**What if a customer tries to trick the AI?**
Customer text is treated as untrusted. The AI has no tool to confirm, change a price or write to the database directly, so even a tricked AI can't do that.

**Can two customers book the same time?**
No. When the customer confirms, the time is checked again inside a locked database transaction.

**How do you know that the AI is good?**
We score it with 62 test conversations. The last run passed 61, with no serious mistake such as a made-up price. The owner's AI passed 27 of 27.

**What does it cost?**
About $13 a month for AWS, plus a small amount for each AI answer. Vercel, DuckDNS and Supabase are on free plans.

**Can it handle many users?**
It is right for one business. For more, use a larger server first, then several servers behind a load balancer.

**What are its limits today?**
- One server: if it fails, the chat is offline until it restarts.
- DuckDNS is free, without a guarantee. A real business would use its own domain.
- Vercel's free plan is for non-commercial use, so a real business needs a paid one.
- The warranty, return and delivery rules are examples, not a real company's rules. The owner can change them under **Catalogue**, **Answers**.

**What would you add next?**
WhatsApp, reminders to customers, monitoring with alerts, and an own domain.

## Words to know

| Word | Meaning |
|---|---|
| Frontend / backend | What the user sees / the logic and data behind it |
| API | The way the website talks to the backend |
| Container | A running Docker image |
| Repository, branch, merge | The project, a separate copy to work on, putting it into the main version |
| https | An encrypted connection |
| Region | The place of the data centre. Ours is Mumbai, close to the database and to Pakistan |
| Generative UI | The AI chooses what appears on the screen |
| Tool (AI) | A function that the AI may ask our code to run |
