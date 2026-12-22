# File eligibility

Use the [shared file query](../../library-review/references/eligibility.md) with **both downstream conditions** for every public target and supporting file. Require current inclusion and a completed library review on the same MD5. Stop if the contract, schema or referenced evidence is unavailable. Use the shared instructions for older scopes and precommit checks.

[Private duplicate review](duplicates.md) also requires `d.complete IS TRUE`. Its separate checks may admit restricted or excluded files for comparison only. A private match cannot qualify a holding for public discovery, even when it supplies missing pages or wins a copy comparison.

## Use the result

- Restrict inventory, historical imports, active index and evidence to eligible MD5s. Saved manifests and candidate keys cannot confer eligibility.
- Check every file used for membership, public copy recommendations, historical continuity or gap calculations. Verify the referenced library batch and matching file evidence before relying on a judgment. Public references may establish publication history but cannot qualify a holding.
- All three library outcomes (`confirmed`, `proposed_change`, `uncertain`) represent completed judgments. Surface unresolved issues and defer conclusions that depend on disputed inclusion, edition or identity. Missing judgments stay outside current coverage until library review catches up.
- Save the supporting library batch references in private evidence. Recheck the exact set of relied-on MD5s and their judgments [before committing](progress.md#bound-each-run-and-resume-safely). If a file becomes ineligible, preserve historical findings and reconsider only the affected links, copy choices and gaps.
