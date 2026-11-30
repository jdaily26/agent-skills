#!/usr/bin/env python3
import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict


AGE = {"18-29": 0.21, "30-44": 0.25, "45-64": 0.31, "65+": 0.23}
GENDER = {"Female": 0.505, "Male": 0.485, "Nonbinary/another identity": 0.01}
RACE = {
    "White, non-Hispanic": 0.575,
    "Hispanic/Latino": 0.20,
    "Black": 0.12,
    "Asian": 0.065,
    "Multiracial": 0.03,
    "Native/other": 0.01,
}
REGION = {"Northeast": 0.17, "Midwest": 0.21, "South": 0.38, "West": 0.24}
EDUCATION = {
    "Less than high school": 0.10,
    "High school/GED": 0.28,
    "Some college/associate": 0.26,
    "Bachelor's": 0.22,
    "Graduate/professional": 0.14,
}
INCOME = {
    "Under $35k": 0.22,
    "$35k-$74k": 0.30,
    "$75k-$124k": 0.25,
    "$125k-$199k": 0.15,
    "$200k+": 0.08,
}
URBANICITY = {"Urban": 0.31, "Suburban": 0.52, "Rural": 0.17}

FIRST_NAMES = [
    "Avery", "Jordan", "Marisol", "Darius", "Mei", "Elena", "Caleb", "Tanya", "Noah", "Priya",
    "Luis", "Grace", "Andre", "Mina", "Sam", "Nia", "Ethan", "Rosa", "Malik", "Claire",
    "Owen", "Imani", "Hannah", "Diego", "Lauren", "Victor", "Aisha", "Miles", "Sofia", "Grant",
    "Keiko", "Jasmine", "Ben", "Maya", "Isaac", "Camila", "Theo", "Renee", "Jonah", "Alana",
    "Marcus", "Leah", "Elliot", "Fatima", "Cole", "Naomi", "Xavier", "Tessa", "Nolan", "Iris",
]
LAST_NAMES = [
    "Reed", "Santos", "Brooks", "Patel", "Chen", "Garcia", "Johnson", "Nguyen", "Miller", "Rivera",
    "Walker", "Kim", "Carter", "Singh", "Moore", "Ali", "Bennett", "Lopez", "Morgan", "Davis",
]
OCCUPATIONS = [
    "retail supervisor", "software analyst", "registered nurse", "delivery driver", "public school teacher",
    "restaurant manager", "small business owner", "warehouse coordinator", "graphic designer", "retired bookkeeper",
    "college student", "home health aide", "construction estimator", "marketing contractor", "city employee",
    "parent working part-time", "sales associate", "operations manager", "freelance creator", "veteran services counselor",
]
VALUES = [
    "security", "independence", "fairness", "family stability", "personal freedom", "competence",
    "tradition", "curiosity", "community trust", "privacy", "status mobility", "spiritual meaning",
    "evidence", "loyalty", "self-reliance", "care for vulnerable people", "economic opportunity",
]
INFO_DIETS = [
    "local TV news, Facebook groups, and workplace conversations",
    "YouTube explainers, Reddit threads, and podcasts",
    "national newspapers, newsletters, and public radio",
    "TikTok, Instagram, and friend-group screenshots",
    "cable news, talk radio, and family text threads",
    "trade publications, LinkedIn, and expert blogs",
]


def quota_counts(weights, n):
    raw = {k: v * n for k, v in weights.items()}
    base = {k: int(math.floor(v)) for k, v in raw.items()}
    remainder = n - sum(base.values())
    order = sorted(raw, key=lambda k: raw[k] - base[k], reverse=True)
    for key in order[:remainder]:
        base[key] += 1
    return base


def expand_quota(weights, n, rng):
    counts = quota_counts(weights, n)
    values = []
    for key, count in counts.items():
        values.extend([key] * count)
    rng.shuffle(values)
    return values


