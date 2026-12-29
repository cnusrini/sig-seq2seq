# Development workflow

- Develop and commit changes on a feature branch. The initial working branch is
  `feature/development`.
- Run the checks appropriate to the change before merging the feature branch
  into `dev`.
- Use `dev` as the integration branch; do not develop directly on `dev` or `main`.
- The repository owner merges `dev` into `main`. Do not merge into or push to
  `main` unless the owner explicitly requests it.
- Follow `CONTRIBUTING.md` for code quality and validation requirements.
