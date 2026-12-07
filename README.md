# BenchForge AI

**AI-assisted Coding Task Factory | Innodata AI Hackathon — Track 1**

**Team:** CrackInnoData  
**Team Leader:** Pawan Kumar  
**Team Member:** Mansi Surti

BenchForge AI transforms a pinned open-source repository into feature-development coding tasks with natural-language instructions, reference patches, executable tests, Docker environments and Harbor-compatible metadata. It combines model-assisted generation with deterministic validation, rejection feedback and mutation-driven test improvement.

## Results at a glance

| Metric | Result |
|---|---:|
| Curated tasks accepted | 5/5 |
| Feature tests passing with reference solutions | 29/29 |
| Feature tests failing on unmodified baseline | 29/29 |
| Minimum regression passes per Harbor run | 2,434 |
| Regression failures across final curated runs | 0 |
| Selected mutants killed | 15/15 |
| Selected mutation score | 100% |
| Separate fresh-generation experiment | 2/5 accepted (40%) |

The curated tasks include human-guided repairs. The fresh experiment is reported separately and is not evidence of fully autonomous 100% acceptance.

## Problem and approach

Producing reliable coding benchmarks requires more than generating plausible instructions and patches. Tasks must introduce meaningful new behavior, distinguish an unmodified repository from a correct solution, preserve existing functionality and provide reproducible evaluation evidence.

BenchForge AI addresses this through a pinned repository, structured feature ideation, targeted source edits, automated packaging, Harbor validation and bounded repair attempts. A separate mutation testing utility evaluates selected weaknesses in the feature tests.

## Architecture

```mermaid
flowchart LR
    A[Pinned repository] --> B[Signature-aware analysis]
    B --> C[Feature ideation]
    C --> D[Targeted patches and tests]
    D --> E[Harbor task packaging]
    E --> F[NOP and Oracle validation]
    F --> G[Accepted tasks]
    F --> H[Repair or reject]
    H --> D
    G --> I[Selected mutation testing]
    F --> J[Evidence reports]
    I --> J
    J --> K[Streamlit dashboard]
```

Mutation testing and human review are separate steps, not automatic requirements of every generation run.

## Repository baseline

