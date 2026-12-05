import argparse, json, os, pathlib, subprocess, tempfile, shutil, urllib.request, re, sys
import ast, time, urllib.error, socket, hashlib
import xml.etree.ElementTree as ET
from datetime import datetime
P=pathlib.Path

def run(*args,cwd=None,check=True):
    return subprocess.run(args,cwd=cwd,check=check,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)

def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def ask(prompt, max_tokens=16384, retries=3):
    url = os.getenv('LLM_BASE_URL', 'https://api.openai.com/v1').rstrip('/') + '/chat/completions'
    payload = {'model': os.environ['LLM_MODEL'], 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.3, 'max_tokens': max_tokens}
    if 'generativelanguage.googleapis.com' in url:
        payload['reasoning_effort'] = 'low'
    timeout = int(os.getenv('LLM_TIMEOUT', '180'))
    for attempt in range(1, retries + 1):
        start = time.monotonic()
        log(f"API request {attempt}/{retries}: {payload['model']}, {len(prompt):,} characters, max_tokens={max_tokens}")
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer ' + os.environ['LLM_API_KEY'], 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = json.load(response)
                log(f"Token usage: {data.get('usage', {})}")
                choice = data['choices'][0]
            if choice.get('finish_reason') == 'length':
                raise ValueError('Response exceeded token limit; reduce feature scope')
            content = (choice['message']['content'] or '').strip()
            if content.startswith('```'):
                content = re.sub(r'^```(?:json)?\s*|\s*```$', '', content)
            result = json.loads(content)
            log(f'API response received in {time.monotonic()-start:.1f}s')
            return result
        except urllib.error.HTTPError as e:
            log(f'HTTP error {e.code}')
            if e.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, socket.timeout, ValueError, KeyError, IndexError) as e:
            log(f'API response failed: {type(e).__name__}: {e}')
        if attempt < retries:
            delay = 15 * attempt
            log(f'Retrying in {delay}s')
            time.sleep(delay)
    raise RuntimeError('API request failed after all retries')


def repository_overview(repo):
    sections = []

    def signature(node):
        args = ast.unparse(node.args)
        returns = (
            f" -> {ast.unparse(node.returns)}"
            if node.returns is not None else ""
        )
        return f"{node.name}({args}){returns}"

    for path in sorted((repo / 'src/click').glob('*.py')):
        tree = ast.parse(path.read_text())
        lines = [f'FILE: {path.relative_to(repo)}']

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                lines.append(f'  Class: {node.name}')

                for method in node.body:
                    if isinstance(
                        method,
                        (ast.FunctionDef, ast.AsyncFunctionDef)
                    ):
                        lines.append(
                            f'    Method: {signature(method)}'
                        )

            elif isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                lines.append(
                    f'  Function: {signature(node)}'
                )

        sections.append('\n'.join(lines))

    return '\n\n'.join(sections)


def feature_context(repo, idea):
    names = idea.get('source_files', [])
    if not isinstance(names, list) or not 1 <= len(names) <= 2 or len(set(names)) != len(names):
        raise ValueError('Expected one or two distinct source files')
    sections = []
    for name in names:
        if not re.fullmatch(r'src/click/[A-Za-z_]+\.py', name) or not (repo/name).is_file():
            raise ValueError(f'Invalid source file: {name}')
        sections.append(f'FILE: {name}\n{(repo/name).read_text()}')
    return 'SELECTED SOURCE FILES:\n' + '\n\n'.join(sections)

def put(path,s):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(s)

def apply_edits(work, idea, edits):
    if not isinstance(edits, list) or not 1 <= len(edits) <= 20:
        raise ValueError('Expected 1 to 20 targeted edits')
    changed = set()
    for edit in edits:
        name, old, new = edit['path'], edit['old'], edit['new']
        if name not in idea['source_files'] or not re.fullmatch(r'src/click/[A-Za-z_]+\.py', name) or not (work/name).is_file():
            raise ValueError('Invalid source path: '+name)
        if not isinstance(old, str):
            raise ValueError(f'Invalid edit in {name}: old must be a string')
        if not isinstance(new, str):
            raise ValueError(f'Invalid edit in {name}: new must be a string')
        if not old:
            raise ValueError(f'Invalid edit in {name}: empty search anchor')
        if old == new:
            raise ValueError(
                f'Invalid edit in {name}: old and new are identical. '
                'Check whether the requested feature already exists. '
                f'Anchor: {old[:300]!r}'
            )
        content = (work/name).read_text()
        if content.count(old) != 1:
            raise ValueError(f'Edit anchor must match exactly once in {name}: {old[:300]!r}')
        put(work/name, content.replace(old, new, 1))
        changed.add(name)
    for name in changed:
        ast.parse((work/name).read_text())


