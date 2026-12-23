# Design the reader vocabulary

Use the [file gate](eligibility.md) and [finite inventory](progress.md). Group eligible publications by DDC, English path and ID, including unclassified works. Count distinct publications and collections. Compare breadth outside the largest series so thousands of issues do not crowd out smaller subjects. Sample metadata from common, rare and conflicting branches and unclassified works. Apply the [same inspection and reporting rules](investigation.md) to each sample. Track finished branches and samples in the design manifest for resumption.

For each proposed destination give its short English path, scope, exclusions, appropriate DDC, existing ID if reusable, examples, overlap with alternatives and affected counts. Identify aliases, redundant levels and gaps. Prefer two or three useful levels. Keep a narrower path when readers gain a real choice. Do not copy every Dewey level into navigation. Check DDC separately against trustworthy bibliographic evidence. Flag doubtful codes for resolution.

Save a compact starter proposal in private evidence. Ask the owner to select paths. Once approved in the catalog, use them for systematic review. During review consolidate proposed additions by DDC and normalized path in private findings. Explain what readers miss under the closest approved branch. Keep a gap proposal terminal for its publication.

## Apply selected changes

Follow [administration writes](../../../../docs/database-reference.md#implementing-administration-writes) and [verification](../../../../docs/document-normalization.md#save-and-verify). Review alone authorizes only checkpoints and private evidence.

For category work, check the owner's current instructions and any private `artifacts_root/durable/library/categories/standing-approval.json`. Honor the scope and limits of the owner's grant, including later changes or revocation. Without applicable standing approval, obtain explicit approval for each proposed change. Keep status and discussion read-only.

When the owner delegates high-confidence decisions, record the supporting evidence, exact publication IDs, English path and verified DDC before applying. Document which actions the approval covers in the receipt. Leave ambiguous cases pending and respect deferrals across sessions. Category approval never extends to metadata corrections, publisher decisions, collection edits or file inclusion.

1. Distinguish approval of a vocabulary entry from approval of specific publication assignments. Show wider effects on other publications, descendants, exported URLs and translations before any shared change. Defer impacts beyond the approved scope. Never silently rename, move, merge or delete shared nodes.
2. Recheck the selected evidence, eligibility, protections, admin validation, pending proposals, revisions and current references. Acquire the catalog taxonomy advisory lock (`catalog-taxonomy:<schema>`) first, then ordered document operation locks and affected row locks. Repeat checks under lock. Abort on conflicts.
3. For vocabulary approval reuse the exact matching DDC and English path. Use 3 digits with optional decimal digits after a dot, at most 32 characters, and 2–8 nonblank English labels of at most 180 characters each. Check case and spacing variants. Preserve existing translations. Create only explicitly approved missing nodes with the same DDC throughout. Reuse classification IDs, setting approved entries to `status='approved'`. Record the actual origin on creation. Advance revisions and timestamps on changes.
4. For approved assignments require a current approved classification and the exact selected publication IDs. Change only `catalog_publications.classification_id` and owning revision/timestamp. Preserve other metadata, file decisions and review checkpoints. Validate resulting metadata for affected files. Never apply by old path alone or bulk-copy to unseen members.
5. Read back affected facts and dependencies. Save a private application receipt against the selected recommendations. Reconcile already-applied values before retrying. Keep all other recommendations pending.
