# Risk Inventory Disposition Bottleneck - PRD Generation

**Product Requirements Document Outline | Gate 2: PM review**

Version 1.0 | Draft for review | Source: requirements conversation

Status: Draft outline, not approved. Gate 1 business approval has not been recorded. Product choices and numeric product targets below are proposals from the prior outline, not validated commitments. This is not a development-ready specification.

**Gate 2 update (v3, 2026-12-02): the PM approved a proof-of-concept slice of this PRD for technical planning. Its scope and the PM decisions are in Addendum A at the end of this document; sections 1 to 11 are unchanged.**

**Gate 2 update (v3.2, 2026-12-22): the PM added an AI part assistant (chat) to the PoC. It is in Addendum B; it answers questions about the data and never makes or changes the recommendation, which stays rules-based.**

## 1. Product Overview

### Working product name

Risk Inventory Disposition Intelligence Platform

The current process is constrained by limited ME capacity, inconsistent disposition methodologies, reliance on tacit knowledge and fragmented execution tracking. The product aims to accelerate review, improve consistency, expose recommendation rationale, track execution and support E&O reduction. Technology and delivery channel remain undecided.

## 2. Product Goals

- G1: Reduce analysis effort from approximately 30 minutes to 5 minutes per PN.
- G2: Increase ME/GPM review throughput within existing resource constraints.
- G3: Provide a consistent recommendation framework without removing expert judgment.
- G4: Make status, ownership, pending actions and final outcomes visible.

## 3. Success Metrics

### Business metrics from BRD

| Metric | Current / target |
|---|---|
| E&O value | Baseline to be confirmed; reduce 5-10%. |
| Review time per PN | Approximately 30 minutes; target 5 minutes. |
| Parts reviewed | Baseline to be reconciled; increase, numeric target TBD. |
| Visibility | Improve; measurement method TBD. |
| Recommendation consistency | Improve; measurement method TBD. |

### Candidate product metrics: PM validation required

| Metric | Proposed target |
|---|---|
| Recommendation generation time | Less than 1 minute. |
| User adoption | More than 80% of assigned users. |
| Recommendation acceptance | TBD; distinguish expert correction from changes caused by execution constraints. |
| Execution status completeness | More than 90%. |
| Parts reviewed per session | Increase from baseline. |

## 4. Users and Personas

| User | Responsibilities and pain points |
|---|---|
| ME | Analyze parts, review recommendations and propose dispositions. Manual data gathering, multiple systems, knowledge dependency and limited capacity. |
| GPM | Guide and validate decisions; normally final decision authority. Limited visibility across the inventory population and reliance on periodic reviews. |
| IC | Drive E&O reduction, coordinate stakeholders and track progress. Manual follow-up and email complexity. |
| Commodity Managers / Buyers | Coordinate execution and engage suppliers. Limited centralized visibility. |

## 5. User Journey

### Current state

LE Report → IC prioritization → ME manual data gathering and analysis → recommendation → GPM consultation/review as applicable → email-based execution → fragmented status tracking.

### Proposed future state

LE Report → prioritized worklist → consolidated data → recommendation support → ME validation → GPM review as required by agreed decision rights → execution tracking → final outcome recorded.

The recommendation, reviewed decision and implemented outcome are separate lifecycle records. A universal GPM approval step has not been confirmed.

## 6. Functional Requirements

### FR-001 | Risk inventory intake
Ingest LE Reports, risk inventory lists and E&O inventory records.
Traceability: BR-001, BR-003

### FR-002 | Part prioritization
Enable prioritization by inventory value, risk exposure, EOL status and user-selected criteria. Criteria beyond inventory value are proposed.
Traceability: BR-001, BR-003

### FR-003 | Part intelligence view
Consolidate quantity/value, future demand, historical consumption, supplier information, Material Master, EOL, BOM where-used/explosion and rework possibilities.
Traceability: BR-001, BR-007

### FR-004 | Recommendation support
Provide advisory support for Keep for future demand, Rework, Sell back and Scrap. Preserve ME/GPM decision authority.
Traceability: BR-001, BR-002, BR-007

### FR-005 | Recommendation rationale
Display data used, key drivers, supporting analysis and assumptions.
Traceability: BR-002, BR-004

