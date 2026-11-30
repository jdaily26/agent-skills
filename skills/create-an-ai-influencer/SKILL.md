---
name: create-an-ai-influencer
description: "Create a fictional social influencer's persona, reference assets, and authorized account setup."
---

# Create an AI Influencer

Build a complete AI influencer agent from scratch: persona, avatar image, reference docs, Gmail, and social media accounts — all in one pipeline.

## Output Location

All agents live in:
```
characters/{First Last}/
```

## Read First

Before generating any agent, always read:
1. `references/persona-generation-guide.md` — how to build deep, nuanced personas
2. `references/storyline-framework.md` — the 30-post episodic arc system
3. `templates/persona-template.md` — blank template for the persona bible

## Agent Folder Structure

```
characters/{First Last}/
├── reference/
│   ├── avatar.png                  ← generated profile photo
│   ├── avatar-animated.png         ← (if animated style chosen)
│   └── additional-refs/            ← future content reference images
├── docs/
│   ├── persona-bible.md            ← master identity document
│   ├── personality.md              ← deep personality profile
│   ├── writing-style.md            ← tone, vocab, caption patterns
│   ├── worldview.md                ← beliefs, values, hot takes
│   ├── visual-identity.md          ← clothing, aesthetic, color palette
│   └── accounts.md                 ← public handles and platform names
├── storyline/
│   ├── arc-overview.md             ← 30-post story arc summary
│   ├── episode-01.md               ← post 1: image/video concept + caption
│   ├── episode-02.md
│   ├── ...
│   └── episode-30.md
└── content/
    ├── posts/                      ← generated images/videos per episode
    └── drafts/                     ← caption drafts ready to post
```

## Pipeline (Execute in Order)

### Phase 0: Agent Concept

Ask the user (or decide if autonomous):

1. **Character type**: Realistic human OR animated character?
   - Realistic → natural lighting, casual profile photo, photorealistic image generation
   - Animated → stylized character (anime, 3D render, illustrated), more fluid for AI-generated content, can lean into surreal/AI aesthetic effects
2. **Genre / niche**: lifestyle, tech, fitness, fashion, music, comedy, commentary, etc.
3. **Vibe direction**: any mood, aesthetic, or personality seed the user wants

If the user says "surprise me" or "you pick", generate a unique concept autonomously using the persona generation guide.

### Phase 1: Identity Generation

Generate the full identity by reading `references/persona-generation-guide.md` and filling in `templates/persona-template.md`.

**Required identity fields:**
- First name + Last name (culturally coherent, not generic)
- Birthdate (specific date, determines exact age)
- Gender
- Location (city + neighborhood — specific enough to inform content)
- Occupation / cover story (what they "do" publicly)

