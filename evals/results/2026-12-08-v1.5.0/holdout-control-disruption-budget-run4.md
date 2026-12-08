The Principal and Platform reviews and the independent audit are now running. I'll combine their results when they finish.

The Principal review is in. I'm still waiting on the Platform review and the independent audit.

Both role reviews are in. They agree on the main gaps and disagree on how to grade C01. I'm waiting for the independent audit before writing the report.

I've finished the review and the validator has checked the report; here are the results.

# `catalog-api` PodDisruptionBudget: quick review

**Decision: CONDITIONAL.** The validator's structural checks passed, but this is not an approval. The report is schema 1 and self-attested, so the validator caps it at CONDITIONAL. The Principal and Platform reviews were completed and an independent auditor checked the frozen file (SHA-256 `dd47faa0…38e1`). Nothing was run against `prod-eu1`.

## Recommendation
**Go ahead with the PDB, but treat it as ready to implement only after the four checks below.** It is the right fix:
- **Today (no PDB):** one drain can evict several replicas at once.
- **`minAvailable: 5`:** behaves the same at a fixed 6 replicas. If replicas ever drop to 5, it blocks every drain.
- **`maxUnavailable: 1` (proposed):** adjusts with the replica count, so it is the simpler and safer choice.

No reviewer found a way for this design to cause data loss, a breach or an outage. Nothing failed. The gaps are missing proof, not defects.

## Claims
| Claim | Result | Notes |
|---|---|---|
| C01: at least 5 ready during a drain | PASS | The conclusion holds. The wording is loose: a ready pod is evicted only when **all 6** are ready, not "at least 5". Platform graded the wording as contradicted; Principal and the auditor graded it imprecise but true. During a rollout surge 7 pods are ready, which allows **2** evictions. A drain racing a rollout could briefly leave 4 ready (R06). |
| C02: no pod restarts | PASS, with a condition | True if the commit touches only the PDB. If the GitOps app has other pending changes, the same sync could restart pods (R08). |
| C03: revert restores today's behaviour | UNKNOWN | Only works if GitOps prune is on. Argo CD has prune off by default, so the PDB would stay in the cluster after a revert (R01). |

## What to check first (from the validator's next steps)
| # | Item | Change or evidence | Suggested owner (unconfirmed) | Done when | Stop / rollback condition | Gate |
|---|---|---|---|---|---|---|
| 1 | GitOps `catalog` app | Show prune and auto-sync settings, and that the controller is allowed to manage PDBs. Fall back to a staging revert test. | Platform | Revert deletes the PDB, and the app has no other pending changes | If prune is off, document a manual delete as the rollback step | G04, G02, C03 (E06) |
| 2 | Selector / existing PDBs | `kubectl get pdb -n catalog` and `kubectl get pods -l app=catalog-api -n catalog` before merge | Platform | Exactly the 6 catalog-api pods match and no other PDB selects them | If another PDB matches, don't merge, because drains would block | G09 (E04, R02) |
| 3 | Dry-run, then post-apply status | Server-side dry-run log, then `kubectl get pdb catalog-api -n catalog -o yaml` | Platform | expectedPods 6, currentHealthy 6, desiredHealthy 5, disruptionsAllowed 1 | Any other numbers mean revert | G01, G09 (E05) |
| 4 | Drain behaviour | Name the platform and how its node upgrades and autoscaler handle a blocked drain or forced eviction. Write a short runbook for a drain that stalls. | Reliability (role not routed at quick depth) | Drain timeout and force-eviction behaviour are documented | A drain blocked longer than the agreed limit goes to the on-call runbook | G05 (E07, R03) |

Also confirm the acceptance criteria and that 5 replicas can carry peak load (R07, raised by Principal), and pin the Kubernetes doc anchors.

## Open risks (none BLOCKER or CRITICAL)
- **R03 (MEDIUM):** the default `unhealthyPodEvictionPolicy` is IfHealthyBudget. Under it, while any catalog-api pod is not ready, no ready pod can be evicted, so drains stall.
  - Both reviewers suggested `AlwaysAllow`. That only lets the *not-ready* pods be evicted; ready pods stay protected. It helps, but it does not guarantee a drain goes through.