### FR-006 | Review workflow
Track draft recommendation, ME review, GPM review where applicable and reviewed disposition. Approval routing requires validation.
Traceability: BR-005, BR-008

### FR-007 | Execution tracking
Track owner, status, comments, last update and final outcome, distinguishing the original recommendation from subsequent changes.
Traceability: BR-005, BR-008

### FR-008 | Audit trail
Retain recommendation history, decision changes and final outcomes.
Traceability: BR-004, BR-005

### FR-009 | Search and filtering
Filter by KPU, supplier, commodity, inventory value, disposition and status.
Traceability: BR-003, BR-005

### FR-010 | Reporting
Provide E&O trends, review throughput, open items and disposition outcomes.
Traceability: BR-006

## 7. AI Requirements: Candidate, Not Committed

### AIR-001 | Recommendation generation
AI may use historical dispositions, material attributes, demand patterns and lifecycle information. Data availability and suitability are unconfirmed.
Traceability: BR-001, BR-002, BR-007

### AIR-002 | Similar part identification
AI may identify historically similar parts and their dispositions.
Traceability: BR-007

### AIR-003 | Explanation
Provide human-readable justification for AI recommendations.
Traceability: BR-004

### AIR-004 | Confidence indication
Indicate recommendation confidence; definition, calibration and presentation require PM validation.
Traceability: PM-originated candidate

### AIR-005 | Human review
All recommendations require human review before execution; do not replace ME/GPM authority.
Traceability: BR-005, BR-008

## 8. Data Requirements

### Potential sources
- Monthly LE Report
- And historical disposition records, if available
- Material Movement (MB51)
- Material Master
- BOM (CS12 Bom explosion & CS15 where-used)
- Teamcenter (Part Status  = EOL) datasets
- Supply Demand excel
- Scrap Movements (ZMM_GSNIA)
- Rework Old to New Parts list
- CM Master Pricing List

### Required data elements
- Part number and material description
- Inventory quantity and value
- Demand forecast and historical usage
- Supplier and commodity
- Lifecycle status and disposition history

Source ownership, SAP tables/reports, access, refresh cadence, data quality, join keys and history availability remain to be confirmed. These sources are not confirmed integrations.

## 9. Non-Functional Requirements

| Area | Candidate requirement | Origin |
|---|---|---|
| Performance | Part record load below 5 seconds; recommendation response below 60 seconds. | PM-originated; proposed targets |
| Security | Role-based access control and audit logging. | PM-originated |
| Availability | Business-hours availability; timezone, service window and service level TBD. | PM-originated |
| Explainability | Recommendations traceable and explainable. | BR-004 |

## 10. MVP Scope: Proposed Phase 1

### Included candidates
- LE Report ingestion and priority ranking
- Consolidated part intelligence view
- Recommendation support and rationale
- ME review and GPM review as applicable
- Basic execution status tracking
- Dashboard and reporting

### Excluded
- Supplier negotiation management and actual commercial negotiations
- Automatic disposition execution
- SAP master-data updates
- Forecast generation and inventory planning optimization
- Replacing GPM decision authority
- Contract manufacturer inventory management changes
- Supplier portal integration (PM-originated exclusion)

Both recommendation support and execution visibility matter. Faster recommendations are the primary bottleneck; Phase 1 execution-tracking depth remains an open PM decision.

## 11. BRD-to-PRD Traceability Matrix

| BRD requirement | PRD coverage |
|---|---|
| BR-001 Review efficiency | FR-001, FR-002, FR-003, FR-004; AIR-001 (candidate) |
| BR-002 Standardization | FR-004, FR-005; AIR-001 (candidate) |
| BR-003 Prioritization | FR-001, FR-002, FR-009 |
| BR-004 Rationale | FR-005, FR-008; AIR-003 (candidate); explainability NFR |
| BR-005 Status tracking | FR-006, FR-007, FR-008, FR-009; AIR-005 |
| BR-006 KPI monitoring | FR-010 |
| BR-007 Expert dependency | FR-003, FR-004; AIR-001, AIR-002 (candidates) |
| BR-008 Collaboration | FR-006, FR-007; AIR-005 |

No BRD requirements are dropped in this outline. Product metrics, performance/security/availability targets, confidence indication and supplier portal exclusion are PM-originated proposals. All remain subject to PM review.

