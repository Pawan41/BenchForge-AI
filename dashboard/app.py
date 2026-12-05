import io
import json
import zipfile
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / 'reports'
TASKS = ROOT / 'generated_tasks'
EXP = REPORTS / 'fresh_generation_experiment'
st.set_page_config(page_title='BenchForge AI', page_icon='⚒', layout='wide')
st.markdown('''<style>
.block-container {padding-top:2.4rem; padding-bottom:2rem;}
[data-testid="stMetric"] {background:#172033;border:1px solid #334155;border-radius:12px;padding:16px;}
[data-testid="stMetricValue"] {color:#A5B4FC;}
[data-testid="stSidebar"] {border-right:1px solid #334155;}
</style>''', unsafe_allow_html=True)

def load(path, default):
    try: return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        st.warning(f'Cannot load {path.name}: {exc}')
        return default

def download(path):
    if path.is_file():
        st.download_button(f'Download {path.name}', path.read_bytes(), file_name=path.name, key=str(path))

def records(data, ideas):
    result=[]
    for item in data:
        n=item.get('details',{}).get('nop',{}); o=item.get('details',{}).get('oracle',{})
        f=o.get('feature',{}); nf=n.get('feature',{})
        idx=int(item['task'].split('_')[-1])-1
        title=ideas[idx].get('title',item['task']) if 0<=idx<len(ideas) else item['task']
        result.append({'Task':item['task'],'Feature':title,'Status':'Accepted' if item.get('validated') else 'Rejected','NOP reward':n.get('reward'),'Oracle reward':o.get('reward'),'NOP seconds':n.get('seconds'),'Oracle seconds':o.get('seconds'),'Passed':f.get('passed',0),'Total':f.get('total',0),'NOP failed':nf.get('failed',0),'Regression evidence':bool(n.get('regression_evidence') and o.get('regression_evidence')),'Regression passed':o.get('regression_counts',{}).get('passed'),'Regression failed':o.get('regression_counts',{}).get('failed')})
    return result

def table(rows):
    if not rows: st.warning('No validation records available.'); return
    df=pd.DataFrame(rows)
    st.dataframe(df.style.map(lambda v: 'color:#34D399;font-weight:bold' if v=='Accepted' else 'color:#FB7185;font-weight:bold',subset=['Status']),hide_index=True,width='stretch')

def rewards(rows):
    if not rows:return
    df=pd.DataFrame(rows).melt(id_vars=['Task'],value_vars=['NOP reward','Oracle reward'],var_name='Agent',value_name='Reward')
    fig=px.scatter(df,x='Task',y='Reward',color='Agent',symbol='Agent',text='Reward',color_discrete_map={'NOP reward':'#94A3B8','Oracle reward':'#34D399'},title='Reward separation',range_y=[-.15,1.18])
    fig.update_traces(marker_size=15,textposition='top center'); fig.update_layout(height=320,legend_title_text='')
    st.plotly_chart(fig,width='stretch')

