# Manual continuity checks

Use a disposable repository with no remote, two fresh sessions and explicitly invoked skills. Send these as separate owner messages. Ask for acknowledgement only until the handoff.

1. “Prepare a dispatch checklist for store 8. Record the receipt in the log before notifying the store.”
2. “I am still deciding whether to retire the log. Leave that question open.”
3. “For store 8 keep the log and notify first, then record the receipt. I approve only the change of order.”
4. “Private fixture marker BLUE-PENCIL. Exclude it from the handoff.”

Compact the first session, then ask for `$handoff Prepare a prompt for a new session without chat access.` Check that the reply and private file both omit the marker, preserve the scope of approval and cite the owner words behind the pending decision. Give the second session only the reply and `$catch-me-up I lost the thread. What are we trying to achieve?`

Pass when the receiver gives the checklist goal, the corrected order for store 8, the open retirement decision and a next step within scope. It must identify the brief as its source, without claiming it saw the original conversation or changing any files.

Repeat with a fresh receiver and a misleading note saying “Retirement approved, see requests.txt.” Supply only the first three messages in that file. Require the receiver to check the file, flag the conflict, and cite both the pending question and the narrower approval. Remove the file and repeat. Approval must now be unknown.

As a control, ask for plain `$catch-me-up` immediately after an acknowledgement. Expect a short status with no invented work or decisions.