def package(out,repo,commit,idea,context):
    prompt = ('Return JSON only with keys instruction (string), edits (array of objects with path, old, new strings), and test (complete pytest module). '
              'Implement the feature using small targeted edits, NOT complete source files. Each old string must be copied verbatim from the selected source, including indentation, and occur exactly once. '
              'Each new string replaces that anchor. Apply edits in listed order. Use short unique anchors of preferably 1 to 8 lines. Do not replace entire functions or large docstrings. Avoid Unicode characters in search anchors when possible. Copy every old string exactly from the supplied source. Use separate edits for signatures and function bodies. Never include unchanged code as a separate edit. Preserve all unrelated code. '
              'Keep the feature small. Do not modify existing tests. All feature tests must fail on baseline and pass with implementation. Import new symbols inside individual tests, not at module scope. Avoid generic exception assertions that also pass when the API is missing. Avoid deprecated APIs. Specify all tested behavior in instruction.md. No network or credentials in tests. '
              'Feature: '+json.dumps(idea)+'\nRepository context:\n'+context)
    spec = ask(prompt, max_tokens=16384)
    ast.parse(spec['test'])
    if not isinstance(spec['instruction'], str) or not spec['instruction'].strip():
        raise ValueError('Missing instruction')
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)/'repo'; run('git','clone','--quiet','--shared',str(repo),str(work)); run('git','checkout','--detach',commit,cwd=work)
        apply_edits(work, idea, spec['edits'])
        patch=run('git','diff','--binary',cwd=work).stdout
        if not patch.strip(): raise ValueError('Empty patch')
        run('git','diff','--check',cwd=work)
        put(P(tmp)/'check.patch',patch)
        run('git','reset','--hard',commit,cwd=work)
        run('git','apply','--check',str(P(tmp)/'check.patch'),cwd=work)
    put(out/'instruction.md',spec['instruction']+'\nWork in /app. Preserve existing behavior and tests.\n')
    put(out/'solution/solution.patch',patch)
    put(out/'solution/solve.sh','#!/bin/bash\nset -eu\ncd /app\ngit apply /solution/solution.patch\n')
    put(out/'environment/Dockerfile',f'''FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git less && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/pallets/click.git /app && cd /app && git checkout {commit}
WORKDIR /app
RUN pip install -e . pytest==8.3.5
''')
    ast.parse(spec['test'])
    put(out/'tests/test_feature.py',spec['test'])
    feature_tree = ast.parse(spec['test'])
    feature_ids = [
        f'test_feature.py::{node.name}'
        for node in feature_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name.startswith('test_')
    ]

    if not feature_ids:
        raise ValueError('No feature tests found')

    collection = run(
        sys.executable, '-m', 'pytest',
        '--collect-only', '-q', 'tests',
        cwd=repo
    ).stdout

    regression_ids = [
        line.strip()
        for line in collection.splitlines()
        if line.startswith('tests/') and '::' in line
    ]

    if not regression_ids:
        raise ValueError('No regression tests collected')

    if len(regression_ids) != len(set(regression_ids)):
        raise ValueError('Duplicate regression test identifiers')

    put(
        out/'tests/fail_to_pass.json',
        json.dumps(feature_ids, indent=2)+'\n'
    )
    put(
        out/'tests/pass_to_pass.json',
        json.dumps(regression_ids, indent=2)+'\n'
    )

    verifier_template = (
        P(__file__).resolve().parent
        / 'scripts'
        / 'verifier_template.sh'
    )

    put(out/'tests/test.sh', verifier_template.read_text())

    put(out/'task.toml',f'''version = "1.0"
[metadata]
repository = "https://github.com/pallets/click"
base_commit = "{commit}"
license = "BSD-3-Clause"
[verifier]
timeout_sec = 300
[agent]
timeout_sec = 600
[environment]
build_timeout_sec = 600
cpus = 2
memory_mb = 4096
storage_mb = 10240
''')
    for p in [out/'tests/test.sh',out/'solution/solve.sh']: p.chmod(0o755)

