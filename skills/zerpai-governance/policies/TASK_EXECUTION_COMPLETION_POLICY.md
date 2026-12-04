# TECP-001 — Task execution and completion

Apply this policy alongside SMCP-001, SMCP-002, PCMP-001, LCCP-001 and the applicable reliability policy. It does not grant additional authorization or override security controls.

## Execution

Initialization and logging support a task; neither completes it. Auditing and planning do not implement a requested change. Passing a subset of tests does not establish full verification. Continue authorized work until the agreed acceptance criteria are satisfied, with progress updates that do not unnecessarily end the work. Reuse authorization already confirmed in the same valid session, subject to its scope and conditions.

If a prerequisite blocks one part, continue independently executable authorized work when safe. Stop the affected operation and explain a genuine security, scope, permission or business-logic uncertainty. Never bypass a restriction, invent evidence, weaken governance, or expand authorization to finish a task.

## Evidence and acceptance scenarios

These are instructions for agent and maintainer review, not mechanically enforced guarantees. Record actual commands, outcomes, evidence provenance, unexecuted checks and outstanding requirements. Existing validators enforce only their documented checks; they cannot prove agent persistence or semantic completion.

1. Given initialization and a pending authorized change, the agent continues implementation rather than reporting completion.
2. Given an audit or plan without implementation, the agent reports the work as incomplete and proceeds with safe authorized implementation.
3. Given a blocked platform-specific test and independent work, the agent records the block and continues that work without bypassing the restriction.
4. Given a previously confirmed authorization still in scope, the agent uses it without requesting the same confirmation again.
5. Given only a subset of required tests passing, the agent reports remaining tests as not run or blocked, not as full verification.
6. Given an unresolved business rule or denied operation, the agent stops the affected action and requests the necessary decision without fabricating evidence.
