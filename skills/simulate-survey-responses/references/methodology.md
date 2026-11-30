# Synthetic Study Simulator Methodology

## Positioning

Synthetic-persona studies are useful for exploratory research: generating hypotheses, anticipating objections, pressure-testing survey wording, and comparing plausible segment patterns. They are not a replacement for real human subjects when decisions are high stakes, legally regulated, clinically meaningful, safety-related, or expensive enough that false confidence would hurt.

## Representativeness

Use quota balancing to match visible demographic marginals. For the default U.S.-adult preset, use approximate public benchmarks from Census-style sources:

- Age: adults only, split across 18-29, 30-44, 45-64, 65+.
- Gender: approximately even female/male, with a small nonbinary/another-identity share.
- Race/ethnicity: non-Hispanic White, Hispanic/Latino, Black, Asian, multiracial, Native/other.
- Region: Northeast, Midwest, South, West.
- Education: less than high school, high school/GED, some college/associate, bachelor's, graduate/professional.
- Income: low, lower-middle, middle, upper-middle, high.
- Urbanicity: urban, suburban, rural.

For niche populations, do not pretend U.S.-adult quotas apply. Ask for or infer the relevant population frame and mark assumptions.

## Survey Design Defaults

Use question types based on the study goal:

- Awareness or market maps: familiarity, unaided association, source trust, category usage.
- Product demand: current behavior, pain intensity, willingness to try, price sensitivity, switching conditions, objections.
- Policy or values: support/opposition, perceived tradeoffs, affected groups, trust in institutions, moral priority ranking.
- Messaging: interpretation, credibility, emotional reaction, share likelihood, most/least persuasive phrasing.
- Risk perception: likelihood, severity, controllability, personal relevance, acceptable safeguards.

Good items are short, neutral, single-construct, mutually exclusive, collectively exhaustive, and easy to answer. Avoid double-barreled items, agree/disagree batteries when a construct can be asked directly, loaded labels, and response options that imply the desired answer.

## Response Simulation

Persona-conditioned responses should combine:

- Demographics and life stage.
- Big Five traits and response style.
- Values and identity commitments.
- Topic-specific priors.
- Information environment.
- Economic incentives and perceived personal stakes.

Do not force coherence. Real respondents contradict themselves, satisfice, exaggerate, defer to group identity, misremember, and answer based on whichever consideration is salient in the moment.

## Reporting Caveats

Always include:

- Synthetic dataset label.
- Panel size and quota variables.
- Population frame.
- Source/assumption notes.
- Warning that subgroup fidelity is weakest for rare or underrepresented groups.
- Recommendation for human validation before high-stakes decisions.