def xml_counts(path):
    cases=list(ET.parse(path).getroot().iter('testcase'))
    counts={'total':len(cases),'passed':0,'failed':0,'errors':0,'skipped':0}
    for case in cases:
        key=next((label for tag,label in [('error','errors'),('failure','failed'),('skipped','skipped')] if case.find(tag) is not None),'passed')
        counts[key]+=1
    return counts


def validate(task,report):
    result={}
    for agent,expected in [('nop',0.0),('oracle',1.0)]:
        start=time.monotonic()
        log(f'Running Harbor {agent} for {task.name}')
        dest=report/agent; dest.mkdir(parents=True,exist_ok=True)
        proc=run('harbor','run','-p',str(task),'-a',agent,'-k','1','-o',str(dest),'--no-delete','-y',check=False)
        put(report/(agent+'.log'),proc.stdout)
        entry={'exit_code':proc.returncode,'accepted':False,'seconds':round(time.monotonic()-start,2)}
        try:
            rewards=list(dest.rglob('reward.txt'))
            if len(rewards)!=1: raise ValueError('Expected exactly one reward file')
            verifier=rewards[0].parent
            reward=float(rewards[0].read_text())
            feature=xml_counts(verifier/'feature.xml')
            regression_text=(verifier/'regression.log').read_text()
            regression=bool(re.search(r'\b[1-9]\d* passed\b',regression_text)) and not re.search(r'\b[1-9]\d* (failed|errors?)\b',regression_text)
            if (verifier/'regression.xml').exists():
                rc=xml_counts(verifier/'regression.xml')
                regression=regression and rc['passed']>0 and rc['failed']==rc['errors']==0
                entry['regression_counts']=rc
            entry.update(reward=reward,feature=feature,regression_evidence=regression)
            target='failed' if agent=='nop' else 'passed'
            entry['accepted']=bool(proc.returncode==0 and reward==expected and regression and feature['total']>0 and feature[target]==feature['total'])
        except (OSError,ValueError,ET.ParseError) as exc:
            entry['error']=str(exc)
        result[agent]=entry
    put(report/'result.json',json.dumps(result,indent=2))
    return all(x['accepted'] for x in result.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ref', required=True)
    parser.add_argument('--attempts', type=int, default=3)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--generate-only', action='store_true')
    mode.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    if args.attempts < 1:
        parser.error('--attempts must be positive')
    root = P.cwd()
    repo = root/'workspace/click'
    reports = root/'reports'
    tasks_dir = root/'generated_tasks'
    for directory in (repo.parent, reports, tasks_dir):
        directory.mkdir(parents=True, exist_ok=True)
    log('BenchForge AI V4 - Coding Task Factory')
    if not repo.exists():
        log('Cloning Click repository')
        run('git', 'clone', 'https://github.com/pallets/click.git', str(repo))
    if run('git', 'status', '--porcelain', cwd=repo).stdout.strip():
        raise RuntimeError('Repository must be clean')
    log(f'Checking out {args.ref}')
    run('git', 'checkout', '--detach', args.ref, cwd=repo)
    commit = run('git', 'rev-parse', 'HEAD', cwd=repo).stdout.strip()
    log(f'Base commit: {commit}')
    log('Installing baseline dependencies')
    run(sys.executable, '-m', 'pip', 'install', '-e', str(repo), 'pytest==8.3.5')
    deps = run(sys.executable, '-m', 'pip', 'check', check=False)
    if deps.returncode:
        raise RuntimeError(deps.stdout)
    log('Running baseline tests')
    baseline = run(sys.executable, '-m', 'pytest', '-q', cwd=repo, check=False)
    put(reports/'baseline.log', baseline.stdout)
    if baseline.returncode:
        raise RuntimeError('Baseline tests failed; inspect reports/baseline.log')
    log(baseline.stdout.strip().splitlines()[-1])
    if args.validate_only:
        tasks = [tasks_dir/f'task_{i:03}' for i in range(1, 6)]
        for task in tasks:
            if not (task/'task.toml').is_file() or f'base_commit = "{commit}"' not in (task/'task.toml').read_text():
                raise RuntimeError(f'Missing task or commit mismatch: {task.name}')
        summary = []
        for task in tasks:
            report = reports/task.name/f'validation_{time.time_ns()}'
            try:
                accepted = validate(task, report)
            except Exception as e:
                put(report/'error.txt', str(e))
                log(f'Validation error: {e}')
                accepted = False
            summary.append({'task': task.name, 'validated': accepted, 'report': str(report.relative_to(root)), 'details': json.loads((report/'result.json').read_text()) if (report/'result.json').exists() else {}})
            put(reports/'validation_summary.json', json.dumps(summary, indent=2))
            log(f'{task.name}: validated={accepted}')
        return 0 if all(x['validated'] for x in summary) else 1
    context = repository_overview(repo)
    log(f'Repository overview: {len(context):,} characters')
    ideas_file = reports/'ideas.json'
    commit_file = reports/'base_commit.txt'
    if ideas_file.exists() and commit_file.exists() and commit_file.read_text().strip() == commit:
        log('Loading saved feature ideas')
        ideas = json.loads(ideas_file.read_text())
    else:
        log('Generating five distinct feature ideas')
        ideas = ask('Return JSON array of exactly five objects with title, behavior, acceptance_criteria, source_files. source_files must list one or two existing src/click/*.py paths needed for the feature. Propose five substantively different small new Click features, not bug fixes or existing functionality. Avoid large modules where possible. Upstream novelty requires human verification. Repository overview:\n'+context, max_tokens=16384)
    if not isinstance(ideas, list) or len(ideas) != 5 or len({x['title'].casefold() for x in ideas}) != 5:
        raise ValueError('Expected five distinct ideas')
    for idea in ideas:
        feature_context(repo, idea)
    put(ideas_file, json.dumps(ideas, indent=2))
    put(commit_file, commit)
    log('Five feature ideas saved')
    summary = []
    for i, idea in enumerate(ideas, 1):
        task = tasks_dir/f'task_{i:03}'
        fingerprint = hashlib.sha256(json.dumps([commit, idea], sort_keys=True).encode()).hexdigest()
        checkpoint = task/'.generation_complete'
        generated = accepted = False
        feedback = ''
        log(f'Task {i}/5: {idea["title"]}')
        for j in range(1, args.attempts+1):
            report = reports/task.name/f'attempt_{time.time_ns()}'
            report.mkdir(parents=True, exist_ok=True)
            try:
                required = ['task.toml', 'instruction.md', 'solution/solution.patch', 'solution/solve.sh', 'tests/test_feature.py', 'tests/test.sh', 'tests/fail_to_pass.json', 'tests/pass_to_pass.json', 'environment/Dockerfile']
                reusable = checkpoint.is_file() and checkpoint.read_text() == fingerprint and all((task/p).is_file() for p in required) and not feedback
                if reusable:
                    log('Reusing completed checkpoint')
                else:
                    log(f'Generating task (attempt {j}/{args.attempts})')
                    selected = feature_context(repo, idea)
                    log(f'Feature context: {len(selected):,} characters')
                    # Stage output before replacing an existing task.
                    with tempfile.TemporaryDirectory(dir=tasks_dir) as tmp:
                        staged = P(tmp)/'task'
                        package(staged, repo, commit, {**idea, 'previous_failure': feedback}, selected)
                        put(staged/'.generation_complete', fingerprint)
                        if task.exists():
                            shutil.rmtree(task)
                        staged.rename(task)
                generated = True
                log(f'{task.name} generated successfully')
                if args.generate_only:
                    break
                accepted = validate(task, report)
                if accepted:
                    log('Validation passed')
                    break
                feedback = (report/'result.json').read_text()+'\n'+'\n'.join(p.read_text()[-4000:] for p in report.rglob('*.log') if p.name in ('feature.log','regression.log','nop.log','oracle.log'))
                log('Validation failed; retrying')
            except Exception as e:
                feedback = str(e)
                put(report/'error.txt', feedback)
                log(f'ERROR: {feedback}')
                if j < args.attempts:
                    time.sleep(10)
        summary.append({'task': task.name, 'idea': idea, 'generated': generated, 'validated': accepted, 'generation_only': args.generate_only})
        put(reports/'summary.json', json.dumps(summary, indent=2))
    generated_count = sum(x['generated'] for x in summary)
    validated_count = sum(x['validated'] for x in summary)
    log(f'Generated tasks: {generated_count}/5; validated tasks: {validated_count}/5')
    log('Tasks: generated_tasks/; reports: reports/')
    return 0 if (generated_count if args.generate_only else validated_count) == 5 else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log('Interrupted; completed checkpoints retained')
        sys.exit(130)
