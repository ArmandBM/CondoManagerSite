import pathlib, subprocess, sys, os, json, re, tempfile
from agent import normalized_title, open_model_prs
folder=pathlib.Path(sys.argv[1]); base=os.environ['BASE']; original=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()

model = os.environ['AI_MODEL']
run_id = os.environ['GITHUB_RUN_ID']
run_attempt = os.environ['GITHUB_RUN_ATTEMPT']
model_slug = re.sub(r'[^a-z0-9-]+', '-', model.lower()).strip('-')


def run(*a): subprocess.run(a,check=True)

run('git','config','user.name','technical-debt-agent[bot]'); run('git','config','user.email','technical-debt-agent[bot]@users.noreply.github.com')


for patch in sorted(folder.glob('*.patch')):
    key=patch.stem
    if not re.fullmatch('[0-9a-f]{12}',key): continue
    branch=f'technical-debt/{model_slug}/{key}-{run_id}-{run_attempt}'
    d=json.loads(patch.with_suffix('.json').read_text())
    # Reconfere apenas PRs abertos do mesmo modelo antes de publicar.
    open_prs = json.loads(subprocess.check_output(
        ['gh', 'pr', 'list', '--state', 'open', '--limit', '1000', '--json', 'title,state'], text=True))
    if len(open_prs) >= 1000:
        raise SystemExit('Limite de PRs abertos atingido; verifique a paginação')
    if any(pr['key'] == key or normalized_title(pr['title']) == normalized_title(d['title'])
           for pr in open_model_prs(open_prs, model)):
        print(f'[SKIP] PR aberto do mesmo modelo: {key}', flush=True)
        continue
    if subprocess.check_output(['git','ls-remote','--heads','origin',branch],text=True).strip():
        print(f'[SKIP] Branch desta tentativa já existe: {branch}', flush=True)
        continue
    run('git','switch','--detach',original); run('git','switch','-c',branch)
    run('git','apply','--index',str(patch))
    paths=subprocess.check_output(['git','diff','--cached','--name-only','-z'],text=True).split('\0')[:-1]
    if not paths or any(not p.endswith(('.py','.html','.css','.js','.md','.txt')) or p.startswith(('.github/','technical-debt-agent/','.git','AGENTS.md')) for p in paths): raise SystemExit('Forbidden patch')

    run('git','commit','-m',f'Technical debt {key}')
    run('git','push','origin',f'HEAD:refs/heads/{branch}')

    body='\n\n'.join(f'**{label}**\n{d[field]}' for label,field in [('Categoria','category'),('Evidências','evidence'),('Contexto','context'),('Impacto e necessidade','impact'),('Solução proposta','solution'),('Riscos','risk'),('Confiança','confidence'),('Função SQALE','formula'),('Teste sugerido','test')])
    body+=f'\n\nEsforço estimado: {d["minutes"]} minutos.\n\nValidação: compilação Python e comando de testes configurado concluídos com sucesso. Revisão humana obrigatória.\n\nID: {key}'

    run(
        'gh', 'pr', 'create',
        '--draft',
        '--base', base,
        '--head', branch,
        '--title', f'[TD-{key}] [{model}] ' + d['title'][:150],
        '--body', body
    )
