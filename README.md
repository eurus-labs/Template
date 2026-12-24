# Project name

> **Created from the eurus-labs template?** Work through this list, then delete this note:
>
> 1. Replace the title and the placeholder sections below.
> 2. Fill in **This Repository** at the end of [`AGENTS.md`](AGENTS.md): stack, validation commands,
>    default branch.
> 3. Add your build and test jobs under [`.github/workflows/`](.github/workflows/). The `commits`
>    workflow already checks pull request titles and commit messages.
> 4. Check the copyright line in [`LICENSE`](LICENSE).
> 5. If the repository will hold code, add the Clerk check: run `setup_repo.py` of the
>    `run-living-process` skill (living-process plugin,
>    [eurus-labs/Skills](https://github.com/eurus-labs/Skills)), where `<Skills>` is your checkout of it:
>
>    ```
>    python <Skills>/plugins/living-process/skills/run-living-process/scripts/setup_repo.py --root <repo>
>    ```
>
> Start a repository with Copier, not with "Use this template", which cannot take later changes:
>
> ```sh
> python -m pip install --upgrade copier
> copier copy gh:eurus-labs/Template my-project   # a new repository; commit it
> copier update                                   # later, on a clean branch
> git diff --check                                # must print nothing
> ```
>
> `copier update` merges `AGENTS.md`, the `commits` workflow and other shared files with your changes.
> `README.md`, `CHANGELOG.md`, `LICENSE`, `.gitignore` and `.livingprocess/model-choice.md` are written
> once and then yours; if you delete one, the next update brings it back.
> Check `git status` for deleted files too: an update removes a shared file that Template deleted,
> without a conflict, even if you had edited it.
>
> In Template itself, a change reaches projects only after a new `vX.Y.Z` tag on `main`.
>
> Issue forms, the pull request template, `CONTRIBUTING.md` and `SECURITY.md` come from the
> organization's [.github](https://github.com/eurus-labs/.github) repository. Add your own only when this
> project needs something different.

One sentence: what this project does, and for whom.

## Use

How to install and run it.

## Develop

The commands to run before opening a pull request: lint, test, build.

## License

[MIT](LICENSE)