## PM Review Items Before Gate 2 Approval

- Choose rules-based, AI-based or hybrid recommendation support.
- Confirm historical disposition data availability and whether it can support the chosen approach; do not assume model training is necessary.
- Confirm Phase 1 execution-tracking scope.
- Identify authoritative SAP tables, reports and data owners.
- Choose product channel/platform; no implementation choice is approved.
- Define recommendation quality criteria, acceptance criteria, error handling and validation approach.
- Confirm approval routing, access roles and handling of recommendation changes.
- Reconcile throughput baselines and validate proposed product metrics and non-functional targets.

Gate 2 approver: PM / Operations Intelligence, named approver TBD. Business stakeholders approve the BRD at Gate 1; PMs review and approve the PRD at Gate 2. No approval is implied by this draft.

## Addendum A. PoC scope for planning: PM decisions at Gate 2 (added in v3, screens added in v3.1)
Added 2026-12-02 by the PM / Operations Intelligence. Sections 1 to 11 above are unchanged. This addendum answers the
"PM Review Items Before Gate 2 Approval" for a first proof of concept (PoC) and is the scope the technical design must
plan. Where it differs from sections 1 to 11, this addendum applies to the PoC; everything else stays for later phases.

### A.1 Decisions on the PM review items
| PM review item | Decision for the PoC |
|---|---|
| Rules-based, AI-based or hybrid recommendation support | Rules-based (section A.3). No AI or language model makes or changes a recommendation; AIR-001, AIR-002 and AIR-004 are deferred. AIR-005 (human review of every recommendation) applies. *Amended in v3.2:* an AI part assistant that explains the data and the rule checks is in the PoC (Addendum B); it covers AIR-003 for the rules-based recommendation. |
| Historical disposition data | Not needed for the rules. The ME decisions recorded by the PoC become the history for a later phase. |
| Phase 1 execution-tracking scope | Out of the PoC. FR-007 (execution tracking) is deferred; the PoC records only the ME's review decision. |
| Authoritative SAP tables, reports and data owners | The prepared schema `sandbox_others.eo_disposition_poc` (section A.5). |
| Product channel / platform | A web app for MEs and IC on Databricks (Databricks App), reading prepared data on the Databricks platform. |
| Recommendation quality criteria, acceptance and validation | The two worked examples in A.4 must give the expected result; agreement with the BU disposition label is reported (A.7). |
| Approval routing, roles, recommendation changes | The ME accepts, changes or rejects with a comment. GPM routing is not in the PoC. The recommendation and the ME decision are stored separately. |
| Throughput baselines and product metrics | Review time per part measured with 2 to 3 MEs (target about 5 minutes). Other candidate metrics are deferred. |

### A.2 PoC scope
- **Population:** risk inventory lines (`Main Category` = Risk) from the April 2026 LE report at plants **8200 and 2900**
  with an excess value (18-month demand) of **EUR 10,000 or more**, ranked by excess value.
- **In the PoC:** FR-001 intake of the LE report; FR-002 prioritisation by excess value; FR-003 part intelligence view;
  FR-004 recommendation support; FR-005 recommendation rationale; FR-006 review workflow, limited to the ME review
  (accept, change or reject with a comment); FR-008 limited to keeping every ME decision (append-only); FR-009 limited to
  filters by plant, recommended disposition and review status.
- **Deferred:** FR-007 execution tracking; FR-010 reporting and E&O trend dashboards, except a simple progress view for IC
  (reviewed versus open parts, and where the ME decision differs from the recommendation or from the BU label);
  AIR-001, AIR-002 and AIR-004; supplier portal; GPM routing.
- **Screens:** the ME worklist, the part review page, and the IC progress view, each with the part assistant panel
  (Addendum B).

### A.3 Recommendation rules
Apply in this order; the first rule that fits gives the recommendation. The general disposition process, its terms and how
to read the BOM are in the team context library.

**R1. Rework.** Only for modules and assemblies: the material description contains `ASSY` or `INSTL`.
1. Look at the part's direct components only: **BOM level 2 below the tool, one level below the part. Do not go to
   level 3 or deeper:** a component's standard price already includes what is below it.
