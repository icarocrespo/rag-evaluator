# Dataset authoring

The files in `examples/` are smoke fixtures only. Build research datasets in
separate versioned files such as:

```text
datasets/
  development/
  validation/
  test/
```

Split by source document or `sourceRef`, not by overlapping chunk, so near-duplicate
text does not cross dataset boundaries.

Each gold case should be reviewed by a domain expert and include:

1. the tenant and frozen query/context;
   mark whether the query is controlled, user-authored, or the exact Java
   context-builder query with `querySource`;
2. every relevant chunk or document with relevance from 1 to 3;
3. stable aliases that survive chunk-ID migrations;
4. valid and forbidden evidence/entity references;
5. required concepts, if deterministic concept coverage is meaningful;
6. whether the correct behavior is to abstain;
7. tags for scenario, language, tenant, difficulty, and evidence type.

Include hard negatives:

- same terms but irrelevant policy;
- obsolete or conflicting practice;
- another tenant's highly similar document;
- insufficient evidence;
- Portuguese/English variants;
- missing or malformed context.

For the finalized Java generator, include the production citation aliases
`knowledge:<SOURCE_TYPE>:<sourceRef>` and, for `POLICY` chunks,
`policy:<sourceRef>`. Do not label all `sourceRef` values as policies.

Never edit the frozen test set in response to a failed experiment. Add newly
discovered production failures to development first, then promote them through a
documented dataset-version change.
