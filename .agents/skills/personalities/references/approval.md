# Discuss and apply selected changes

Group recommendations by person. Show the proposed public name, full biographical name, components, IDs and observed spellings, roles, representative titles, relevant collection links and distinct affected publication counts. Provide the exact credit list in private evidence. Explain what establishes each link, what conflicts and which occurrences remain unresolved. Keep bibliographic corrections separate from identity changes.

| Proposal | Show before approval |
| --- | --- |
| [Literary name](identity.md#literary-and-biographical-names) | Reader-facing name, internal biographical form, evidence connecting them, proposed searchable aliases and any competing identity |
| Expand or correct a name | Existing and proposed components, source of each expansion, preferred spelling and retained aliases |
| Merge | Named survivor, other entities, aliases, redirected credits and evidence excluding homonyms |
| Split or separate | Distinct people, supporting facts, which entity retains each credit, shared aliases and unresolved remainder |
| Resolve one occurrence | Publication, role, observed spelling, current association and proposed person |
| Correct a source discrepancy | Stored reading, verified document reading, precise page or section and smallest correction |

Review, saving progress, agreement with an analysis or approval of one operation grants no other edits. Require explicit selection of concrete changes outside the standing decisions. Record owner decisions in new private evidence linked to the prior batch. Preserve rejected alternatives so they do not recur.

## Standing isolated profile decision

During authorized editorial work, automatically confirm an existing isolated personal profile and its verified signed credits without asking again. Apply only when all of the following hold.

- The active unconfirmed profile matches the verified full given name and surname. Check [identity evidence](identity.md#confirm-a-signed-contribution), including fuller names, alternative spellings and competing profiles. Require independent source evidence of the work, signature and relevant role for each credit to confirm.
- Check every catalog use of the profile and all its spellings, including compact equivalents, normalization references, aliases, alias reviews, publisher roles and unlinked credits. All uses must be eligible and examined. Defer outside uses, an alternative target, conflicting names or roles, unresolved judgments, protected changes and pending proposals.
- Automatically confirm the supported signed work when every remaining occurrence has been independently [screened as incidental](relevance.md). Verify the recorded disposition and its evidence against the current file, credit and role. A staff title or a confirmed review outcome alone is insufficient. Exclude these occurrences from attribution and preserve their existing links, resolution and reviews. Record the excluded IDs and evidence references in the receipt and verify that none becomes exportable through the change.
- Confirm only the unchanged profile, existing verified full-name spellings and listed unconfirmed contributions that are unassigned or already point to it. Preserve raw names, roles and ordering. Never infer identity from normalization alone. This grant excludes creating, expanding, merging, splitting or redirecting profiles and reassigning credits from another person.

Follow the [application safeguards](#apply). Record each identity, spelling and credit judgment with its evidence and prior review reference. Verify the personal-credit export conditions and save a private receipt. Keep normalization checkpoints unchanged. Status, discussion and normalization alone remain outside the grant. Do not reopen completed decisions solely because this rule changed.

## Standing decision for independent creative credits

The owner authorizes automatic confirmation of an existing profile and individually verified creative credits even when other uses of the same name remain unresolved. Require independent evidence identifying the person, work and role on each selected eligible occurrence. A coherent run of signed newspaper articles may qualify while a same-name poetry collection remains unattributed. Defer any selected occurrence whose own attribution is ambiguous.

Check all dependencies and the [application safeguards](#apply). Preserve unresolved credits, existing tentative links, shared aliases, spelling judgments and normalization checkpoints. Do not confirm an alias under this rule. Verify that only the selected credits become visible and record the excluded uses privately. If confirming the profile would change another attribution or expose an unverified credit, defer the change. Never rely on ineligible holdings as evidence. This decision grants no authority to merge, split or redirect identities, expand initials, remove credits or override protections.

## Standing spelling decision

For this and subsequent review groups, the owner authorizes confirming an existing unambiguous full-name spelling for an existing verified person after checking every occurrence across collections. Require eligible holdings, independent signature and role evidence, one compatible person, no conflicting use and all application guards below. Defer shared names with ineligible, inaccessible or unresolved uses. Preserve raw names and credit links. Approval covers the spelling alone and grants no automatic credit reassignment, profile edit or merge. Status, discussion and normalization alone do not invoke this rule.

## Apply

1. Recheck [eligibility](eligibility.md), reviewed revisions, exact names and credit positions, owner decisions, pending proposals, [metadata protections](../../../../app/modules/library/guidance/metadata.md#persistence-and-protections) and [catalog constraints](../../../../docs/database-reference.md#implementing-administration-writes). Check all effects on aliases, roles including publisher, confirmed and unconfirmed credits, separations, normalization references and shared publications. Report wider impact separately. Defer global changes affecting ineligible holdings or unapproved facts. Prefer an explicitly approved occurrence-level assignment where possible.
2. Use the shared engine and guarded catalog writes. Keep research outside transactions. Acquire affected document operation locks in sorted order before the identity review lock (`pg_advisory_xact_lock(hashtext('catalog-identity-review'))`) and ordered row locks. Coordinate changed name and identity keys with the [normalizer locks](../../../../app/catalog/personality_normalization.sql). Revalidate all guards under lock. Roll back conflicts and bring changed facts back to review.
3. Apply only the approved group atomically. Preserve raw names, ordering, unrelated associations, human approvals and separations. Keep shared spellings available to multiple people. Never propagate an alias to all occurrences. Preserve structured components, derived identity keys and display consistency. Advance affected revisions and timestamps. Never use editorial decisions to rewrite normalization checkpoints, other review queues or file eligibility. Defer an operation whose protections or side effects cannot be verified.
4. Read back affected identities, spelling links, contextual resolutions and generated publication metadata. Check unaffected roles and unresolved credits. Save a private receipt with approval reference, affected IDs, before and after revisions and verification. Reconcile uncertain commits before retrying. Resolve only selected recommendations and never replay an applied change.

For literary names, check the [site export](../../../../app/modules/library/guidance/site-export.md) separately. Verify that the confirmed credit displays the literary name and the entity's name and confirmed aliases cover both forms. Report any missing link, unconfirmed alias or pending site rebuild. Private notes alone cannot supply public search.

## Redundant credits

Pair each proposed removal with the credit to retain on the same publication. Cite the source that establishes the duty and check for a separately signed contribution. One person can have several legitimate roles. Flag publications that would lose their last author. Require explicit approval of the pairs and recheck eligibility before applying them.

Deleting a credit also deletes its [current review](../../../../docs/database-reference.md#primary-tables-and-fields). Before deletion, preserve the full credit, group, review row, evidence batch and retained credit in the private application record. Remove only the approved occurrence and its group if empty. Verify the surviving credits, order and generated metadata. Reconcile the active judgment index with PostgreSQL and keep the original evidence and frozen targets intact.
