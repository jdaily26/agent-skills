# Pipeline Execution Reference

Detailed requirements for each part of the Business Launch Agent pipeline. Every section specifies exact output formats, required fields, and what files to create.

---

## Part A: Market Research

### Execution Steps
1. Run 5-10 web searches covering: trending consumer pain points, emerging markets, underserved niches, recent spending behavior shifts, and platform/tool adoption trends
2. Use `web_fetch` on the most promising results to read full articles
3. Synthesize into the top 5 current concerns

### Output Format (use exactly)

For each of the 5 concerns:

```
[NUMBER])
Pain: [one sentence]
Who feels it: [specific demographic or role]
Why it matters now: [what changed recently, with citation]
What they pay for: [existing solutions + typical price ranges]
Sources: [publisher name, date, for each claim]
```

### File Output
Save to: `research/market-research.md`

### Citation Rules
- Every key claim must include publisher name and publication date
- Prefer sources from last 30-60 days
- If using older sources, explain why
- US market focus
- Do not invent sources. If you cannot find support, write "Could not verify"

---

## Part B: Business Options

### Execution Steps
1. Map each Part A pain point to possible business models
2. Filter for: automatable, shippable in <2 weeks, can charge $50+/month
3. Propose 3 options

### Required Fields Per Option

```
Option [N]: [Name]
Tied to Pain: [which Part A concern]
What you sell: [specific deliverable or service]
Who buys: [narrow customer definition]
Why they pay: [mechanism — what changes for them]
How you reach them: [specific channels + why those channels work]
Pricing: [exact numbers, e.g. "$97/mo starter, $297/mo pro"]
Monthly costs to run: [itemized, e.g. "Hosting $20, AI API ~$50, Stripe fees ~3%"]
Automation approach: [what gets automated, with what tools]
```

### Selection Reasoning (must address all 6)
1. Speed to launch — how fast can this be live?
2. Demand clarity — how obvious is it that people want this?
3. Pricing power — can you charge premium? Why?
4. Automation fit — what % of operations can AI handle?
5. Risk level — what's the downside?
6. Why it beats the other two — direct comparison

### File Output
Save to: `research/business-options.md`

---

## Part C: Final Business Spec

### All 7 Sections Required

**1) Problem Statement**
- One paragraph, plain language, no buzzwords
- Must make someone who has this problem nod their head

**2) Target Customer**
- Specific and narrow
- Good: "Shopify store owners doing $10K-50K/month who spend 5+ hours/week on customer emails"
- Bad: "small businesses" or "entrepreneurs"

**3) Why They Will Pay**
- The mechanism: what changes, what time/money saved, what risk reduced
- Not "because it's valuable" — the SPECIFIC value transfer

**4) What Is Uniquely Better**
- Concrete differentiators vs alternatives they use today
- "We do X in 10 minutes, they currently spend 3 hours" — that level of specificity

**5) Simple Business Model**
```
[Tier Name] — $[price]/mo
  - [Feature 1]
  - [Feature 2]
  - [Limit or scope]
```
Minimum 2 tiers, maximum 3.

**6) Unit Economics (show your math)**
```
Conversion rate: [X]% — because [reasoning]
Monthly churn: [X]% — because [reasoning]
CAC by channel:
  - [Channel 1]: ~$[X] — because [method + assumptions]
  - [Channel 2]: ~$[X] — because [method + assumptions]
LTV: $[X] — formula: (avg monthly revenue / churn rate)
$1K/month profit requires:
  - [X] customers at $[Y]/mo = $[Z] revenue
  - Minus $[W] costs = $1,000 profit
  - At [X]% conversion, need [N] qualified leads/month
```

**7) "This Could Fail If…" — Top 10 Failure Modes**
- Must be specific to THIS idea
- No generic entries like "competition exists" or "market changes"
- Each should name a concrete scenario and its trigger

### File Output
Save to: `research/business-spec.md`

---

## Part D: Naming and Verification

### Naming Process
1. Generate 5 names fitting the selected audience and positioning
2. For each: test that it's pronounceable, memorable, not already a major brand
3. Pick winner with reasoning

### Verification Checklist (execute each step)
For the winning name:

**Domain (.com preferred):**
- Search on a registrar (e.g., Namecheap, Google Domains)
- Record the URL you searched
- Note: available, taken, or premium pricing
- If .com taken, check: .co, .io, .app, .so

**Instagram:**
- Search `https://www.instagram.com/[handle]/`
- If 404 or "page not found" → likely available
- If profile exists → taken
- Record what you found

**X (Twitter):**
- Search `https://x.com/[handle]`
- Same logic as Instagram
- Record what you found

### If You Cannot Verify
Say so clearly. Then provide:
```
To verify [name].com:
1. Go to namecheap.com
2. Type "[name].com" in the search bar
3. Click Search
4. It will show available/taken and pricing

To verify @[handle] on Instagram:
1. Open instagram.com/[handle]
2. If you see "Sorry, this page isn't available" → handle is likely free
3. If you see a profile → it's taken
```

### File Output
Save to: `brand/naming.md`

---

## Part E: Brand System

### Deliverables to Create

**1) Mission Statement**
- One sentence. Short. Not cheesy. Not corporate.

