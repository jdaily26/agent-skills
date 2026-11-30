#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path



COMMON_PREFIX = (
    "Use the provided reference image for identity only. Keep the face, age range, hairline, "
    "and overall facial structure consistent with the source photo. Do not age the person up "
    "or down. Preserve the same person, not a lookalike."
)

COMMON_SUFFIX = (
    "Real photograph, not rendered. Candid imperfect composition. Natural skin texture with visible pores "
    "and subtle imperfections. Realistic fabric wrinkles. Believable lighting falloff. No beauty retouch. "
    "No plastic skin. No perfect symmetry. No AI gloss."
)

NATURAL_DIVERSE_SCENES = [
    "Create a realistic natural-light photo of {subject} standing on an apartment balcony at sunrise, plain white t-shirt and faded jeans, one hand on the railing and one in a pocket.",
    "Create a realistic late-morning kitchen photo of {subject} in window light, denim shirt over a gray tee, one hand flat on the counter beside a mug.",
    "Create a realistic open-shade porch-step photo of {subject}, striped tee and jeans, elbows resting naturally on knees.",
    "Create a realistic quiet-sidewalk photo at golden hour of {subject} walking toward the camera, black henley and khaki pants, one hand in a pocket.",
    "Create a realistic overcast diner-booth photo of {subject} by a window, plaid shirt over a white tee, one hand near a mug.",
    "Create a realistic tree-shade park-bench photo of {subject}, blue hoodie and jeans, one hand flat on the bench slat.",
    "Create a realistic late-afternoon lakeside railing photo of {subject}, pale tee and jeans, one hand resting on the rail.",
    "Create a realistic couch-by-window photo of {subject} in side light, charcoal sleeveless tee and worn jeans, one arm draped over the couch back.",
    "Create a realistic school-courtyard bench photo of {subject} in soft daylight, navy sweatshirt and jeans, backpack nearby.",
    "Create a realistic parked-car front-passenger-seat photo of {subject} in soft afternoon daylight, simple black tee and jeans, one hand on the thigh.",
    "Create a realistic backyard fence photo of {subject} at warm sunset, green flannel over a white tee and jeans, one shoulder against the fence.",
    "Create a realistic laundromat-by-window photo of {subject}, gray hoodie over a white tee and dark jeans, one hand resting flat on a machine top.",
    "Create a realistic rooftop sunset photo of {subject} leaning on a low wall, faded flannel over a white tee and dark jeans.",
    "Create a realistic blue-hour front-porch photo of {subject} seated on the steps, hoodie and jeans, elbows on knees.",
    "Create a realistic rainy-day diner-window photo of {subject}, denim jacket over a tee, reflective mood, soft gray daylight.",
    "Create a realistic garage-shade stool photo of {subject}, white tee and jeans, bicycle wheel nearby, one hand resting on a thigh.",
    "Create a realistic overcast patio-cafe photo of {subject}, knit polo and dark trousers, one elbow loose on the table near a water glass.",
    "Create a realistic playground low-wall photo of {subject} in late-afternoon light, green tee and shorts, one hand beside the body on the wall.",
    "Create a realistic early-evening convenience-store parking-lot photo of {subject}, flannel overshirt over a white tee and jeans, leaning against a cart handle.",
    "Create a realistic sunrise bedroom-window photo of {subject}, tee and pajama pants, seated on the edge of an unmade bed with soft curtain light across the face.",
    "Create a realistic stadium-twilight photo of {subject}, navy tee and jeans, mixed cool sky light and warm field-light spill.",
    "Create a realistic overcast bus-stop bench photo of {subject}, gray hoodie and jeans, one hand on the bench back.",
    "Create a realistic dusk kitchen-window photo of {subject}, white tee and shorts, warm sunset spill across one side of the face.",
    "Create a realistic late-afternoon brick-wall photo of {subject}, ringer tee and jeans, one shoulder leaning on the wall.",
]

EVENING_CAMERA_SCENES = [
    "Create a realistic evening driveway photo of {subject} just after sunset, red tee and jeans, cheap early-2000s digital camera quality with mild flash falloff and darker background.",
    "Create a realistic blue-hour porch-step photo of {subject}, gray hoodie and jeans, disposable-camera snapshot quality with harsh direct flash and deep shadows.",
    "Create a realistic low-light diner photo of {subject} after dark, plaid overshirt over a white tee, old point-and-shoot digital camera quality with noisy shadows and minor autofocus softness.",
    "Create a realistic evening bike-rack photo of {subject}, navy tee and denim jacket, iPhone low-light quality with slight motion softness and uneven streetlamp spill.",
    "Create a realistic sunset carnival-edge photo of {subject}, faded polo and jeans, miniDV camcorder still-frame quality with softer detail and slight motion blur.",
    "Create a realistic late-evening backyard photo of {subject} under a porch bulb, flannel over a white tee and jeans, scanned 35mm print quality with fine grain and warm cast.",
    "Create a realistic twilight hood-of-car photo of {subject}, black tee and shorts, cheap compact-camera quality with underexposed corners and luminance noise.",
    "Create a realistic evening convenience-store parking-lot photo of {subject}, gray hoodie over a red tee and jeans, low-end phone camera quality with compression artifacts and imperfect dynamic range.",
    "Create a realistic night porch-rail photo of {subject}, white tee and denim jacket, Polaroid-style instant-photo quality with flash, soft focus, and print imperfections.",
    "Create a realistic late-evening kitchen photo of {subject}, tee and pajama pants, older smartphone low-light quality with grainy shadows and slight handheld blur.",
    "Create a realistic blue-hour rooftop photo of {subject}, flannel over a tank and dark jeans, cheap digital-camera quality with visible noise and minor highlight clipping from city lights.",
    "Create a realistic evening parked-car photo of {subject}, hoodie and jeans, low-light phone-camera quality with windshield reflections, muddy shadows, and imperfect white balance.",
]


def build_prompts(subject: str, constraints: str, bank: str, count: int) -> list[str]:
    scenes = NATURAL_DIVERSE_SCENES if bank == "natural-diverse" else EVENING_CAMERA_SCENES
    if count > len(scenes):
        raise ValueError(f"Requested {count} images, but bank '{bank}' only has {len(scenes)} prompts.")

    prompts = []
    for scene in scenes[:count]:
        body = scene.format(subject=subject)
        extra = f" {constraints.strip()}" if constraints.strip() else ""
        prompts.append(f"{COMMON_PREFIX} {body}{extra} {COMMON_SUFFIX}")
    return prompts


def main():
    parser = argparse.ArgumentParser(description="Prepare numbered reference-image edits.")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--subject", default="the same person")
    parser.add_argument("--constraints", default="")
    parser.add_argument("--bank", choices=("natural-diverse", "evening-camera"), default="natural-diverse")
    parser.add_argument("--count", type=int)
    args = parser.parse_args()
    if not args.reference.is_file():
        parser.error("Supply an existing reference image.")
    count = args.count if args.count is not None else min(20, len(EVENING_CAMERA_SCENES) if args.bank == "evening-camera" else len(NATURAL_DIVERSE_SCENES))
    if count < 1:
        parser.error("Choose a positive count.")
    prompts = build_prompts(args.subject, args.constraints, args.bank, count)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "manifest.json").open("x") as f:
        json.dump({"bank": args.bank, "reference": args.reference.name, "outputs": [
            {"file": f"edit-{i:02}.png", "prompt": prompt, "status": "planned"}
            for i, prompt in enumerate(prompts, 1)]}, f, indent=2)

if __name__ == "__main__":
    main()
