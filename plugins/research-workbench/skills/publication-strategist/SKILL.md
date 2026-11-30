---
name: publication-strategist
description: "Prepare publication strategy and submission materials for a completed research draft."
---

# Publication Strategist

## Overview

Guide a completed research draft from final manuscript to public and academic visibility. Treat publication as a high-rigor packaging pipeline: format the work, verify reproducibility, choose the right venue, prepare submission materials, and execute only with explicit user approval.

Use this skill after the research pipeline has stabilized the claims. If there is no `research-qa-gatekeeper` STOP decision or equivalent evidence that the paper is ready, flag the risk and recommend returning to research QA before publication.

## Inputs

- Final draft or analysis package.
- Research QA decision, critique history, or claims-to-evidence matrix.
- Source files, figures, tables, data, code, references, and appendices.
- Desired audience: technical researchers, AI safety/alignment community, policy readers, builders, investors, or general public.
- Candidate venues, if any: arXiv, journal, conference workshop, Alignment Forum, LessWrong, personal site, SSRN, Zenodo, or institutional repository.
- Constraints: anonymity, deadline, licensing, authorship order, publication ethics, embargoes, or prior-publication concerns.

## Protocol

1. Standardize the manuscript.
   - Format the final draft into a clean academic structure: abstract, introduction, methodology, results, discussion, conclusion, and references.
   - Use LaTeX when the paper needs equations, formal notation, technical tables, or arXiv-style packaging.
   - Use clean Markdown when the intended venue is a forum, blog, or technical report.
   - Preserve the certified claim scope from QA. Do not strengthen conclusions to make the paper sound more publishable.

2. Verify academic integrity and reproducibility.
   - Check that methods are transparent enough for an informed reader to reproduce the study.
   - Confirm datasets, prompts, model versions, parameters, code, scoring rubrics, exclusion rules, and limitations are documented.
   - Ensure citations are consistent and traceable. Prefer peer-reviewed or primary sources when available.
   - Flag missing code/data availability statements, ethics notes, conflict disclosures, author contributions, acknowledgments, and limitations.

3. Prepare preprint submission.
   - Treat arXiv as the default preprint target for AI, ML, alignment-adjacent, and physics-style technical work when appropriate.
   - Draft submission metadata: title, abstract, author list, primary category, secondary categories, keywords, comments, report number if any, license recommendation, and source/package notes.
   - Verify current arXiv category and file-format requirements before live submission because repository rules can change.

4. Select publication venues.
   - Apply a gold-standard academic template before venue-specific optimization:
     - Clear original contribution.
     - Transparent methodology.
     - Reproducible evidence trail.
     - Consistent citation style.
     - Honest limitations.
     - Claims matched to evidence.
   - Choose venue based on audience and paper type:
     - arXiv: technical preprint, prior to journal/forum circulation.
     - Alignment Forum: technical or conceptual alignment work aimed at AI safety researchers.
     - LessWrong: conceptual, philosophical, epistemic, forecasting, or broader AI-society argument.
     - Journal or workshop: formal peer-review target with field-specific contribution.
     - Personal site: accessible version, narrative framing, and distribution hub.
   - Verify current venue requirements before submission execution. Use the available browser or source reader.

5. Draft submission documents.
   - Prepare manuscript package: `.tex` or Markdown source, PDF if needed, figures, tables, bibliography, class/style files, supplementary materials, code/data links, and appendices.
   - Draft a cover letter emphasizing the original contribution, why the venue is a fit, methodology transparency, and what the paper adds to the field.
   - Draft forum copy when targeting Alignment Forum, LessWrong, or a blog: title, subtitle, summary, technical caveat block, audience note, and canonical-link/preprint note.

6. Run the pipeline checklist.
   - Final proofread for technical accuracy, citations, figure/table numbering, terminology, mathematical notation, and claim discipline.
   - Confirm submission package completeness: manuscript, class/style files, figures, bibliography, supplementary materials, cover letter, metadata, and code/data links.
   - Confirm target venue and audience: technical, conceptual, public-facing, or hybrid.
   - Confirm submission receipt plan: capture confirmation page, submission ID, timestamp, version number, and follow-up tasks after submission.

7. Execute submission only after approval.
   - Before any live submission, show the final metadata, venue, files to attach, license, and exact action to be taken.
   - Ask for explicit approval if the user has not already clearly authorized submission.
   - After approval, submit through the chosen venue, attach all required documentation, and capture the receipt or confirmation.
   - If login, identity, authorship, payment, license, or rights questions appear, stop and ask before proceeding.

## Output Format

Return a publication packet:

```markdown
Publication Strategy Packet

1. Readiness Verdict
- Publication-ready:
- Main risks:
- Needs return to research QA:

2. Standardized Manuscript Plan
- Recommended format:
- Required sections:
- Figures/tables:
- Mathematical or technical notation:
- Citation style:

3. Reproducibility and Integrity Check
- Methods transparency:
- Data/code availability:
- Limitations:
- Ethics/conflicts:
- Missing materials:

4. Preprint Metadata
- Repository:
- Title:
- Abstract:
- Authors:
- Primary category:
- Secondary categories:
- Keywords:
- License recommendation:
- Comments:

5. Venue Strategy
- Primary venue:
- Secondary venue:
- Forum/public route:
- Audience fit:
- Requirement checks needed:

6. Cover Letter
[Draft cover letter.]

7. Submission Package Checklist
- Manuscript:
- PDF:
- Source/class/style files:
- Figures/tables:
- Bibliography:
- Supplementary materials:
- Code/data links:
- Cover letter:
- Metadata:

8. Execution Plan
- Exact next action:
- Approval needed before submission:
- Receipt to capture:
- Post-submission follow-up:
```

## Guardrails

- Do not submit, post, upload, email, or make public changes without explicit user approval.
- Do not disguise weak evidence as a strong contribution.
- Do not invent citations, categories, journal requirements, submission receipts, or acceptance odds.
- Do not ignore current venue requirements when executing a real submission.
- Do not treat arXiv as peer review; label it as preprint distribution.
- Do not over-optimize for academic tone if the best venue is a forum or public technical essay.
- Do not proceed if authorship, licensing, prior publication, human-subjects ethics, privacy, or data rights are unresolved.

## Handoff

If the manuscript is not publication-ready, route back to `research-qa-gatekeeper` or `research-analysis-packager` with the specific missing evidence or claim-discipline problem.

If the manuscript is ready but needs broader visibility after submission, prepare a follow-up distribution plan: personal site version, social thread, targeted researcher outreach, forum crosspost, and citation-ready summary.