validation=load(REPORTS/'validation_summary.json',[])
ideas=load(REPORTS/'ideas.json',[])
mutation=load(REPORTS/'mutation/summary.json',{})
before=load(REPORTS/'mutation/before_improvement.json',{})
folders=sorted(p for p in TASKS.glob('task_*') if p.is_dir())
rows=records(validation,ideas); score=mutation.get('mutation_score_percent'); accepted=sum(r['Status']=='Accepted' for r in rows)
commit_file=REPORTS/'base_commit.txt'; commit=commit_file.read_text().strip() if commit_file.exists() else 'Unavailable'
st.sidebar.title('⚒ BenchForge AI'); st.sidebar.caption('CRACKINNODATA · TRACK 01')
page=st.sidebar.radio('Workspace',['Overview','Task Explorer','Validation','Mutation Lab','Experiments','Reports'])
st.sidebar.button('Refresh reports'); st.sidebar.divider(); st.sidebar.caption('Repository: pallets/click · Click 8.5.1'); st.sidebar.code(commit[:12],language=None)
with st.sidebar.expander('Full base commit'): st.code(commit,language=None)
st.sidebar.caption('Harbor 0.25.0 · Saved evidence')
st.title('BenchForge AI'); st.caption('AI-assisted coding task factory | Innodata AI Hackathon | Team CrackInnoData')
if page=='Overview':
    st.subheader('Curated submission tasks')
    cols=st.columns(3)
    cols[0].metric('Generated tasks',len(folders)); cols[1].metric('Validated tasks',f'{accepted}/{len(rows)}' if rows else 'N/A'); cols[2].metric('Oracle feature tests',f"{sum(r['Passed'] for r in rows)}/{sum(r['Total'] for r in rows)}" if rows else 'N/A')
    cols=st.columns(3); cols[0].metric('Selected mutation score',f'{score:.2f}%' if score is not None else 'N/A')
    counts=[r.get('details',{}).get(a,{}).get('regression_counts',{}) for r in validation for a in ('nop','oracle')]
    complete=bool(counts) and all('passed' in c and 'failed' in c for c in counts)
    cols[1].metric('Min. regression passes / run',f"{min(c['passed'] for c in counts):,}" if complete else 'N/A'); cols[2].metric('Regression failures (all runs)',sum(c['failed'] for c in counts) if complete else 'N/A')
    st.subheader('Pipeline architecture')
    st.graphviz_chart('digraph { rankdir=LR; graph [bgcolor="transparent"]; node [shape=box style="rounded,filled" fillcolor="#172033" fontcolor="white" color="#64748b"]; edge [color="#818cf8"]; "Pinned repo" -> "Feature ideas" -> "Patch + tests" -> "Harbor validation" -> "Accepted tasks"; "Harbor validation" -> "Repair / reject"; "Repair / reject" -> "Patch + tests"; "Accepted tasks" -> "Mutation testing"; }')
    st.subheader('Task validation overview'); table(rows); rewards(rows)
    st.caption('Curated tasks include human-guided repairs. Metrics reflect saved reports, not live jobs. See Experiments for fresh generation results.')
elif page=='Task Explorer':
    if not folders: st.warning('No generated tasks found.')
    else:
        task=st.selectbox('Select task',folders,format_func=lambda p:p.name+' — '+(ideas[int(p.name.split('_')[-1])-1].get('title','') if 0<int(p.name.split('_')[-1])<=len(ideas) else ''))
        idx=int(task.name.split('_')[-1])-1; idea=ideas[idx] if 0<=idx<len(ideas) else {}
        st.subheader(idea.get('title',task.name)); st.write(idea.get('behavior','')); st.caption('Original generated acceptance criteria; final instruction may include refinements.')
        for criterion in idea.get('acceptance_criteria',[]): st.markdown('- '+criterion)
        files=['instruction.md','solution/solution.patch','solution/solve.sh','tests/test_feature.py','tests/test.sh','tests/fail_to_pass.json','tests/pass_to_pass.json','environment/Dockerfile','task.toml']
        p=task/st.selectbox('Inspect artifact',files)
        if p.is_file(): st.code(p.read_text(),language={'.py':'python','.patch':'diff','.json':'json','.toml':'toml','.sh':'bash','.md':'markdown'}.get(p.suffix,'text'))
        else: st.warning('Artifact not found.')
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(task.rglob('*')):
                if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts and not p.name.startswith('.'): z.write(p,p.relative_to(task.parent))
        st.download_button('Download task ZIP',buffer.getvalue(),file_name=task.name+'.zip',mime='application/zip')
elif page=='Validation':
    st.subheader('Harbor acceptance validation'); st.caption('Required: NOP = 0, Oracle = 1, regression checks successful.'); table(rows); rewards(rows)
    if rows:
        df=pd.DataFrame(rows)
        st.plotly_chart(px.bar(df,x='Task',y=['NOP seconds','Oracle seconds'],barmode='group',title='Execution time (seconds)'),width='stretch')
        st.plotly_chart(px.bar(df,x='Task',y=['Passed','Total'],barmode='group',title='Oracle feature tests'),width='stretch')
        task=st.selectbox('Inspect verifier evidence',[i['task'] for i in validation]); item=next(i for i in validation if i['task']==task); st.json(item.get('details',{}))
    download(REPORTS/'validation_summary.json')