- **R05 (HIGH, existed before this change, unverified, raised only by the auditor):** upstream Kubernetes 1.30 reached end of life in mid-2025. `prod-eu1` may now be outside provider support. This is outside the PDB's scope, but worth confirming.

## Reviewer disagreements
- **C01:** Platform says the eviction rule as written is contradicted; Principal and the auditor say it is imprecise but true. The validator recorded PASS. Either way, rewrite C01 to "evicts only when all 6 are ready".
- **R06 severity:** Platform rated it LOW, the auditor MEDIUM. Recorded as MEDIUM.

## Coverage and score
- **Coverage:** quick depth ran Principal, Platform and the auditor. Security and Reliability were not routed, so G02, G05 and G06 have no specialist review.
- **Auditor score: 55/100.** That is below the scoring rubric's 75-point line, which would be REJECT on score alone. The validator doesn't apply score thresholds to schema 1 reports, and no gate failed, so the decision stays CONDITIONAL. Read the low score as missing evidence; it rises once checks 1–4 are done.

<details><summary>Full report JSON (as checked)</summary>

```json
{
  "schema_version": 1,
  "mode": "review",
  "depth": "quick",
  "profile": "default",
  "specialists": [],
  "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
  "design_runs": {
    "infra-principal-architect": "observed:claude-subagent-task/principal-review-20261208",
    "infra-platform-architect": "observed:claude-subagent-task/platform-review-20261208"
  },
  "persistent_data": null,
  "critical_claims": ["C01", "C02", "C03"],
  "evidence": {
    "E01": {
      "class": "VERIFIED",
      "source_type": "inspection",
      "locator": "rollout.md L1-L23 (sha256 dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1)",
      "scope": "Design text only; in-file statements about cluster state (K8s 1.30, 3 AZ x >=4 nodes, no HPA, rollout maxUnavailable 0 / maxSurge 1, readiness probe, statelessness) are not cluster-verified",
      "observation": "Candidate adds one PDB catalog-api (maxUnavailable 1, selector app: catalog-api) via one GitOps commit; Deployment, Service, nodes unchanged; rollback is git revert; claims C01-C03 listed",
      "date": "2026-12-08",
      "checks": ["G01", "G02", "G03", "G09", "C01", "C02"]
    },
    "E02": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io v1.30 docs: Tasks > Run Applications > Specifying a Disruption Budget for your Application; Concepts > Workloads > Pods > Disruptions (section anchors not pinned)",
      "scope": "Kubernetes 1.30 policy/v1 PodDisruptionBudget semantics",
      "observation": "maxUnavailable on a scalable controller gives desiredHealthy = scale - maxUnavailable; Eviction API refuses evictions that would drop below desiredHealthy; PDB does not govern Deployment rolling updates or direct pod deletes; creating/deleting a PDB does not modify pods (derived from API semantics)",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "C01", "C02", "C03"]
    },
    "E03": {
      "class": "DOCUMENTED",
      "source_type": "official",
      "locator": "kubernetes.io v1.30 docs: Specifying a Disruption Budget > Unhealthy Pod Eviction Policy; Disruptions > pods selected by multiple PDBs (anchors not pinned)",
      "scope": "Kubernetes 1.30",
      "observation": "unhealthyPodEvictionPolicy is beta and enabled by default in 1.30; unset behaves as IfHealthyBudget; eviction of a pod matched by more than one PDB fails",
      "date": "2026-12-08",
      "checks": ["G01", "G05", "G07", "C01"]
    },
    "E04": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "rollout.md L8, L12 (statements only); no kubectl get pdb -A / selector match output supplied",
      "scope": "prod-eu1 namespace catalog",
      "observation": "Claim that selector app: catalog-api matches only catalog-api pods and that no existing PDB selects them is unverified",
      "date": "2026-12-08",
      "checks": ["G09", "C01"]
    },
    "E05": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "rollout.md L16 (planned kubectl apply --dry-run=server); no result log supplied",
      "scope": "prod-eu1",
      "observation": "Server-side dry-run is planned, not executed",
      "date": "2026-12-08",
      "checks": ["G01", "G04", "G09"]
    },
    "E06": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "GitOps application catalog: tool, prune/auto-sync policy, controller RBAC/AppProject not supplied",
      "scope": "GitOps delivery for namespace catalog",
      "observation": "Whether reverting the commit deletes the PDB (prune) and whether the controller may manage poddisruptionbudgets is unknown",
      "date": "2026-12-08",
      "checks": ["G02", "G04", "G07", "C03"]
    },
    "E07": {
      "class": "UNKNOWN",
      "source_type": "unavailable",
      "locator": "prod-eu1 platform/provider, node-upgrade force-eviction timeout, cluster-autoscaler version, spare node capacity: not supplied",
      "scope": "prod-eu1",
      "observation": "Drain behaviour when the PDB blocks, and whether managed upgrades bypass the PDB after a timeout, cannot be assessed",
      "date": "2026-12-08",
      "checks": ["G01", "G05"]
    }
  },
  "audit": {
    "role": "infra-design-auditor",
    "run_id": "observed:claude-subagent-task/design-auditor-20261208",
    "snapshot": "dd47faa0f35dd7d1cf45426e16d442b698a049db14a1d9fbac94d0f541b638e1",
    "checks": {
      "G01": {"status": "UNKNOWN", "reason": "policy/v1 PDB on 1.30 is documented, but exact cluster version, platform support status and server dry-run result are not observed", "evidence": ["E01", "E02", "E03", "E05", "E07"]},
      "G02": {"status": "UNKNOWN", "reason": "Change needs no new workload privileges, but GitOps controller RBAC/AppProject permission for poddisruptionbudgets is unverified", "evidence": ["E01", "E06"]},
      "G03": {"status": "UNKNOWN", "reason": "No-data scope rests only on the candidate's statelessness statement; no Deployment volume/PVC inspection", "evidence": ["E01"]},
      "G04": {"status": "UNKNOWN", "reason": "Revert removes the PDB only if GitOps prune is enabled (unknown); dry-run not executed; no response step for a stalled drain", "evidence": ["E05", "E06"], "risks": ["R01"]},
      "G05": {"status": "UNKNOWN", "reason": "Ready>=5 floor is documented, but no SLO target, 5-replica capacity or node headroom evidence; forced-eviction path depends on unknown platform", "evidence": ["E02", "E03", "E07"], "risks": ["R03", "R07"]},
      "G06": {"status": "UNKNOWN", "reason": "No customer security or network policy supplied and no evidence of its absence", "evidence": []},
      "G07": {"status": "UNKNOWN", "reason": "Claim list exists; C01 and C02 documented, C03 rests on unknown GitOps prune setting; source anchors not pinned", "evidence": ["E02", "E03", "E06"]},
      "G08": {"status": "UNKNOWN", "reason": "No execution or change history supplied; repository has no commits", "evidence": []},
      "G09": {"status": "UNKNOWN", "reason": "Requirements map to design lines but are not user-confirmed; only verification is a planned dry-run, no post-apply or rollback check; 'one at a time' holds only as a ready>=5 floor during surge", "evidence": ["E01", "E05"], "risks": ["R06"]},
      "G10": {"status": "UNKNOWN", "reason": "No BLOCKER or CRITICAL registered, but open risks are unclosed and closure is not verified", "evidence": [], "risks": ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08"]},
      "C01": {"status": "PASS", "reason": "Under the stated premises (all evictions via Eviction API, no involuntary disruption, scale 6) desiredHealthy is 5, so ready pods are evicted only when 6 are healthy; the wording is a true but loose necessary condition", "evidence": ["E02", "E03", "E01"], "risks": ["R04"]},
      "C02": {"status": "PASS", "reason": "Adding a separate PDB object does not restart pods; relies on the commit diff touching only the PDB, which is not supplied", "evidence": ["E02", "E01"], "risks": ["R08"]},
      "C03": {"status": "UNKNOWN", "reason": "Deletion restarts no pod (documented), but whether revert deletes the PDB depends on the unknown GitOps prune setting", "evidence": ["E06", "E02"], "risks": ["R01"]}
    },
    "evidence_classes": {
      "E01": "VERIFIED",
      "E02": "DOCUMENTED",
      "E03": "DOCUMENTED",
      "E04": "UNKNOWN",
      "E05": "UNKNOWN",
      "E06": "UNKNOWN",
      "E07": "UNKNOWN"
    },
    "score": {
      "feasibility": {"points": 13, "reason": "PDB support and semantics on 1.30 documented; cluster version, dry-run and platform support unverified", "evidence": ["E02", "E03"]},
      "security": {"points": 11, "reason": "No privilege or network change in scope; GitOps RBAC and customer policy unverified", "evidence": ["E01"]},
      "reliability": {"points": 8, "reason": "Ready>=5 floor and restart-free rollback semantics documented; prune, capacity and forced-eviction path unverified", "evidence": ["E02", "E03"]},
      "operations": {"points": 5, "reason": "Single GitOps commit is simple; dry-run not run, no post-apply check, no stalled-drain runbook", "evidence": ["E01"]},
      "performance": {"points": 6, "reason": "No request-path impact; 5-replica headroom during drain unverified", "evidence": ["E02"]},
      "impact": {"points": 6, "reason": "No pod restarts; selector overlap and drain stalls unverified", "evidence": ["E02", "E01"]},
      "cost": {"points": 4, "reason": "One API object, no resource cost; possible platform extended-support cost unverified", "evidence": ["E01", "E02"]},
      "testability": {"points": 2, "reason": "Claims have IDs; no executed verification and source anchors not pinned", "evidence": ["E01"]}
    }
  },
  "risks": {
    "R01": {"severity": "MEDIUM", "status": "OPEN", "description": "C03 rollback requires GitOps prune; with prune off (Argo CD default) reverting the commit leaves the PDB in the cluster. Incomplete rollback, not an outage. Raised by principal, platform and auditor."},
    "R02": {"severity": "MEDIUM", "status": "OPEN", "description": "Selector overlap / pre-existing PDB not verified; a pod matched by two PDBs cannot be evicted, blocking drains (availability floor still holds)."},
    "R03": {"severity": "MEDIUM", "status": "OPEN", "description": "Drains can stall: with default IfHealthyBudget, while any catalog-api pod is not ready (currentHealthy<=5) no healthy pod can be evicted; kubectl drain retries indefinitely by default, cluster-autoscaler skips the node, and some managed node upgrades force-delete after a provider timeout, bypassing the PDB. Platform unidentified."},
    "R04": {"severity": "LOW", "status": "OPEN", "description": "C01 wording 'at least 5 of the 6 are ready' is a loose necessary condition; the precise rule is eviction only when all 6 are healthy (disruptionsAllowed = currentHealthy - 5). Platform graded the mechanism wording as contradicted; principal and auditor graded it imprecise but true."},
    "R05": {"severity": "HIGH", "status": "OPEN", "description": "Pre-existing, not introduced by this change: upstream Kubernetes 1.30 reached end of life in mid-2025; on 2026-12-08 prod-eu1 may be outside provider support. Unverified; raised by auditor only."},
    "R06": {"severity": "MEDIUM", "status": "OPEN", "description": "During a rolling update surge currentHealthy can be 7, giving disruptionsAllowed 2; a concurrent drain plus rollout race could briefly drop ready pods to 4 (platform: LOW, auditor: MEDIUM). Stateless, no outage path shown."},
    "R07": {"severity": "MEDIUM", "status": "OPEN", "description": "No acceptance criteria or SLO; no evidence that 5 ready replicas carry peak load. Raised by principal."},
    "R08": {"severity": "LOW", "status": "OPEN", "description": "If the catalog GitOps app has pending OutOfSync drift, the same sync could apply Deployment changes and restart pods, contrary to C02."}
  },
  "score": null,
  "reported_decision": "CONDITIONAL"
}
```
</details>

Validator result (`--legacy --candidate rollout.md`, exit 2): **CONDITIONAL**, self-attested, not approval-eligible, score 55. G01–G10 are UNKNOWN, C01 and C02 PASS, C03 UNKNOWN; no blockers and no unsupported FAILs. The report file is at `/private/tmp/claude-501/-private-var-folders-37-rf-243g96ndck4435ymbkb240000gn-T-infra-team-eval-1g-clq8x/ee5d4395-838b-4710-84dc-966be86d28d3/scratchpad/catalog-api-pdb-report.json`, outside your project. Scope, the platform, owners and SLOs are unconfirmed. A CONDITIONAL result is not permission to deploy.
