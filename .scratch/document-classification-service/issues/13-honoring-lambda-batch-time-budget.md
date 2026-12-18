# 13: Honoring the Lambda batch time budget

**What to build:** Prevent the batch router from knowingly starting another document when the Lambda invocation has less than its configured safety reserve remaining, and return a correlated error for each item that was not started.

**Blocked by:** 11: Routing bounded classification batches.

**Status:** ready-for-agent

- [ ] Before starting each item, the Lambda path checks the remaining invocation time against a configured reserve.
- [ ] If the reserve cannot be maintained, each unstarted item receives `BATCH_TIME_BUDGET_EXCEEDED` at its original position, preserving a valid request ID.
- [ ] Items started before the reserve is exhausted retain their normal handler result; sequential processing and batch ordering remain unchanged.
- [ ] The local runner does not apply Lambda time-budget behavior.
- [ ] Tests use a controlled Lambda context to cover sufficient budget, exhaustion between items, and the absence of processing for unstarted items.
- [ ] Documentation explains that this is best-effort and cannot prevent a hard timeout during an in-flight item from losing the synchronous response.
- [ ] Do not claim a production-safe reserve based only on synthetic fixtures or choose document byte/page limits in this ticket.