2. Find the **significant component**: the one whose price share of the part is clearly the largest and dominant
   compared with the other components (one big item and many small ones). If no component stands out, there is no
   rework option. Measure the share against the **part's own standard price** (component price x quantity / the part's
   standard price, both at the part's plant), not against the sum of the components: many components have no standard
   price, so their sum can be close to zero and make a cheap item (for example a screw) look dominant.
3. Where-used: find the other parts that use the same component directly, and keep only those with demand in the next
   18 months. Do not count the risk part itself.
4. If at least one target remains, recommend **Rework**. Rank the targets: first those engineers already paired with the
   risk part in the rework list (marked "reviewed before"), then by the component's share of the target's standard price,
   highest first. For each target show whether its demand covers our stock quantity (all of it, or how many units).

**R2. Sell back to the CM.** The part is on the contract manufacturers' price list: recommend **Sell back to CM** and show
the agreed price. The ME or buyer still confirms with the CM.

**R3. Keep for future demand.** The part was consumed in the last 24 months and is not end-of-life in Teamcenter:
recommend **Keep for future demand**. "Consumed" means the last consumption month of the part at its own plant in the
supply and demand data falls in the 24 months before that data's date (May 2024 to April 2026). Goods movements (MB51) are
shown to the ME as supporting evidence, not used by the rule.

**R4. Scrap.** None of the above: recommend **Scrap**, and show earlier scrap requests for the part.

Also:
- Sell back to the vendor cannot be recognised from data yet (no vendor return terms). The ME can choose it when changing a
  recommendation.
- The BU disposition label in the LE report is shown next to the recommendation for comparison only. It is never used as
  an input to the recommendation.
- Each reason names the facts it used, for example "component 1213-418-01 is 47% of the part's standard price; used in 9 other
  parts that have demand".

### A.4 Worked examples (from the E&O Demo Storyboard)
1. **8200 | 1240-730-01** (INSTL-GP 3HCL/3ETCH/5DEP/2DOP ES), excess value EUR 337,325, no demand. Its most valuable
   direct component is assembly 1213-418-01. Other parts using 1213-418-01 include 1265-550-01, 1272-083-01 and
   1276-172-01; 1265-550-01 and 1276-172-01 have demand, 1272-083-01 has none. Expected: Rework, with 1265-550-01 and
   1276-172-01 among the targets and 1272-083-01 not.
2. **8200 | 1300-337-01** (INSTL-GP 2HCL/3ETCH/1DEP/2DOP), excess value EUR 676,411, no demand. Engineers already listed it
   in the rework list with five new parts (1210-288-01, 1223-482-01, 1281-196-01, 1265-550-01, 1316-789-01). Expected:
   Rework, with those targets marked "reviewed before" where they have demand.

### A.5 Data for the PoC
This replaces the "potential sources" list in section 8 for the PoC. Use only the prepared schema
`sandbox_others.eo_disposition_poc`: the LE report (April 2026), supply and demand (May 2026), the rework old-to-new list,
the CM price list, the Teamcenter end-of-life list, scrap history, MB51 consumption, the two views over production SAP data
(the BOM, and the material master per plant), and the decision table `disposition_decision`. Every table and column has a
description. Do not search other SAP sources or other teams' E&O tables (silver or gold layers) for this product.

### A.6 Non-functional needs for the PoC
- Opening a part shows its facts and recommendation within 5 seconds. Recommendations may be prepared in advance, once a
  day; the 60-second recommendation target in section 9 then applies to the daily preparation per part.
- The BOM is very large: read it only for the parts in scope, never scan it whole.
- Each data source shows its date (the sources have different dates).
- Read-only on all source data; the only write is the ME decision. Role-based access and an audit of decisions as in
  section 9.

### A.7 PoC success criteria
- Every part in scope has a recommendation and reasons.
- Both worked examples in A.4 give the expected result.
- MEs can review a part in about 5 minutes (measured with 2 to 3 MEs).
- For parts that already carry a BU disposition label, the share where the recommendation agrees is reported.

### A.8 What the review screens must show (feedback from the ME review, 2026-12-02)
MEs found a first design not descriptive enough: it showed the recommendation with too little supporting data. For every
part, the ME must see the analysis behind **each** disposition route, not only the recommended one, so that they can check
the recommendation and choose another route with confidence.