def seed_for(topic, population):
    digest = hashlib.sha256(f"{topic}|{population}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def age_from_band(band, rng):
    ranges = {"18-29": (18, 29), "30-44": (30, 44), "45-64": (45, 64), "65+": (65, 84)}
    return rng.randint(*ranges[band])


def clamp(value, low=4, high=96):
    return max(low, min(high, int(round(value))))


def traits_for(demo, rng):
    age = demo["age"]
    education = demo["education"]
    income = demo["income"]
    urban = demo["urbanicity"]
    openness = 48 + rng.gauss(0, 16)
    conscientiousness = 52 + rng.gauss(0, 15)
    extraversion = 49 + rng.gauss(0, 17)
    agreeableness = 54 + rng.gauss(0, 14)
    neuroticism = 47 + rng.gauss(0, 16)
    if education in ["Bachelor's", "Graduate/professional"]:
        openness += 8
        conscientiousness += 3
    if income in ["Under $35k", "$35k-$74k"]:
        neuroticism += 5
    if age >= 55:
        conscientiousness += 8
        openness -= 3
    if urban == "Urban":
        openness += 5
    if urban == "Rural":
        openness -= 4
        conscientiousness += 3
    return {
        "openness": clamp(openness),
        "conscientiousness": clamp(conscientiousness),
        "extraversion": clamp(extraversion),
        "agreeableness": clamp(agreeableness),
        "neuroticism": clamp(neuroticism),
    }


def topic_lens(topic):
    t = topic.lower()
    if any(word in t for word in ["price", "buy", "product", "subscription", "app", "coach", "ai agent", "software"]):
        return "product adoption"
    if any(word in t for word in ["policy", "law", "ban", "regulation", "vote", "government"]):
        return "policy opinion"
    if any(word in t for word in ["trust", "risk", "privacy", "safety", "security"]):
        return "risk and trust"
    if any(word in t for word in ["message", "brand", "campaign", "ad", "content"]):
        return "messaging"
    return "attitudes and behavior"


def topic_phrase(topic):
    core = topic.strip().rstrip("?").strip()
    lower = core.lower()
    if lower.startswith("should "):
        return f"whether {core[7:]}"
    if lower.startswith("will "):
        return f"whether {core[5:]}"
    if lower.startswith("would "):
        return f"whether {core[6:]}"
    if lower.startswith("do "):
        return f"whether {core[3:]}"
    if lower.startswith("does "):
        return f"whether {core[5:]}"
    return core


def make_questions(topic):
    lens = topic_lens(topic)
    core = topic.strip().rstrip("?").strip()
    return [
        {
            "id": "q1_familiarity",
            "type": "single_choice",
            "text": f"Before today, how familiar were you with this issue: {core}?",
            "options": ["Not at all familiar", "Slightly familiar", "Moderately familiar", "Very familiar", "Extremely familiar"],
            "why": "Measures baseline awareness before asking evaluative questions.",
        },
        {
            "id": "q2_unaided_association",
            "type": "open_text",
            "text": f"What is the first concern or opportunity that comes to mind when you think about this issue: {core}?",
            "why": "Captures unaided salience before priming with answer choices.",
        },
        {
            "id": "q3_overall_position",
            "type": "single_choice",
            "text": f"Overall, which best describes your current view of this issue: {core}?",
            "options": ["Strongly negative", "Somewhat negative", "Mixed or unsure", "Somewhat positive", "Strongly positive"],
            "why": "Uses balanced, symmetric options instead of leading agree/disagree wording.",
        },
        {
            "id": "q4_personal_relevance",
            "type": "scale_1_5",
            "text": f"How personally relevant is this issue to your life in the next 12 months: {core}?",
            "anchors": ["Not relevant", "Extremely relevant"],
            "why": "Separates personal stake from abstract opinion.",
        },
        {
            "id": "q5_likelihood",
            "type": "scale_0_10",
            "text": f"How likely would you be to take a real-world action related to this issue if a good option were available: {core}?",
            "anchors": ["Not likely", "Extremely likely"],
            "why": f"Useful for {lens}; behavior intention is distinct from attitude.",
        },
        {
            "id": "q6_tradeoff",
            "type": "forced_choice",
            "text": f"If you had to choose, which tradeoff matters more for this issue: {core}?",
            "options": ["More convenience or upside", "More control and safeguards"],
            "why": "Forces a meaningful priority instead of letting everyone endorse both.",
        },
        {
            "id": "q7_trust",
            "type": "single_choice",
            "text": f"Who would you trust most for information about this issue: {core}?",
            "options": ["Independent experts", "Friends or family", "Government agencies", "Companies selling it", "Creators or influencers", "No one in particular"],
            "why": "Identifies messenger credibility.",
        },
        {
            "id": "q8_values_rank",
            "type": "ranking",
            "text": f"Rank the three values that should guide decisions about this issue: {core}.",
            "options": ["Freedom", "Safety", "Fairness", "Innovation", "Affordability", "Privacy"],
            "why": "Ranking reduces blanket endorsement of every positive value.",
        },
        {
            "id": "q9_change_condition",
            "type": "open_text",
            "text": f"What would most likely change your mind about this issue: {core}?",
            "why": "Surfaces persuasion barriers and evidence thresholds.",
        },
        {
            "id": "q10_final_answer",
            "type": "open_text",
            "text": f"In one or two sentences, what would you tell a friend who asked about this issue: {core}?",
            "why": "Captures social-language framing and likely word-of-mouth.",
        },
    ]


def personal_history(demo, occupation, rng):
    childhood = rng.choice([
        "grew up in a household where money was discussed carefully",
        "moved several times before adulthood and learned to adapt quickly",
        "was raised around practical, work-first expectations",
        "had one parent who pushed education as the safest route upward",
        "came from a tight family network where reputation mattered",
    ])
    adult = rng.choice([
        "has become more cautious after a costly mistake",
        "trusts things more when someone they know has tried them first",
        "is proud of being hard to sell to",
        "likes useful novelty but resents being made to feel behind",
        "tends to judge institutions by how they treat ordinary people",
    ])
    return f"At {demo['age']}, this {occupation} {childhood}. They live in a {demo['urbanicity'].lower()} setting in the {demo['region']} and {adult}."


def make_personas(topic, population, n):
    rng = random.Random(seed_for(topic, population))
    columns = {
        "age_band": expand_quota(AGE, n, rng),
        "gender": expand_quota(GENDER, n, rng),
        "race_ethnicity": expand_quota(RACE, n, rng),
        "region": expand_quota(REGION, n, rng),
        "education": expand_quota(EDUCATION, n, rng),
        "income": expand_quota(INCOME, n, rng),
        "urbanicity": expand_quota(URBANICITY, n, rng),
    }
    personas = []
    for i in range(n):
        demo = {key: values[i] for key, values in columns.items()}
        demo["age"] = age_from_band(demo["age_band"], rng)
        occupation = rng.choice(OCCUPATIONS)
        traits = traits_for(demo, rng)
        chosen_values = rng.sample(VALUES, 4)
        info = rng.choice(INFO_DIETS)
        name = f"{FIRST_NAMES[i % len(FIRST_NAMES)]} {LAST_NAMES[(i * 7 + rng.randint(0, 5)) % len(LAST_NAMES)]}"
        skepticism = clamp(55 + traits["neuroticism"] * 0.25 - traits["openness"] * 0.2 + rng.gauss(0, 12), 1, 99)
        agency = clamp(45 + traits["conscientiousness"] * 0.25 + traits["openness"] * 0.15 - traits["neuroticism"] * 0.1 + rng.gauss(0, 10), 1, 99)
        dossier = (
            f"{name} is a {demo['age']}-year-old {demo['race_ethnicity']} {demo['gender'].lower()} "
            f"with {demo['education'].lower()} education and household income in the {demo['income']} range. "
            f"They work as a {occupation}. Their default lens is shaped by {', '.join(chosen_values[:2])}, "
            f"while {chosen_values[2]} and {chosen_values[3]} usually decide close calls."
        )
        priors = (
            f"On '{topic}', they start with {'cautious interest' if skepticism < 55 else 'guarded skepticism'}; "
            f"they need {'proof from people like them' if info.startswith('local') or 'friends' in info else 'credible evidence and clear incentives'}."
        )
        personas.append({
            "id": f"P{i + 1:02d}",
            "name": name,
            "demographics": demo,
            "occupation": occupation,
            "dossier": dossier,
            "big_five": traits,
            "personal_history": personal_history(demo, occupation, rng),
            "core_values": chosen_values,
            "information_diet": info,
            "topic_priors": priors,
            "response_style": {
                "skepticism": skepticism,
                "agency_orientation": agency,
                "likely_bias": rng.choice(["status quo bias", "novelty seeking", "authority skepticism", "peer proof reliance", "cost sensitivity", "risk aversion"]),
            },
        })
    return personas


def choose_weighted(options, score, rng):
    idx = min(len(options) - 1, max(0, int(round(score * (len(options) - 1)))))
    if rng.random() < 0.18:
        idx = max(0, min(len(options) - 1, idx + rng.choice([-1, 1])))
    return options[idx]


def simulate_response(topic, persona, questions, rng):
    traits = persona["big_five"]
    style = persona["response_style"]
    demo = persona["demographics"]
    adoption = (
        0.42
        + (traits["openness"] - 50) / 160
        + (style["agency_orientation"] - 50) / 220
        - (style["skepticism"] - 50) / 180
    )
    if demo["income"] in ["$125k-$199k", "$200k+"]:
        adoption += 0.05
    if demo["education"] in ["Bachelor's", "Graduate/professional"]:
        adoption += 0.05
    if demo["age"] >= 65:
        adoption -= 0.07
    adoption = max(0.03, min(0.97, adoption + rng.gauss(0, 0.09)))
    answers = {}
    phrase = "this proposal"
    for q in questions:
        qid = q["id"]
        if qid == "q1_familiarity":
            answers[qid] = choose_weighted(q["options"], adoption, rng)
        elif qid == "q2_unaided_association":
            answers[qid] = rng.choice([
                f"I wonder who benefits from {phrase} and who gets stuck with the downside.",
                f"It sounds useful, but I would need to see it work for someone like me.",
                f"My first thought is whether this saves time or just creates another thing to manage.",
                f"I can see the upside, but I do not trust the people selling it to explain the risks.",
                f"If it makes life easier without taking away control, I would be open to it.",
            ])
        elif qid == "q3_overall_position":
            answers[qid] = choose_weighted(q["options"], adoption, rng)
        elif qid == "q4_personal_relevance":
            answers[qid] = max(1, min(5, int(round(1 + adoption * 4 + rng.gauss(0, 0.6)))))
        elif qid == "q5_likelihood":
            answers[qid] = max(0, min(10, int(round(adoption * 10 + rng.gauss(0, 1.2)))))
        elif qid == "q6_tradeoff":
            control = style["skepticism"] + traits["neuroticism"] + (10 if "privacy" in persona["core_values"] else 0)
            upside = traits["openness"] + style["agency_orientation"] + (10 if "economic opportunity" in persona["core_values"] else 0)
            answers[qid] = "More control and safeguards" if control >= upside else "More convenience or upside"
        elif qid == "q7_trust":
            if "authority skepticism" == style["likely_bias"]:
                answers[qid] = rng.choice(["Independent experts", "Friends or family", "No one in particular"])
            elif demo["education"] in ["Bachelor's", "Graduate/professional"]:
                answers[qid] = rng.choice(["Independent experts", "Government agencies", "No one in particular"])
            elif "TikTok" in persona["information_diet"]:
                answers[qid] = rng.choice(["Creators or influencers", "Friends or family", "Independent experts"])
            else:
                answers[qid] = rng.choice(["Friends or family", "Independent experts", "Local TV or community sources", "No one in particular"]).replace("Local TV or community sources", "Friends or family")
        elif qid == "q8_values_rank":
            ranked = []
            preference_map = {
                "personal freedom": "Freedom",
                "privacy": "Privacy",
                "fairness": "Fairness",
                "security": "Safety",
                "economic opportunity": "Affordability",
                "curiosity": "Innovation",
            }
            for value in persona["core_values"]:
                if value in preference_map and preference_map[value] not in ranked:
                    ranked.append(preference_map[value])
            for option in q["options"]:
                if option not in ranked:
                    ranked.append(option)
            answers[qid] = ranked[:3]
        elif qid == "q9_change_condition":
            answers[qid] = rng.choice([
                "A clear example from someone with my constraints, not a polished testimonial.",
                "Independent evidence that the benefits are real and the downside is limited.",
                "A trusted friend having a good experience with no hidden catch.",
                "Seeing the price, privacy rules, and failure policy up front.",
                "Probably nothing fast; I would need time and repeated proof.",
            ])
        elif qid == "q10_final_answer":
            if adoption >= 0.62:
                answers[qid] = f"I would tell them {phrase} is worth trying, as long as they keep control and do not ignore the fine print."
            elif adoption <= 0.38:
                answers[qid] = f"I would tell them to slow down on {phrase}; the pitch sounds cleaner than real life usually is."
            else:
                answers[qid] = f"I would say {phrase} could be useful, but I would not be the first one through the door."
    return {"persona_id": persona["id"], "answers": answers, "latent_adoption_score": round(adoption, 3)}


def aggregate(responses, questions):
    by_question = {}
    for q in questions:
        qid = q["id"]
        values = [r["answers"][qid] for r in responses if qid in r["answers"]]
        if q["type"] in ["single_choice", "forced_choice"]:
            by_question[qid] = {"type": q["type"], "counts": dict(Counter(values))}
        elif q["type"] in ["scale_1_5", "scale_0_10"]:
            nums = [v for v in values if isinstance(v, (int, float))]
            by_question[qid] = {
                "type": q["type"],
                "mean": round(sum(nums) / len(nums), 2) if nums else None,
                "distribution": dict(Counter(nums)),
            }
        elif q["type"] == "ranking":
            first = [v[0] for v in values if isinstance(v, list) and v]
            by_question[qid] = {"type": q["type"], "first_choice_counts": dict(Counter(first))}
        else:
            by_question[qid] = {"type": q["type"], "sample_quotes": values[:8]}
    return by_question


def quota_report(personas):
    fields = ["age_band", "gender", "race_ethnicity", "region", "education", "income", "urbanicity"]
    report = {}
    for field in fields:
        report[field] = dict(Counter(p["demographics"][field] for p in personas))
    return report


def build_study(topic, population="us-adults", n=50):
    if n < 5 or n > 200:
        raise ValueError("n must be between 5 and 200")
    personas = make_personas(topic, population, n)
    questions = make_questions(topic)
    rng = random.Random(seed_for(topic, population) + 7)
    responses = [simulate_response(topic, persona, questions, rng) for persona in personas]
    return {
        "study": {
            "topic": topic,
            "population": population,
            "panel_size": n,
            "lens": topic_lens(topic),
            "synthetic_warning": "Synthetic evidence, not human validation. Use for exploration, segmentation, and hypothesis generation.",
        },
        "methodology": {
            "panel_method": "Quota-balanced synthetic panel using approximate U.S.-adult demographic marginals unless another frame is supplied.",
            "survey_method": "Mixed instrument: awareness, unaided association, balanced attitude, personal relevance, behavioral likelihood, forced tradeoff, trust, value ranking, and open rationale.",
            "limits": [
                "Synthetic respondents can reproduce plausible aggregate patterns but may distort rare subgroup behavior.",
                "The default generator uses approximate quotas, not live microdata weighting.",
                "Do not use as sole evidence for medical, legal, employment, lending, safety, or major financial decisions.",
            ],
        },
        "quota_report": quota_report(personas),
        "survey_questions": questions,
        "personas": personas,
        "responses": responses,
        "aggregate": aggregate(responses, questions),
        "codex_prompts": {
            "persona_generation": "See references/prompting.md#persona-generation-prompt",
            "persona_response": "See references/prompting.md#persona-response-prompt",
        },
    }


def parse_input():
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--population", default="us-adults")
    parser.add_argument("--n", type=int, default=50)
    args = parser.parse_args()
    if not args.topic and not sys.stdin.isatty():
        payload = json.load(sys.stdin)
        args.topic = payload.get("topic")
        args.population = payload.get("population", args.population)
        args.n = int(payload.get("n", args.n))
    if not args.topic:
        parser.error("--topic is required")
    return args


def main():
    args = parse_input()
    study = build_study(args.topic, args.population, args.n)
    json.dump(study, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
