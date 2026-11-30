# Agent Skills

Install individual skills or choose a plugin for a complete workflow.

## Skills

| Skill | What you can do |
| --- | --- |
| [Find the Root Cause](skills/find-the-root-cause/SKILL.md) | Test competing explanations for a recurring problem. |
| [Play Chess](skills/play-chess/SKILL.md) | Choose your next move and prepare for the likely reply. |
| [Culture Pulse](skills/culture-pulse/SKILL.md) | Investigate what a topic means in everyday life using public conversations, surveys and historical evidence. |
| [Direct an AI Film](skills/direct-an-ai-film/SKILL.md) | Plan coverage, write shot prompts and check continuity across generated clips. |
| [Find What Drives Decisions](skills/find-what-drives-decisions/SKILL.md) | Find the friction, timing or incentives that shape a choice. |
| [Build a Launch-Ready Business](skills/build-a-launch-ready-business/SKILL.md) | Turn a customer problem into research, a working app and launch materials. |
| [Clone Anyone](skills/clone-anyone/SKILL.md) | Create photo variations from an authorized reference image while preserving the subject’s likeness. |
| [Challenge Your Assumptions](skills/challenge-your-assumptions/SKILL.md) | Separate observations from inferences and test the assumptions behind a conclusion. |
| [Sharpen Your Talking Points](skills/sharpen-your-talking-points/SKILL.md) | Prepare evidence-backed answers for an interview, panel or speech. |
| [Train a model](skills/train-a-model/SKILL.md) | Prepare data, train and evaluate a model, and package the resulting weights. |
| [Create an AI Influencer](skills/create-an-ai-influencer/SKILL.md) | Design a fictional character, visual references and a 30-post story arc. |
| [Simulate Survey Responses](skills/simulate-survey-responses/SKILL.md) | Pilot survey questions with a synthetic panel and examine response patterns. |
| [LA Small Claims Assistant](skills/la-small-claims-assistant/SKILL.md) | Organize evidence and prepare a Los Angeles County small-claims case. |
| [Kalshi Weather Compounding](skills/kalshi-weather-compounding/SKILL.md) | Scan daily temperature contracts, track paper candidates and reconcile explicitly authorized live orders. |

## Plugins

| Plugin | What you can do |
| --- | --- |
| [Run a Research Study](plugins/research-workbench/README.md) | Coordinate seven specialist skills from question design through evidence review and publication prep. |
| [Spot Buying Signals](plugins/demand-agent/README.md) | Find and rank public conversations that show demand. Includes an MCP server, inbox and response drafts. |
| [Connect Your Notes](plugins/local-memory-map/README.md) | Explore a selected folder of Markdown notes as a searchable local map. |

## Install a skill

In Codex, paste a skill folder URL with the installer. For example:

```text
$skill-installer Install https://github.com/jdaily26/agent-skills/tree/main/skills/culture-pulse
```

Open a new session and try `$culture-pulse What does repairing your own clothes mean to people today?` Substitute any folder under `skills/` to install another skill.

## Install a plugin

Add this marketplace once, then install the plugin you want:

```bash
codex plugin marketplace add jdaily26/agent-skills
codex plugin add research-workbench@agent-skills
```

The other plugin identifiers are `demand-agent` and `local-memory-map`. For Spot Buying Signals, also follow its [server setup](plugins/demand-agent/README.md) to start the local MCP service.

## Play Chess

Use Play Chess for negotiations, partnership decisions, difficult conversations, or decisions with competing goals. It compares possible moves against your immediate objective and the position you want afterward. It recommends one action, anticipates the most likely response, gives you a reply, and explains what the move may teach others about working with you.

Paste this installation prompt into Codex.

```text
$skill-installer Install https://github.com/jdaily26/agent-skills/tree/main/skills/play-chess
```

**Example prompts**

- `$play-chess A partner wants exclusivity before committing resources. Help me choose my next move and write what I should say.`
- `$play-chess My team keeps accepting last-minute scope changes. What should I do on the next request, and how should I handle pushback?`

## Find the Root Cause

Use this skill to diagnose a recurring problem, improve a design, or challenge the premise of a plan. It looks for shared causes, borrows structural analogies from distant fields, and tests promising explanations against alternatives. When the insight changes the decision, it suggests a small experiment and identifies what evidence would support or weaken it.

Paste this installation prompt into Codex.

```text
$skill-installer Install https://github.com/jdaily26/agent-skills/tree/main/skills/find-the-root-cause
```

**Example prompts**

- `$find-the-root-cause New members finish onboarding but rarely return. Find a plausible shared cause and design a small test that could disprove it.`
- `$find-the-root-cause Help me simplify this approval process. Look for a pattern from another field that fits our constraints, then turn it into a reversible trial.`

Run each install prompt once. Invoke the installed skill on a subsequent turn. If the skill is missing from the skill picker, start a new Codex session.

## Add a skill

1. Create `skills/<name>/SKILL.md`. Use a lowercase, hyphenated folder name that matches the YAML `name` field. Add a `description` that explains when the skill applies.
2. Include the MIT license in the folder so it ships with standalone installs. Keep dependencies inside that folder where possible. Link to supporting `references/`, `scripts/`, or `assets/` from `SKILL.md`, and document any external requirements.
3. Review the entire folder for personal information, secrets, and machine-specific paths. Validate it with Codex's `$skill-creator` and try a representative prompt in a workspace that has only the public skill files.
4. Add a catalog entry, use cases, sample prompts, and an install prompt using the GitHub URL for the new folder.

## License

[MIT](LICENSE)