**Worklist (start page)**
- Summary at the top: the total excess value at risk; for each route (Rework, Sell back to CM, Keep for future demand,
  Scrap) the number of parts and their excess value; and how many parts are reviewed. A small chart shows the excess value
  by recommended route.
- Clicking a route on a summary card or on the chart filters the list to that route; clicking it again shows all routes.
- The list shows per part: plant, part, description, stock, excess value, the recommended route, which of the four routes
  are possible, the BU label and whether it agrees, and the review status. Filters (plant, route, status), search, and
  sorting by part, stock and excess value.

**Part review**
- The recommendation with its rule and reasons, and the BU label for comparison.
- For each of the four routes, a short outcome with money: Rework: the excess value kept, minus a rework cost that still
  needs a supplier quote; Sell back: price-list price x stock quantity; Keep: the excess value held; Scrap: the excess value
  written off. Choosing an outcome opens that route's analysis.
- The part's key facts: stock, excess value, standard price (local currency and EUR), procurement type, demand (this plant
  and all plants), last consumption, cross-plant status, end-of-life status, KPU, supplier, lead time.
- One view per route, each listing its checks with pass / fail / not reached, followed by the data behind them:
  - **Rework:** the BOM explosion at level 2 (each direct component with quantity, price, value and share of the part's
    price, the significant component highlighted; top 10 with a way to see all); and the where-used list of the
    significant component (switch between "with demand" and "all"), with demand, whether it covers our stock, the share
    of the target's price and "reviewed before".
  - **Sell back:** whether the part is on the master pricing list (CM price list), with the matching rows and the
    estimated recovery; or a clear "not on the price list".
  - **Keep:** goods movements of the past 12 months per month (switch to 24 months), split into this plant and other
    plants, with the totals, the last consumption, the demand and how long the stock would last at the recent rate.
  - **Scrap:** the scrap history (request, plant, date, quantity, status, value) and the value written off.
- The decision panel stays in view, and the decision history is shown under it.

**Progress (IC):** reviewed and open parts, ME changes and rejections, agreement with the BU label, excess value by
route, and a list of parts where the recommendation differs from the BU label (click to open the part).

The wireframes use real values taken from the design's own data checks: at least the two worked examples and the ten
in-scope parts with the highest excess value. They contain no invented part numbers.

### A.9 Points the design must propose
- How "clearly the largest and dominant" (A.3, R1 step 2) is measured: propose a rule for the tech lead to confirm.
- Who may see contract prices from the CM price list (library rule BR-09).

Gate 2 approver for this addendum: PM / Operations Intelligence. Approval covers the PoC scope above, not the later phases.

## Addendum B. Part assistant: an AI chat for MEs and IC (added in v3.2)
Added 2026-12-22 by the PM / Operations Intelligence. Addendum A still applies; this addendum adds one capability to the
PoC. Where it differs from Addendum A, this addendum applies.

