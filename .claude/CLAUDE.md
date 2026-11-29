# AutomaticRecordDigitalizer

A DIY record changer that digitises a vinyl collection unattended. The repository holds the
design documents, an interactive concept model, and a parametric CadQuery model with a motion
planner and a collision checker. Nothing has been built yet.

## How changes reach main

**Never commit to `main`.** Every change — code, documents, configuration — goes through a pull
request on its own branch:

1. `git switch -c <topic-branch>` from an up-to-date `main`.
2. Commit the change there.
3. `git push -u origin <topic-branch>` and open the pull request (`gh pr create`).
4. **Switch back to `main` afterwards** (`git switch main`), so the working tree is never left
   sitting on a pushed topic branch.
5. **Once the pull request is merged on origin, delete the local branch.** Pull `main`, prune the
   remote-tracking refs, and delete with `-d`, which refuses anything not yet merged:

   ```sh
   git switch main && git pull --ff-only && git fetch --prune
   git branch -d <topic-branch>
   ```

   To clear every branch that has already been merged in one go:

   ```sh
   git branch --merged main | grep -v '^\*' | xargs -r git branch -d
   ```

   Never `-D`: a branch that `-d` refuses is one whose work has not reached `main`.

Wait for CI to pass on the pull request before asking for a merge.

## Checks

All three run in CI on every pull request, and all three must be clean before pushing:

```sh
ruff check .                         # Python, configured in ruff.toml
npx --yes markdownlint-cli2@0.23.2   # Markdown, configured in .markdownlint-cli2.yaml
python -m cad.check_collisions       # the full cycle, exit 1 on any intersection
```

markdownlint-cli2 0.23.2 needs Node 22. On a machine with an older Node, `npx` silently falls
back to nothing useful and an older pinned version lints against a smaller ruleset, which passes
locally and then fails in CI. Run it in a container instead, so the check matches the one that
gates the pull request:

```sh
docker run --rm -v "$PWD":/w -w /w node:22-slim npx --yes markdownlint-cli2@0.23.2
```

Renovate (`renovate.json5`) keeps the actions, the CAD requirements and the devcontainer image
current, on Monday mornings; its pull requests run the same checks as any other, and the Dependency
Dashboard issue lists what is pending. It does not move the Python and Node versions, which are
raised by hand. A CadQuery pull request changes `requirements.in` only: Renovate cannot rerun this
lock's compile command, so recompile the lock (below) on its branch before merging. Dependabot is
left only for security updates, a repository setting.

`cad/requirements.in` names what the CAD needs and `cad/requirements.txt` is the lock compiled from
it, every package pinned with its hashes, for Python 3.12 on Linux. CI and the devcontainer install
it wheels only, so no package's setup script runs. After changing `requirements.in`, recompile it
with pip-tools from the repository root. It hashes every platform's wheel of the large packages, so
a first run takes about 25 minutes and fills some 15 GB of `~/.cache/pip-tools`:

```sh
pip-compile --generate-hashes --allow-unsafe --pip-args "--only-binary :all:" \
  --output-file cad/requirements.txt cad/requirements.in
```

CI also runs the SonarCloud scan, configured in `sonar-project.properties`, with the `SONAR_TOKEN`
Actions secret. It skips pull requests from forks and from Dependabot, which do not get the token.
SonarCloud refuses a CI scan while its Automatic Analysis is on, so that stays off (Administration >
Analysis Method on sonarcloud.io).

Formatting is governed by `.editorconfig`: UTF-8, LF, a final newline, spaces not tabs, two-space
indentation everywhere except Python, which stays at the four spaces PEP 8 and ruff assume.

## Layout

- `README.md` — entry point; every design document is linked from it, and a new one has to be
  added to its table.
- `docs/01…08-*.md` — the design: specification, operating cycle, electronics and software,
  bill of materials, design decisions, open questions, status, assembly instructions.
- `cad/` — the CadQuery model, `kinematics.py` (poses and planner) and `check_collisions.py`;
  `cad/params.py` holds every dimension in millimetres and everything downstream follows it.
  See `cad/README.md`.
- `cad/export/` — generated STEP and STL files, committed at reviewed states. Regenerate them
  after changing `cad/params.py`.
- `docs/images/render-*.png` and `cycle-*.png` — views of the machine and animations of the cycle
  rendered from the CAD by `python -m cad.render` and `python -m cad.render --animate`; regenerate
  them with the exports, since the documents show them. An animation takes several minutes per
  size, so run the three sizes as parallel jobs.
- `cad-model.html` — WebGL viewer: the machine and the animated cycle, from `cad/export/web/`
  (`parts.glb`, every rigid body in its rest frame, and `scene.json`) plus `cad/cycle.json`. It
  defines no geometry and no dimension of its own. Regenerate with `python -m cad.export_web`
  after changing `cad/params.py`, and `python -m cad.kinematics > cad/cycle.json` after changing
  the planner, in the same breath as the STEP and STL exports. `cycle.json` is keyed by record
  size ("12", "10", "7") and the viewer plays whichever is selected.
- `concept-model.html` — standalone interactive 3D model of the full cycle. Its geometry is its
  own and predates the CAD corrections, so it is right about the sequence and wrong about
  dimensions.

## Working on the model

`cad/params.py` is the single source of dimensions; change numbers there rather than in the part
files. After any change to geometry or to the planner, run the collision checker and say what it
reported; CI runs it too, so a change that makes the machine hit itself cannot be merged. The
sweep runs the whole cycle with a 12" record and the size-dependent poses with a 10" and a 7",
takes about three minutes, and currently reports 1301 samples with 0 collisions.

The devcontainer (`.devcontainer/`) has CadQuery, ruff and markdownlint-cli2 installed.

## Documentation site

`.github/workflows/documentation.yml` builds `_config.yml` with GitHub Pages Jekyll, in the Primer
theme GitHub applies by default, and publishes it to
<https://drehtuer.github.io/AutomaticRecordDigitalizer/> when a `v*` release tag is pushed.

Publishing depends on one setting that is not in the repository: the `github-pages` environment
must have a deployment rule for the tag pattern `v*`. It allows the default branch only until
someone adds it, and then the build succeeds while the deploy is rejected with `Tag "v0.1.0" is
not allowed to deploy to github-pages due to environment protection rules`. The rule is in place
on this repository; a fork or a rebuilt repository needs it added again. The comment at the top
of the workflow has the `gh` command. There is no Gemfile and none is needed:
`actions/jekyll-build-pages` brings its own `github-pages` gem set. To preview the site locally,
build it in a throwaway container rather than adding gems to the repository. Use the
`github-pages` command, not plain `jekyll build`: only it applies the plugins GitHub adds on its
own (`jekyll-default-layout` among them), and without those the pages come out as bare HTML
fragments with no layout, which is not what the site looks like:

```sh
docker run --rm -v "$PWD":/srv -w /srv ruby:3.2-slim bash -c \
  'apt-get update -qq && apt-get install -y -qq build-essential git >/dev/null &&
   git config --global --add safe.directory /srv &&
   gem install bundler github-pages --no-document -q &&
   github-pages build --destination /srv/_site'
```
