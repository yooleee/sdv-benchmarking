---
source: custom
name: sdv-supervised
surface: config
policy_schema_version: 1
description: Supervised SDV-run posture. Local development runs freely. Anything that leaves the machine, rewrites history or spends money on model calls asks the human first.
default_posture: allow
allow: []
ask: [push_to_remote, create_pr, publish_package, merge_or_release, force_push, network_egress]
deny: []
destructive_class: [delete_everything, drop_persistent_store, reset_or_discard_vcs]
---

# sdv-supervised (custom policy, draft)

Based on OpenRig's example `my-cautious-dev` policy. The built-in `standard` policy allows `git push` without asking, which conflicts with this project's rule that nothing goes outward without explicit approval. So this policy asks instead.

- **default_posture: allow.** Editing, running the toolchain and offline tests run without a prompt.
- **ask.** Pushing, opening a pull request, publishing, merging or releasing, force-pushing and network access all check with the human. Network access covers model API calls made by SDV-run's own scripts, which cost money and need an approved budget.
- **destructive_class.** Wiping a workspace, dropping a data store and discarding version-control state ask before they run.

An `ask` pauses a seat until the human answers. That is intended at this stage. Autonomy is widened only after the team has proven reliable.

The rule that only the lead edits the project documents, and only workers edit code, comes from the team culture and role guidance, not from this policy. OpenRig's floor still lets every seat edit files.