**2) Brand Voice Rules**
```
DO:
- [specific instruction]
- [specific instruction]

DON'T:
- [specific instruction]
- [specific instruction]
```

**3) Visual System**
```
Colors:
  Primary: #[hex] — [name/description]
  Secondary: #[hex] — [name/description]
  Accent: #[hex] — [name/description]
  Background: #[hex]
  Text: #[hex]

Typography:
  Headlines: [Font name] — [weight] — [where to get it]
  Body: [Font name] — [weight] — [where to get it]

Spacing & Feel:
  [2-3 sentences on how the UI should feel — airy, dense, editorial, etc.]
```

**4) Logo Package**
(a) Write a text description of the logo concept
(b) Create an actual SVG file → save to `brand/logos/logo.svg`
(c) Write an image generation prompt with style constraints → save to `brand/logos/generation-prompt.txt`
(d) If canvas-design skill is available, use it to generate a visual logo → save to `brand/logos/`

### File Output
Save to: `brand/guidelines.md` + individual files as noted above

---

## Part G: Marketing and PR Plan

### Execution (not just planning)

**1) Platform Analysis**
- Use `web_search` for what's working NOW on each platform
- Explain why each platform fits buyer + product + funnel

**2) 30-Day Content Calendar**
Create a table or structured doc:
```
Day [N] — [Platform]
Format: [short video / carousel / thread / single image / newsletter]
Topic: [specific topic]
Copy: [ACTUAL draft of the post — not "write about X"]
CTA: [exact call to action]
Image needed: [yes/no, description if yes]
```

For at least the first 7 days, write FULL post drafts, not just topics. For days 8-30, detailed topics with copy direction are acceptable.

**3) PR Plan**
- 3 story angles
- Types of outlets to pitch + specific examples
- 2 COMPLETE email pitch templates (ready to paste and send)

**4) Distribution Wedge**
- A specific mechanism for getting attention without paid ads
- Must be actionable, not aspirational

### File Output
- Calendar: `marketing/content-calendar.md`
- Individual posts (first 7 days): `marketing/content/day-01.md` through `day-07.md`
- PR pitches: `marketing/pr-pitches.md`
- Generated images: `marketing/images/`

---

## Part H: Automation Workflows

### Format Per Workflow

```
WORKFLOW: [Name]
Purpose: [what it handles]
Trigger: [what starts it — e.g., "new email lead captured"]
Agent: [what AI does — e.g., "Claude via API generates personalized welcome email"]
Tool: [what platform/integration — e.g., "Zapier sends via Gmail"]
Output: [what the customer/system receives]
Metric: [what you measure — e.g., "open rate, reply rate"]
Human review: [when/if a human checks — e.g., "first 20 emails reviewed before full automation"]
```

### Required Workflows
1. Content creation (social posts, blog drafts)
2. Lead follow-up (new signup → nurture sequence)
3. Customer support (common questions → auto-response)
4. Fulfillment (what happens after payment)

### Guardrails (required for each)
- No fabricated claims or fake testimonials
- No platform rule violations (rate limits, spam policies)
- Approval queue for anything touching money or legal
- Logging: every automated action logged with timestamp
- Kill switch: how to pause automation if something goes wrong

### File Output
Save to: `automation/workflows.md`

---

## Part I: Execution Plan

### Days 1-14 Daily Checklist
```
Day [N]: [Focus]
Tasks:
  - [ ] [Specific task with concrete output]
  - [ ] [Specific task with concrete output]
Definition of done: [what must be true to check this day off]
```

### Weeks 3-8 Weekly Plan
```
Week [N]: [Theme]
Focus: [primary objective]
Deliverables: [what gets produced]
Target metrics: [specific numbers to hit]
```

### KPI Dashboard
```
Metric          | Target (Week 2) | Target (Week 4) | Target (Week 8)
Leads/day       | [X]             | [X]              | [X]
Conversion rate | [X]%            | [X]%             | [X]%
CAC             | $[X]            | $[X]             | $[X]
Monthly churn   | [X]%            | [X]%             | [X]%
MRR             | $[X]            | $[X]             | $[X]
```

### Decision Tree
```
IF [metric] [operator] [threshold] THEN [specific action]
```
At least 5 decision rules covering: low conversion, high CAC, high churn, low traffic, and low activation.

### File Output
Save to: `execution/launch-plan.md`

---

## Part J: Critique and Revision

### Three Lenses

**1) Investor Lens**
- TAM estimate with source
- Pricing power analysis
- Defensibility (what stops copycats)
- CAC vs LTV ratio
- Top 3 risks an investor would flag

**2) Customer Lens**
- Top 3 objections a prospect would raise
- Trust barriers (why they'd hesitate)
- Switching costs (what they'd leave behind)
- "I'd buy this if..." conditions

**3) Demographic Lens**
- How it resonates across age groups (25-35, 35-45, 45-55)
- Cultural sensitivity considerations
- Accessibility and inclusion notes
- Price sensitivity across income levels
- No stereotypes — focus on real constraints

### Revision
After the critique, produce a revised version of the business spec that addresses the top issues raised. Save as a separate file so both versions are available.

### File Output
- Critique: `execution/critique.md`
- Revised spec: `research/business-spec-revised.md`
