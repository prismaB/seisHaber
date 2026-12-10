# Git Workflow

## Branches

main: verified stable releases
develop: integrated development baseline

## Task branches

docs/architecture
feature/core
feature/mysql-storage
feature/source-cloudflare
feature/source-github
feature/source-hackernews
feature/inspection
feature/scheduler
feature/docker

Create branches only when their tasks begin.

## Rules

- Branch from the latest approved develop baseline.
- Integrate shared contracts before dependent modules.
- Use Git Worktree for parallel tasks when useful.
- Keep each task focused on its own module.
- Review diffs and run relevant tests before integration.
- Never force-push or rewrite shared history.
- Never push or merge without authorization.

## Commit examples

feat(cloudflare): implement RSS collection
fix(github): handle pagination errors
test(storage): verify duplicate constraints
docs(architecture): define collector contract
