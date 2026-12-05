"""Targeted mutation testing for BenchForge's five validated Click tasks."""
import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

MUTANTS = {
  1: ('types.py', [
    ('Ignore compilation flags', 're.compile(pattern, flags)', 're.compile(pattern)'),
    ('Bypass invalid input validation', 'if match is None:', 'if False:'),
    ('Disable partial matching', 'else self.pattern.search(text)', 'else self.pattern.fullmatch(text)')]),
  2: ('formatting.py', [
    ('Ignore ANSI-aware padding', 'widths[i] - term_len(value)', 'widths[i] - len(value)'),
    ('Remove column padding', 'columns.append(value + " " * padding)', 'columns.append(value)'),
    ('Ignore maximum width', 'if max_width is not None:', 'if False:')]),
  3: ('termui.py', [
    ('Remove cursor hiding', 'file.write("\\033[?25l")', 'file.write("")'),
    ('Remove cursor restoration', 'file.write("\\033[?25h")', 'file.write("")'),
    ('Ignore TTY checks', 'if not isatty(file):', 'if False:')]),
  4: ('decorators.py', [
    ('Incorrect default', 'kwargs.setdefault("default", False)', 'kwargs.setdefault("default", True)'),
    ('Disable flag behavior', 'kwargs.setdefault("is_flag", True)', 'kwargs["is_flag"] = False'),
    ('Ignore custom help', 'kwargs.setdefault("help", _("Perform a dry run without making modifications."))', 'kwargs["help"] = "Dry run"')]),
  5: ('testing.py', [
    ('Corrupt binary content', 'destination.write_bytes(content)', 'destination.write_bytes(b"")'),
    ('Disable nested directory creation', 'destination.parent.mkdir(parents=True, exist_ok=True)', 'destination.parent.mkdir(parents=False, exist_ok=True)'),
    ('Remove initialization-failure cleanup', 'shutil.rmtree(dt, ignore_errors=True)', 'pass')]),
}
SYMBOLS = ['Regex', 'format_table', 'hidden_cursor', 'dry_run_option', 'isolated_filesystem']

def run(args, cwd, env=None, timeout=120):
    return subprocess.run(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)

def checked(args, cwd):
    p = run(args, cwd)
    if p.returncode:
        raise RuntimeError(p.stdout)
    return p.stdout.strip()

def mutate(source, symbol, old, new):
    nodes = [n for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == symbol]
    if len(nodes) != 1:
        raise ValueError('Target symbol is not unique')
    node = nodes[0]
    lines = source.splitlines(keepends=True)
    section = ''.join(lines[node.lineno-1:node.end_lineno])
    if section.count(old) != 1:
        raise ValueError('Mutation anchor is not unique in target symbol')
    result = ''.join(lines[:node.lineno-1]) + section.replace(old,new,1) + ''.join(lines[node.end_lineno:])
    ast.parse(result)
    return result

def test(work, tests, output):
    output.mkdir(parents=True, exist_ok=True)
    xml = output / 'feature.xml'
    env = dict(os.environ, PYTHONPATH=str(work/'src'), PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    env.pop('PYTEST_ADDOPTS', None)
    try:
        p = run([sys.executable,'-m','pytest','-q',str(tests),'--junitxml='+str(xml)], work, env)
        (output/'feature.log').write_text(p.stdout)
        cases = list(ET.parse(xml).getroot().iter('testcase'))
        counts = dict(total=len(cases), failed=sum(c.find('failure') is not None for c in cases), errors=sum(c.find('error') is not None for c in cases), skipped=sum(c.find('skipped') is not None for c in cases))
        counts['passed'] = counts['total']-counts['failed']-counts['errors']-counts['skipped']
        return dict(exit_code=p.returncode, **counts)
    except (subprocess.TimeoutExpired, OSError, ET.ParseError) as e:
        return {'error':str(e)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    args=parser.parse_args(); root=args.root.resolve(); repo=root/'workspace/click'
    commit='cf19179e8e2fd54c601378cec9e0d21bb12b6fb1'
    if checked(['git','rev-parse','HEAD'],repo)!=commit or checked(['git','status','--porcelain'],repo):
        raise RuntimeError('Expected clean pinned Click repository')
    report=root/'reports/mutation'/str(time.time_ns()); report.mkdir(parents=True)
    results=[]; controls=[]
    for i,(filename,mutants) in MUTANTS.items():
        task=root/f'generated_tasks/task_{i:03}'
        with tempfile.TemporaryDirectory(prefix='benchforge-mut-') as tmp:
            work=Path(tmp)/'repo'
            checked(['git','clone','--quiet','--shared',str(repo),str(work)],root)
            checked(['git','checkout','--detach',commit],work)
            checked(['git','apply',str(task/'solution/solution.patch')],work)
            tests=Path(tmp)/'test_feature.py'; tests.write_bytes((task/'tests/test_feature.py').read_bytes())
            path=work/'src/click'/filename; original=path.read_text()
            control=test(work,tests,report/f'task_{i:03}_control'); controls.append({'task':i,**control})
            good=control.get('exit_code')==0 and control.get('total',0)>0 and control.get('passed')==control.get('total')
            for j,(description,old,new) in enumerate(mutants):
                mid=f'M{(i-1)*3+j+1:03}'; row={'id':mid,'task':f'task_{i:03}','description':description}
                try:
                    if not good:
                        row['status']='invalid'; row['reason']='Unmutated control failed'
                    else:
                        path.write_text(mutate(original,SYMBOLS[i-1],old,new))
                        # Remove cached bytecode so every mutant is imported afresh.
                        for cache in path.parent.rglob('*.pyc'):
                            cache.unlink()
                        evidence=test(work,tests,report/mid); row['evidence']=evidence
                        complete=evidence.get('total')==control['total'] and not evidence.get('errors') and not evidence.get('skipped')
                        if complete and evidence.get('exit_code')==1 and evidence.get('failed',0)>0:
                            row['status']='killed'
                        elif complete and evidence.get('exit_code')==0 and evidence.get('passed')==control['total']:
                            row['status']='survived'
                        else:
                            row['status']='invalid'
                except (ValueError,SyntaxError,OSError) as e:
                    row.update(status='invalid',reason=str(e))
                finally:
                    path.write_text(original)
                results.append(row); print(mid,description,':',row['status'],flush=True)
    counts={s:sum(r['status']==s for r in results) for s in ('killed','survived','invalid')}
    denominator=counts['killed']+counts['survived']; score=100*counts['killed']/denominator if denominator else None
    summary={'base_commit':commit,'method':'targeted source mutations; local pytest; not Harbor','controls':controls,'counts':counts,'mutation_score_percent':score,'mutants':results}
    for dest in (report/'summary.json',root/'reports/mutation/summary.json'):
        dest.write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'counts':counts,'mutation_score_percent':score,'report':str(report)},indent=2))
    return int(counts['invalid']>0)

if __name__=='__main__':
    sys.exit(main())