elif page=='Mutation Lab':
    st.subheader('Mutation-driven test improvement'); counts=mutation.get('counts',{}); cols=st.columns(4)
    for col,key in zip(cols,['killed','survived','invalid']): col.metric(key.title(),counts.get(key,'N/A'))
    cols[3].metric('Mutation score',f'{score:.2f}%' if score is not None else 'N/A')
    comparison=[{'Stage':name,'Score':data['mutation_score_percent']} for name,data in [('Initial',before),('Improved',mutation)] if 'mutation_score_percent' in data]
    if comparison: st.plotly_chart(px.bar(pd.DataFrame(comparison),x='Stage',y='Score',text='Score',range_y=[0,110],title='Selected mutation score (%)',color='Stage',color_discrete_sequence=['#818CF8','#34D399']),width='stretch')
    mutants=mutation.get('mutants',[])
    if mutants:
        status=st.selectbox('Filter status',['All','killed','survived','invalid']); st.dataframe(pd.DataFrame([{'ID':m['id'],'Task':m['task'],'Mutation':m['description'],'Status':m['status'],'Failed tests':m.get('evidence',{}).get('failed')} for m in mutants if status=='All' or m['status']==status]),hide_index=True,width='stretch')
    st.caption(mutation.get('method','Method unavailable')+' | Selected mutants only; not exhaustive defect coverage.')
elif page=='Experiments':
    st.subheader('Fresh generation experiment'); st.caption('Separate experimental batch; human-guided novelty screening and prompt refinement.')
    data=load(EXP/'validation_summary.json',[]); expideas=load(EXP/'ideas.json',[]); er=records(data,expideas); ok=sum(r['Status']=='Accepted' for r in er)
    cols=st.columns(3); cols[0].metric('Evaluated tasks',len(er)); cols[1].metric('Accepted',f'{ok}/{len(er)}' if er else 'N/A'); cols[2].metric('Validation rate',f'{100*ok/len(er):.0f}%' if er else 'N/A')
    table(er); rewards(er)
    if er:
        st.subheader('Recorded failure analysis')
        for task,reason in [('task_003','Oracle assertion expected different error punctuation; default behavior test also needs redesign.'),('task_004','All feature tests passed on baseline: novelty or test discrimination insufficient.'),('task_005','Oracle assertion omitted the TEXT metavar in help output.')]:
            if any(r['Task']==task and r['Status']=='Rejected' for r in er): st.markdown(f'**{task}** — {reason}')
        st.subheader('Measured context optimization'); st.caption('Single Task 001 comparison from the December 5 terminal logs; not a batch average.')
        a,b=st.columns(2); a.metric('Source context characters','21,467','−69.6% vs 70,698',delta_color='inverse'); b.metric('API prompt tokens','6,350','−71.9% vs 22,606',delta_color='inverse')
        task=st.selectbox('Experimental verifier logs',[i['task'] for i in data]); item=next(i for i in data if i['task']==task)
        report=(EXP/item.get('report','')).resolve()
        if report.is_relative_to(EXP.resolve()) and report.is_dir():
            for p in sorted(report.rglob('feature.log')):
                with st.expander(str(p.relative_to(report))): st.code(p.read_text()[-12000:])
    download(EXP/'validation_summary.json')
else:
    st.subheader('Evidence and reproducibility')
    for name in ['ideas.json','summary.json','validation_summary.json','final_validation_summary.json','baseline.log','mutation/before_improvement.json','mutation/after_improvement.json','mutation/summary.json','fresh_generation_experiment/validation_summary.json','fresh_generation_experiment/summary.json']:
        download(REPORTS/name)
    st.markdown('**Known limitations:** Preliminary originality screening; Task 005 extends a deprecated API; curated tasks required manual repairs; fresh experiment accepted 2/5 tasks after guided ideation; selected local mutation tests are not exhaustive; dashboard displays saved evidence.')
    if (REPORTS/'baseline.log').exists():
        with st.expander('Baseline test log'): st.code((REPORTS/'baseline.log').read_text())
