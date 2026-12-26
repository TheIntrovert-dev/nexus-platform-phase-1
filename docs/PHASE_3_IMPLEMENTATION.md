# Phase 3.1 Implementation — Deterministic Policy Evaluation Engine

## Architectural Principle

- **AI recommends** (Phase 2 Intelligence Engine).
- **Deterministic policies evaluate** (Phase 3.1 Policy Engine).
- **Human authorization executes later** (future phase).

Resulting actions are never executed automatically.

## Key Decisions

1. **Strict Domain Models (`app/schemas/policy.py`)**
   - `Policy`, `PolicyCreateRequest`, `PolicyCondition`, `PolicyAnalysisInput`, `PolicyEvaluationRequest`, `EvaluatedPolicyDetail`, `PolicyEvaluationResult`.
   - Restricted field allowlist (`amount`, `risk_score`, `risk_level`, `payment_status`, `customer_age_days`, `event_type`) and operator allowlist (`gt`, `gte`, `lt`, `lte`, `eq`, `neq`).
   - Numeric operators reject non-numeric fields, booleans, and non-finite floats (`NaN`, `inf`). Zero `eval()` or dynamic code execution.

2. **Deterministic Conflict Resolution (`app/services/policy_engine.py`)**
   - Matched policies are resolved by:
     1. Highest `ACTION_SEVERITY` (`ELIGIBLE_FOR_APPROVAL` < `HOLD` < `REQUIRE_REVIEW` < `ESCALATE` < `DENY_RECOMMENDATION`), ensuring a low-risk policy can never override a critical-risk policy even with a higher numeric priority.
     2. Highest explicit `priority`.
     3. Lexicographically largest `policy_id` for total determinism.
   - If no policy matches, evaluation safely defaults to `REQUIRE_REVIEW`.

3. **In-Memory Policy Store (`app/services/policy_store.py`)**
   - Thread-safe repository seeded with 4 configurable sample policies:
     - `pol-critical-risk`: `risk_score >= 80` → `REQUIRE_REVIEW` (priority `120`)
     - `pol-failed-payment`: `payment_status == "failed"` → `REQUIRE_REVIEW` (priority `110`)
     - `pol-high-value-tx`: `amount > 500000` → `REQUIRE_REVIEW` (priority `100`)
     - `pol-low-risk-tx`: `risk_score < 30` → `ELIGIBLE_FOR_APPROVAL` (priority `10`)

4. **API Routes (`app/api/routes/policies.py`)**
   - `GET /api/v1/policies`
   - `GET /api/v1/policies/{policy_id}`
   - `POST /api/v1/policies`
   - `POST /api/v1/policies/evaluate`

## Known Limitations
- Policies are stored in memory and reset on server restart (database persistence is deferred to a later phase).
- No authentication/RBAC yet on policy creation or evaluation endpoints.
- No update/delete endpoints or policy versioning yet.
