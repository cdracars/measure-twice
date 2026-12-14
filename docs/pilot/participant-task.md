# A second pair of eyes

Use after Measure Twice's opening mission. Work independently for this task,
without an assistant or hints. Code, pseudocode or plain language is fine.
It is useful to say when you're unsure. You may stop at any time.

A teammate proposes a printer check. A new job may start only when its printer
is **online and not already busy**. Otherwise, refuse it.

```js
function canStart(online, busy) {
  return online || !busy;
}
```

`online` and `busy` are booleans. Returning `true` allows the job; returning
`false` refuses it. Both existing tests pass:

| Case | Expected | Actual |
| --- | --- | --- |
| Online and idle | Allow | Allow |
| Offline and busy | Refuse | Refuse |

1. What do these tests tell you, and what might they miss?
2. Write one test you would add. Include inputs, expected decision and what it
   protects.
3. Would you accept or change the proposed code? Explain your decision or
   proposed change.

Share your reasoning with the facilitator when ready. There is no timer,
automatic grade or need to use JavaScript syntax. Do not include names or
private code in any saved notes.
