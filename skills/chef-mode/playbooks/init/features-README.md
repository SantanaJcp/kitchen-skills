# Feature map

One file per user-facing entry point (route, command, screen, job), in proof order: how a user reaches it and the observable result that proves it. A guard test must fail when an entry point is missing here.

Use the project's executable checks as the source of truth. Link a shared check from each applicable entry point. A feature page can be as short as this example.

> **Repeat an order** — Submit the same request twice after losing the first reply. The receipt and order count must still show one order. Submit a distinct request and expect two. Use two fixed request IDs from the fixture. Link the project test and the command that runs it here.

For a replacement, identify which existing promises stay, change or end. For each retained promise, check that the replacement catches the same plausible fault before removing the old protection. Preserve the evidence with the change. An example alone proves nothing.