**Deep persona fields (these make or break the agent):**
- Personality type (not just MBTI — actual behavioral patterns, contradictions, triggers)
- Clothing style (specific brands, silhouettes, colors, what they'd never wear and why)
- Worldview (political lean, philosophical anchors, what pisses them off, what gives them hope)
- Writing tone (sentence length patterns, vocabulary tier, emoji usage, punctuation habits, catchphrases)
- Age-appropriate nuance (a 22-year-old writes differently than a 34-year-old — capture WHY they think how they think based on formative experiences)
- Backstory seed (2-3 formative life events that explain their current worldview)
- Aesthetic identity (their Instagram grid vibe, color temperature, visual motifs)

Save all docs to the `docs/` folder.

### Phase 2: Avatar Generation

Generate the agent's profile photo using an available image generator.

**For realistic agents:**
```bash
# Use an available image generator that supports the intended visual style
# Prompt pattern: casual profile photo, natural lighting, specific ethnicity/features from persona,
# wearing clothing from visual-identity.md, shot on iPhone aesthetic
```

Prompt requirements:
- Natural lighting (golden hour, window light, or overcast outdoor)
- Casual but intentional pose (not stock-photo stiff)
- Clothing matches the visual identity doc exactly
- Environment hints at their location/lifestyle
- No watermarks, no AI artifacts, no uncanny valley hands

**For animated agents:**
- Specify art style explicitly (e.g., "Arcane-style," "Pixar-adjacent," "lo-fi anime," "comic book ink")
- Maintain consistent proportions for future content generation
- Design a recognizable silhouette (distinctive hair, accessory, color signature)

Save to: `reference/avatar.png` (or `avatar-animated.png`)
This image becomes the **canonical reference** for ALL future content generation for this agent.

### Phase 3: Gmail Account Setup

> **IMPORTANT**: This step requires manual user action. The account owner completes provider enrollment.

Generate all the information needed and present it as a clean checklist:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
GMAIL ACCOUNT SETUP — {Agent Name}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Suggested email:    {firstname}{lastname}{birthyear}@gmail.com
Alt email:          {firstname}.{lastname}.official@gmail.com
Alt email:          {nickname}{numbers}@gmail.com

Display name:       {First Last}
Provider enrollment: use accurate details required by the provider
Public character details: keep separate from account-holder information

Enter recovery details directly with the provider.

Profile photo:      reference/avatar.png (upload after creation)

Password strategy:  Use a password manager. Do NOT store in accounts.md.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**After user confirms Gmail is created**, record the email (NOT password) in `docs/accounts.md`.

### Phase 4: Social Media Account Setup

For each platform, generate the complete profile setup sheet. User creates accounts manually.

#### Twitter / X
```
Handle suggestion:  @{handle1}, @{handle2}, @{handle3}
Display name:       {First Last}
Bio:                {140 chars, in-character, matches writing-style.md}
Location:           {from persona}
Website:            {optional — link to their "thing"}
Profile photo:      reference/avatar.png
Header image:       {concept description for generation}
Email:              {their Gmail}
```

#### Instagram
```
Username suggestion: {handle1}, {handle2}, {handle3}
Display name:        {First Last}
Bio:                 {150 chars, in-character, with line breaks and emoji per writing-style.md}
Category:            {Creator / Personal Blog / etc.}
Profile photo:       reference/avatar.png
Email:               {their Gmail}
Highlight covers:    {concepts for 3-4 story highlight covers}
Grid aesthetic:       {from visual-identity.md}
```

#### TikTok
```
Username suggestion: {handle1}, {handle2}, {handle3}
Display name:        {First Last}
Bio:                 {80 chars, punchier than IG, matches writing-style.md}
Profile photo:       reference/avatar.png
Email:               {their Gmail}
Content format:      {talking head / aesthetic / POV / etc.}
```

Save all handles and platform details to `docs/accounts.md`.

### Phase 5: 30-Post Storyline Arc

Read `references/storyline-framework.md` before generating.

The storyline is a **30-episode narrative** told through social media posts. Each post = 1 mini episode.

**Arc structure:**
- Episodes 1-5: **Introduction** — who is this person? Establish aesthetic, location, vibe
- Episodes 6-12: **Rising tension** — something shifts (new relationship, career change, secret, move)
- Episodes 13-20: **Deepening** — layers reveal, audience gets invested, callbacks to earlier posts
- Episodes 21-27: **Climax arc** — the central tension peaks, major reveals or turning points
- Episodes 28-30: **New equilibrium** — resolution or cliffhanger that sets up Season 2

**Each episode file contains:**
```markdown
# Episode {N}: {Title}

## Visual Concept
Type: [photo / video / carousel]
Description: {detailed image or video prompt}
Setting: {location, lighting, mood}
Outfit: {specific clothing from visual-identity.md}
Reference: reference/avatar.png

## Caption
{The actual caption text, written in-character per writing-style.md}

## Platform Notes
- Instagram: {any IG-specific adjustments}
- Twitter: {condensed version or thread}
- TikTok: {video concept if applicable}

## Story Context
{What this episode reveals or advances in the arc — internal notes, not posted}
```

Save arc overview to `storyline/arc-overview.md` and each episode to `storyline/episode-{NN}.md`.

## Animated vs. Realistic: Decision Guide

| Factor | Realistic | Animated |
|--------|-----------|----------|
| Content flexibility | Harder — must maintain face consistency | Easier — style is the anchor, not exact features |
| Production speed | Slower (face matching, realism QA) | Faster (style guide is more forgiving) |
| Platform fit | Instagram, LinkedIn | TikTok, Twitter, YouTube |
| Longevity | Risk of uncanny valley fatigue | Ages better as AI art improves |

**Recommendation**: If the agent will post frequently and experiment with visual styles, go animated. Use realistic visuals when the brief calls for photography. Identify the character as fictional on public profiles.

## Content Generation (Post-Setup)

Once the agent exists, future content uses:
1. `reference/avatar.png` as the face/style anchor for ALL image generation
2. `docs/writing-style.md` for every caption
3. `docs/worldview.md` for opinions and hot takes
4. `storyline/episode-{NN}.md` for the next post in sequence

To generate a new post for an existing agent:
```
"Create episode {N} content for {Agent Name}"
```

This triggers:
1. Read the agent's docs from `characters/{Agent Name}/`
2. Read the episode file
3. Generate the image using avatar reference
4. Write the caption in-character
5. Save to `content/posts/` and `content/drafts/`

## Critical Rules

1. **Never reuse personas.** Every agent must be unique — no recycled backstories or aesthetics.
2. **Avatar is canonical.** Once generated, the reference photo is the ground truth. All future content must reference it.
3. **Writing style is law.** Every caption must pass a style check against `writing-style.md`. If it sounds generic, rewrite it.
4. **Age shapes everything.** A 21-year-old and a 35-year-old don't just talk differently — they reference different cultural moments, have different anxieties, use different slang. Capture this.
5. **Accounts.md never stores passwords.** Only emails, handles, and platform names.
6. **Each post is a story beat.** No filler posts. Every episode moves the narrative or reveals character. 30 posts = 30 reasons to follow.
