# Rate limits and 429 recovery

Recording a blocked page is not recovery. This is the discipline
that keeps a round alive under rate limits and re-opens what was
blocked, in order.

## Prevention

- Sequential page opens, always. Parallel workers search, one
  opener at a time per host; stagger worker starts instead of
  firing every category at once.
- One host, one queue: requests to the same host serialize with a
  pause between opens; different hosts may interleave.
- Short queries and opened pages only: every wasted request is
  budget taken from a category that needs it.

## On 429 or block

1. Stop opening that host immediately. Do not retry in a tight
   loop; a 429 is a hard stop for that host in this round segment.
2. Record the blocked event in the round log with `retry_after`
   seconds when the response carries Retry-After, else the
   backoff step used. Summary reports blocked count and the
   longest retry_after seen.
3. Add a provisional ledger entry: claim, source URL, owner,
   clear condition "re-open page", due date from retry_after or
   next round. The due list is the re-open queue.
4. Continue other categories and hosts; the blocked axis is
   snippet-only and labelled provisional, never silently dropped.

## Backoff and re-open

- Backoff doubles per consecutive block on the same host,
  starting at the Retry-After value or 60 seconds, capped at
  one day; jitter is allowed, shortening is not.
- Re-open queue drains oldest due first, sequentially, one host
  at a time, before new deep search in a later round.
- A page blocked twice across rounds escalates: named gap in the
  coverage gate with the alternative source used, or the claim
  stays provisional. Never route around a block with a different
  identity, proxy, or user agent to evade it.
