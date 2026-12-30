# Super Dev Workflow

A Codex plugin for isolated Git worktree development: issue triage, dispatch into parallel worktrees, and the guards that keep those worktrees from contaminating each other.

## Install

Add this repository as a plugin marketplace source in Codex, then install `super-dev-workflow`.

The plugin contains these skills:

- `linear-issue-triage`: triage, rewrite, and batch Linear issues into an executable next batch. Stops before implementation.
- `orchestration-dev-dispatch`: dispatch a confirmed batch into isolated worktree sessions, then review and merge.
- `worktree-dev-flow`: implement in the selected worktree, verify, commit, and open a PR. Reuse a non-main worktree; create a new one from main only after confirmation.
- `worktree-parallel-dev`: install, operate, and audit worktree isolation, branch guards, baselines, hooks, and per-worktree resources.
- `apple-cicd-workflow`: configure and audit GitHub Actions build, signing, notarization, and release workflows for Apple apps.
- `credentials-manager` checks macOS Keychain entries and syncs selected Apple and R2 credentials to GitHub environments.
- `logo-design` explores original logos and app icons from a repository or product brief and compares candidates in context.
- `macos-auto-update` covers signed in-app updates for directly distributed macOS apps with Sparkle or Tauri, GitHub Actions, and Cloudflare R2.
- `deploy-with-frp`: choose a hosting target and deploy, update, troubleshoot, or remove services through FRP and 1Panel.
- `product-promo-video` plans and produces software launch videos with real interface states, timed dialogue, and playback checks.

## Repository layout

```text
.codex-plugin/plugin.json
skills/linear-issue-triage/
skills/orchestration-dev-dispatch/
skills/worktree-dev-flow/
skills/worktree-parallel-dev/
skills/apple-cicd-workflow/
skills/macos-auto-update/
skills/credentials-manager/
skills/logo-design/
skills/product-promo-video/
skills/deploy-with-frp/
```

## License

The skill is published without an open-source license grant. All rights are reserved unless the repository owner adds a license.
