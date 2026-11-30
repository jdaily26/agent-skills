# Web App Build Specification

This is NOT a planning doc. This is an execution spec. You are BUILDING the web app, not describing it.

---

## Pre-Build Checklist

Before writing any code:
3. Have the brand system from Part E ready (colors, fonts, spacing, voice)
4. Have the business spec from Part C ready (pricing tiers, features, target customer)
5. Have the business name from Part D ready

## Default Stack

```
Framework:    Next.js 14+ (App Router)
Styling:      Tailwind CSS
Payments:     Stripe Checkout
Database:     SQLite (dev) / Supabase or simple JSON file (MVP)
Deployment:   Vercel
Analytics:    Plausible script tag or simple custom event logging
```

Deviate only if the business specifically requires something different. Document why.

## Required Pages and Components

### Landing Page (`/`)
- Hero section with compelling headline + subheadline (real copy, not placeholder)
- Social proof section (even if initially with placeholder testimonials marked as "[placeholder]")
- Feature/benefit section (3-4 key benefits with icons or illustrations)
- How it works section (3 steps)
- Pricing section (linked from nav)
- FAQ section (at least 6 real questions)
- Email capture / waitlist form
- Footer with legal links

### Pricing Page or Section
- Tier cards matching Part C business model
- Each card: tier name, price, feature list, CTA button
- Most popular tier highlighted
- CTA leads to Stripe checkout or waitlist

### Success Page (`/success`)
- Post-payment confirmation
- Next steps for the customer
- Support contact info

### Cancel Page (`/cancel`)
- Friendly message
- Link back to pricing
- Optional: "talk to us" CTA

### Privacy Policy (`/privacy`)
- Starter template covering: data collection, cookies, third parties, contact info
- Clearly marked: "This is a template. Consult a lawyer before launch."

### Terms of Service (`/terms`)
- Starter template covering: service description, payment terms, liability limits, termination
- Same disclaimer as privacy policy

### API Routes / Server Functions
- `POST /api/leads` — captures email + metadata, stores in DB/file, returns success
- `POST /api/checkout` — creates Stripe checkout session, redirects to Stripe
- `POST /api/webhook` — handles Stripe webhook events (payment_intent.succeeded, etc.)

## Code Quality Requirements

### Every file must:
- Have real, working code (no stubs, no TODOs)
- Import only from files that exist in the project
- Use the brand system colors/fonts from Part E
- Include basic error handling

### Forms must:
- Validate inputs (email format, required fields)
- Include anti-spam (honeypot field at minimum)
- Show loading state during submission
- Show success/error feedback
- Handle duplicate submissions gracefully

### The codebase must include:
- `package.json` with all dependencies listed
- `tailwind.config.js` (or equivalent) with brand colors/fonts configured
- `.env.example` documenting EVERY environment variable
- `next.config.js` (or equivalent) if needed
- `.gitignore`
- `README.md` with complete setup instructions

## Environment Variables

Document in `.env.example`:
```bash
# Stripe
STRIPE_SECRET_KEY=sk_test_xxx          # Get from: dashboard.stripe.com/apikeys
STRIPE_PUBLISHABLE_KEY=pk_test_xxx     # Get from: dashboard.stripe.com/apikeys
STRIPE_WEBHOOK_SECRET=whsec_xxx        # Get from: Stripe webhook settings (after creating endpoint)

# Product IDs (create in Stripe dashboard → Products)
STRIPE_PRICE_STARTER=price_xxx         # Starter tier price ID
STRIPE_PRICE_PRO=price_xxx             # Pro tier price ID

# Site
NEXT_PUBLIC_SITE_URL=http://localhost:3000  # Change to production URL when deploying

# Database (if using Supabase)
SUPABASE_URL=https://xxx.supabase.co   # Get from: Supabase project settings
SUPABASE_ANON_KEY=xxx                  # Get from: Supabase project settings → API

# Analytics (if using Plausible)
NEXT_PUBLIC_PLAUSIBLE_DOMAIN=yourdomain.com
```

## README.md Structure

```markdown
# [Business Name]

[One sentence description]

## Quick Start (macOS)

### Prerequisites
- Node.js 18+ (`brew install node` or download from nodejs.org)
- A Stripe account (free: stripe.com)

### 1. Install dependencies
npm install

### 2. Set up environment
cp .env.example .env.local
# Then edit .env.local with your values (see below)

### 3. Run locally
npm run dev
# Open http://localhost:3000

## Setting Up Stripe

1. Go to dashboard.stripe.com and create a free account
2. Go to Products → Add Product
   - Create "[Tier Name]" with price $XX/month (recurring)
   - Copy the Price ID (starts with "price_")
   - Repeat for each tier
3. Go to Developers → API Keys
   - Copy Publishable key → STRIPE_PUBLISHABLE_KEY
   - Copy Secret key → STRIPE_SECRET_KEY
4. For webhooks (optional for MVP):
   - Go to Developers → Webhooks → Add endpoint
   - URL: https://yourdomain.com/api/webhook
   - Events: checkout.session.completed
   - Copy Signing secret → STRIPE_WEBHOOK_SECRET

## Deploying to Vercel

1. Push code to a GitHub repo
2. Go to vercel.com → Import Project → Select your repo
3. Add all environment variables from .env.example
4. Click Deploy
5. After deploy, update NEXT_PUBLIC_SITE_URL to your Vercel URL

## Connecting Your Domain

1. In Vercel dashboard → Settings → Domains
2. Add your domain (e.g., yourbrand.com)
3. Vercel will show DNS records to add
4. Go to your registrar (e.g., Namecheap) → DNS settings
5. Add the records Vercel shows
6. Wait 5-30 minutes for propagation
7. Vercel will auto-provision SSL

## Smoke Test Checklist

- [ ] Landing page loads at localhost:3000
- [ ] All sections render (hero, features, pricing, FAQ)
- [ ] Email form submits and shows success message
- [ ] Lead data appears in database/file
- [ ] Clicking a pricing CTA opens Stripe checkout (in test mode)
- [ ] After test payment, success page loads
- [ ] Canceling payment shows cancel page
- [ ] Privacy and Terms pages load
- [ ] Site looks good on mobile (use browser dev tools)
- [ ] No console errors in browser
```

## Build Order

When actually building the webapp, follow this sequence:
1. Initialize project (`npx create-next-app`)
2. Configure Tailwind with brand system colors/fonts
3. Build layout (nav + footer)
4. Build landing page sections top to bottom
5. Build email capture API + form
6. Build Stripe checkout API + pricing CTAs
7. Build success/cancel pages
8. Build legal pages
9. Add analytics snippet
10. Write README
11. Create .env.example
12. Run verification passes

## Verification Checklist (use during self-correction)

After building, check every item:
- [ ] `npm install` runs without errors
- [ ] `npm run dev` starts without errors
- [ ] Every page route loads
- [ ] No broken imports
- [ ] No hardcoded API keys (all in .env)
- [ ] Brand colors match Part E hex codes
- [ ] Copy matches business spec and brand voice
- [ ] Mobile layout doesn't break
- [ ] All CTAs have href or onClick handlers
- [ ] Form submissions work
- [ ] .env.example has every variable documented
- [ ] README has every setup step