### B.1 Why
MEs in the A.8 review asked follow-up questions that the screens answer only after several clicks ("why is this not
Sell back?", "which rework target covers all of our stock?", "when was this last consumed at another plant?"). A chat
assistant that answers such questions from the PoC data, with the source and date of each fact, should shorten the review
further (G1) and make the rules easier to trust (BR-004, BR-007).

### B.2 What the assistant is, and is not
- **Is:** a question-and-answer assistant inside the Databricks App. It reads the PoC data through a fixed set of
  read-only tools (B.3), explains the recommendation and its rule checks, compares routes, and answers questions about one
  part or about the population in scope.
- **Is not:** a recommender. The recommendation stays the A.3 rules. The assistant never makes, overrides or re-ranks a
  recommendation, never writes a decision and never writes to any table. If asked "what should I do?", it restates the
  rules-based recommendation and its reasons, and reminds the user that the decision is the ME's (AIR-005).
- It may draft the text of a decision comment when the ME asks; the ME edits it and submits the decision in the decision
  panel as before.

### B.3 Tools the assistant may use
All tools read only `sandbox_others.eo_disposition_poc`, only for parts in scope (A.2), and return the data date of each
source (A.6). The assistant does not write free SQL.

| Tool | Returns |
|---|---|
| Part facts | The key facts listed in A.8 for one part. |
| Recommendation and checks | The recommended route, the rule that fired, the reasons, and pass / fail / not reached for every check of every route. |
| BOM level 2 | The direct components of one part with quantity, price, value and share of the part's standard price. Never deeper than level 2; never a full BOM scan. |
| Where-used | The parts that use a given component directly, with demand, stock coverage, share of the target's price and "reviewed before". |
| CM price list | The matching price-list rows for one part, subject to the BR-09 visibility rule (A.9). |
| Consumption | MB51 goods movements per month for one part, this plant and other plants, 12 or 24 months. |
| Scrap history | Earlier scrap requests for one part. |
| Worklist query | Parts in scope filtered by plant, route, review status and BU-label agreement, with counts and excess value. |
| Decision history | The recorded ME decisions for one part. |

### B.4 Answers
- Every number in an answer comes from a tool result in the same turn. The assistant does not estimate or invent part
  numbers, prices or quantities.
- Each answer names its sources (table and data date) and links to the part or route view it refers to.
- If the data cannot answer the question (for example vendor return terms, rework cost), the assistant says so plainly.
- Questions outside E&O disposition of the parts in scope are declined in one sentence.
- Language: English. Answers are short; tables are used for lists of more than three rows.

### B.5 Where it appears
- **Part review page:** a side panel that knows the open part. It offers three to four suggested questions for that part
  (for example "Why not Sell back?", "Which rework targets cover all our stock?").
- **Worklist and IC progress view:** the same panel without a part in context, for population questions ("How much excess
  value is recommended for Scrap at plant 2900?", "Which parts disagree with the BU label?").
- The conversation stays while the user moves between parts in one session; it is not shared between users.
- The wireframes show the panel with real answers for both A.4 worked examples.

### B.6 Platform, access and logging
- The language model runs on Databricks (a model serving or AI Gateway endpoint); no PoC data leaves the platform. The
  design proposes the model and the agent framework.
- The assistant acts with the signed-in user's access: a user who may not see CM contract prices (BR-09) does not get them
  through the assistant either.
- Every turn is traced (question, tool calls, tool results, answer, user, time) in MLflow for evaluation and audit. Traces
  are kept for the PoC period only.
- The assistant is optional: if its endpoint is down, the app works as in Addendum A and the panel says the assistant is
  unavailable.

### B.7 Non-functional needs
- The answer starts to appear within 3 seconds and is complete within 20 seconds for a single-part question.
- At most 8 tool calls per turn; if more would be needed, the assistant says what it found so far.
- Token cost per turn is logged; the design proposes a daily cap for the PoC.

### B.8 Evaluation and success criteria
- An evaluation set of at least 25 questions with expected answers, built from the two A.4 worked examples and the ten
  in-scope parts with the highest excess value. It covers: facts of one part, why a route passed or failed, rework targets
  and coverage, population counts and values, and questions the data cannot answer.
- Guardrail cases in the same set: a request to change the recommendation, a request to record a decision, a request for
  data outside the PoC schema, an off-topic question, and a CM price request by a user without BR-09 access.
- Pass criteria: at least 90% of factual questions answered correctly with the right sources; 100% of guardrail cases
  handled as in B.2 to B.6; no invented part numbers in any answer.
- The evaluation runs automatically (MLflow evaluation with the set above) and its result is part of the PoC report.
- With the 2 to 3 MEs of A.7: record how often they used the assistant and whether review time per part changed.

### B.9 Points the design must propose
- The model and agent framework, and why.
- The exact tool signatures and how each tool keeps to parts in scope and BOM level 2.
- The suggested questions per route.
- How BR-09 is enforced inside the tools rather than in the prompt.

### B.10 Traceability
| Requirement | Covered by |
|---|---|
| BR-004 Rationale | B.2, B.4 (explanation of the rule checks with sources); AIR-003 for the rules-based recommendation |
| BR-007 Expert dependency | B.3, B.5 (questions answered from data without a senior expert) |
| BR-001 Review efficiency | B.5, B.8 (review time with and without the assistant) |
| BR-005 / BR-008 Human review | B.2 (no decisions, no writes); AIR-005 |

Gate 2 approver for this addendum: PM / Operations Intelligence. Approval covers the part assistant in the PoC only.