- Upstream: [pallets/click](https://github.com/pallets/click)
- Release: `8.5.1`
- Full base commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- Upstream license: BSD-3-Clause
- Local baseline: 2,433 passed, 25 skipped, 1 xfailed and 31,000 deselected.
- Final container regression runs: 2,434 passed, 24 skipped, 1 xfailed and 31,000 deselected per run.

The local and container environments have slightly different skip outcomes. Deselected tests are not counted as passing tests.

## Five curated coding tasks

| Task | Feature | Feature tests | NOP | Oracle |
|---|---|---:|---:|---:|
| task_001 | Regular expression parameter type (`click.types.Regex`) | 6 | 0 | 1 |
| task_002 | ANSI-aware tabular output formatter (`format_table`) | 9 | 0 | 1 |
| task_003 | Terminal cursor visibility context manager (`hidden_cursor`) | 5 | 0 | 1 |
| task_004 | Dry-run command decorator (`dry_run_option`) | 3 | 0 | 1 |
| task_005 | Pre-populated files in `CliRunner.isolated_filesystem` | 6 | 0 | 1 |

These tasks cover parameter validation, text formatting, terminal state management, command decorators and filesystem test utilities. Task 005 extends an API deprecated upstream; this is a known limitation.

## Technology stack

Python 3.12, Git, Docker, Harbor 0.25.0, pytest 8.3.5, Streamlit 1.68.0, Plotly 7.2.0 and pandas 3.1.2. Generation experiments used Gemini through an OpenAI-compatible endpoint (`gemini-3.8-flash` as configured during the recorded runs). Model availability and quotas depend on the provider.

## Quick start

Use macOS or Linux with Python 3.12, Git and a running Docker daemon. Run untrusted generated code only in a dedicated disposable environment without sensitive mounts or credentials. The pipeline installs the pinned Click checkout into the active Python environment.

From the project root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
docker info
harbor --version
```

### Inspect and validate the bundled tasks

No model API key is needed for validation-only mode. Docker image builds and dependency installation may require network access.

```bash
python -u main.py --ref 8.5.1 --validate-only
```

This checks the baseline and runs NOP and Oracle validation for the five existing task packages. Review `reports/validation_summary.json` and the associated raw evidence. New runs update saved reports.

### Open the dashboard

```bash
python -m streamlit run dashboard/app.py
```

Visit <http://localhost:8501>. The six pages are Overview, Task Explorer, Validation, Mutation Lab, Experiments and Reports. The dashboard reads saved evidence; it is not a live job scheduler.

### Generate new tasks

Use a separate working copy to avoid replacing curated packages or their reports. Configure a compatible model endpoint using environment variables; never commit credentials.

```bash
export LLM_MODEL='YOUR_AVAILABLE_MODEL'
export LLM_BASE_URL='https://generativelanguage.googleapis.com/v1beta/openai'
export LLM_TIMEOUT=300
```

Set `LLM_API_KEY` securely in your shell or secret manager. For example, in Bash:

```bash
read -rs -p 'API key: ' LLM_API_KEY; echo
export LLM_API_KEY
```

Then run:

```bash
python -u main.py --ref 8.5.1 --generate-only --attempts 3
```

Inspect the generated instructions, patches, tests and Dockerfiles before executing them. Generation-only mode does not establish acceptance. Cached ideas and completed packages may be reused; use a fresh working copy without generated tasks or cached reports for an independent experiment.

After inspection, validate with `--validate-only`. Running without either mode flag enables generation and validation with bounded retries, and executes model-generated tests; use only in an appropriately isolated environment.

## Task package structure

```text
generated_tasks/task_001/
├── instruction.md
├── task.toml
├── environment/
│   └── Dockerfile
├── solution/
│   ├── solution.patch
│   └── solve.sh
└── tests/
    ├── test_feature.py
    ├── test.sh
    ├── fail_to_pass.json
    └── pass_to_pass.json
```

Each package records the upstream repository, full commit and license. The manifests enumerate individual pytest node IDs. The verifier executes the regression suite and feature module rather than directly selecting tests from these manifests.

## Validation and reward semantics

For an individual task:

```bash
harbor run -p generated_tasks/task_001 -a nop -k 1 -o reports/manual_nop --no-delete -y
harbor run -p generated_tasks/task_001 -a oracle -k 1 -o reports/manual_oracle --no-delete -y
```

NOP leaves the baseline unchanged; Oracle applies the reference solution. Acceptance requires NOP reward 0, Oracle reward 1, passing regression checks, all feature tests failing on NOP and all passing on Oracle, with no feature errors or skips.

For completed verification, reward is the fraction of feature tests passed if regression tests pass, otherwise zero. Infrastructure or collection errors produce no reward file and a null reward in verifier diagnostics. A deliberately malformed test demonstrated this failure path. Harbor may display an aggregate zero when a reward file is missing; inspect the underlying diagnostics.

The shared verifier writes JUnit XML, test logs, verification JSON and reward evidence. The `less` package is included in the task environments to support pager regression tests.

## Mutation-driven test quality

```bash
python scripts/mutation_testing.py
```

The utility applies reference patches to temporary local checkouts, verifies a passing control, introduces selected source mutations and reruns feature tests. A mutation is killed when valid feature tests detect the introduced defect. Invalid executions are tracked separately.

| Stage | Killed | Survived | Invalid | Score |
|---|---:|---:|---:|---:|
| Initial | 13 | 2 | 0 | 86.67% |
| After test improvements | 15 | 0 | 0 | 100% |

The surviving mutations exposed missing checks for regex compilation flags and ANSI-aware padding. Additional tests killed both, and the curated tasks were revalidated in Harbor. Mutation testing is local pytest evaluation of 15 selected mutants, not exhaustive defect coverage or a Docker-based mutation campaign.

## Fresh generation experiment

An isolated experiment produced five task packages after bounded retries and human-guided novelty and prompt corrections. Two passed Harbor acceptance and three were rejected.

| Experimental task | NOP reward | Oracle reward | Outcome |
|---|---:|---:|---|
| Custom filename replacement placeholder | 0 | 1 | Accepted |
| ProgressBar placeholder format | 0 | 1 | Accepted |
| Case-sensitive option parsing | 0 | 0.75 | Rejected |
| Hidden commands in CommandCollection | 1 | 1 | Rejected |
| HelpFormatter definition-list spacing | 0 | 0.8 | Rejected |

Rejections revealed an incorrect expected error message, tests that already passed on the baseline, and an incorrect help-output expectation. Earlier ideation also proposed behavior already present upstream. These failures motivated signature-aware analysis, clearer edit diagnostics and smaller exact search anchors.

For one observed generation retry, selected source context decreased from 70,698 to 21,467 characters (69.6%) and prompt tokens from 22,606 to 6,350 (71.9%). This is a single comparison after simultaneous prompt and context changes, not an aggregate benchmark or controlled causal estimate.

## Project layout and evidence

```text
BenchForge-AI/
├── main.py                  # Generation, packaging and validation
├── requirements.txt
├── dashboard/app.py         # Evidence dashboard
├── .streamlit/config.toml
├── generated_tasks/         # Five curated task packages
├── scripts/
│   ├── verifier_template.sh
│   └── mutation_testing.py
└── reports/                 # Recorded evaluation evidence
```

Key evidence:

- [Final validation summary](reports/final_validation_summary.json)
- [Latest validation summary](reports/validation_summary.json)
- [Initial mutation results](reports/mutation/before_improvement.json)
- [Improved mutation results](reports/mutation/after_improvement.json)
- [Fresh generation experiment](reports/fresh_generation_experiment/validation_summary.json)
- Per-task raw verifier logs and XML under `reports/task_*/`.

The upstream checkout under `workspace/` is recreated locally and excluded from Git.

## Limitations and responsible use

- The five curated tasks required human-guided test, solution and environment repairs; the independent experiment achieved 40% acceptance, also with human-guided generation corrections.
- Originality screening was preliminary, not an exhaustive semantic comparison against upstream features or open pull requests.
- Task 005 extends a deprecated API. Task complexity varies across the five features.
- Model outputs can contain redundant features, malformed JSON, invalid patch anchors or weak assertions. Provider rate limits and availability affect generation.
- The selected mutation score does not imply complete defect detection.
- Validation evidence applies to the pinned repository and recorded environment. Results may vary on other platforms or versions.
- Generated code is untrusted. Inspect it before execution, isolate workloads and keep API keys and sensitive files out of the repository.

## Team

**CrackInnoData** — Innodata AI Hackathon,**
**Track 1:** Coding Task Factory.
**Team Leader:** Pawan Kumar  
**Team Member:** Mansi Surti

Upstream Click remains subject to its BSD-3-Clause license. No separate project license is asserted here; preserve upstream notices and review redistribution terms before publishing.
