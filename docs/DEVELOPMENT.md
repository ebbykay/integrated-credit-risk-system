# Development roadmap and handoff

Updated: 2026-11-19.

## Completed

- Located the existing private project repository and reviewed its initial README and ignore file.
- Established repository-based development instructions, methodology requirements, decision log, and roadmap.

## Current implementation status

The repository is at the documentation foundation stage. No project models or application have been implemented or run in this repository. Existing project packages and proposal documents have not yet been imported or reconciled.

## Milestones

| Order | Work | Evidence needed before completion |
| --- | --- | --- |
| 1 | Reconcile existing assets | Inspect latest proposal, supervisor comments, and existing code package; document what is reused and any conflicts |
| 2 | Audit complete dataset | File checksum, schema, record counts, date coverage, status distribution, missingness, duplicate checks, and provenance |
| 3 | Define modelling cohort | Written label map, eligible records, outcome-maturity limitations, feature availability rules, and reproducible split manifest |
| 4 | Implement baseline pipeline | Reproducible preprocessing, Logistic Regression and Decision Tree, meaningful leakage and split checks |
| 5 | Compare ensemble models | Random Forest and XGBoost with consistent evaluation, probability calibration, and documented selection |
| 6 | Implement portfolio optimisation | Explicit objective, units, budget and risk constraints; feasibility checks and baseline comparison |
| 7 | Decide forecasting eligibility | Written historical-validity audit; forecasting evaluation only if audit passes |
| 8 | Build integrated prototype | Validated inputs, risk estimates, allocation outputs, explanations, and reproducible demo |
| 9 | Align academic outputs | Chapters, figures, results, references, and presentation consistent with actual experiments |

## Next concrete task

Inspect the existing integrated project package and latest proposal before writing a replacement pipeline. Then audit the full accepted_2007_to_2018Q4.csv.gz dataset using chunked processing where necessary.

## Existing assets to reconcile

- accepted_2007_to_2018Q4.csv.gz
- lendingclub_integrated_project_package.zip
- Ebenezer_Kwakye_Integrated_Credit_Risk_Proposal.docx
- Supervisor and optimisation lecturer feedback

These filenames are discovery pointers, not assertions that their contents have been inspected or incorporated.

## Session handoff template

For each implementation session record:
- What changed and the relevant commit.
- Commands/checks actually run and their outcomes.
- Dataset fingerprint and run identifier for experiments.
- Unresolved issues and next action.

## Validation for this foundation update

Reviewed the existing repository files and branch head before preparing the update. Documentation only; no model or application tests apply. Verify the committed file tree after publishing.
