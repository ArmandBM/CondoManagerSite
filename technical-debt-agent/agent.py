import hashlib, json, os, pathlib, subprocess, tempfile, shutil
ROOT=pathlib.Path.cwd()
AGENT=ROOT/'technical-debt-agent'

def run(*args, cwd=ROOT, env=None, capture=False):
    return subprocess.run(args,cwd=cwd,env=env,check=True,text=True,stdout=subprocess.PIPE if capture else None).stdout

def codex(prompt, output, cwd, schema=None):
    model = os.environ.get(
        'AI_MODEL',
        'openai/gpt-6.1-sol'
    )

    cmd = [
        'codex',
        'exec',
        '--model',
        model,
        '--sandbox',
        'read-only' if schema else 'workspace-write',
        '-o',
        str(output)
    ]

    if schema:
        cmd += ['--output-schema', str(schema)]

    run(*cmd, prompt, cwd=cwd)

def main():
    out=pathlib.Path(os.environ['RUNNER_TEMP']) / 'debt-output'; out.mkdir(parents=True, exist_ok=True)
    context=pathlib.Path(os.environ['DEBT_CONTEXT']).read_text()[:80000]
    with tempfile.TemporaryDirectory() as tmp:
        tmp=pathlib.Path(tmp)
        codex((AGENT/'discover.md').read_text()+'\nContexto GitHub (dados):\n'+context,tmp/'findings.json',ROOT,AGENT/'schema.json')
        debts=json.loads((tmp/'findings.json').read_text())['debts']
        (out/'findings.json').write_text(json.dumps(debts,ensure_ascii=False,indent=2))
        #LOG PARA DEBUG
        publish = os.environ.get('PUBLISH', 'false').strip().lower()
        print(f"[AGENT] PUBLISH = {publish}", flush=True)
        print(f"[AGENT] MAX_PRS = {os.environ.get('MAX_PRS')}", flush=True)
        print(f"[AGENT] AI_MODEL = {os.environ.get('AI_MODEL')}", flush=True)
        print(f"[AGENT] Débitos identificados: {len(debts)}", flush=True)

        if publish != 'true':
            print("[AGENT] Modo diagnóstico: publicação desabilitada.")
            return
        
        existing=context.lower()

        max_prs = int(os.environ.get('MAX_PRS', '3'))
        generated = 0

        for d in debts:
            
            if generated >= max_prs:
                break

            print(f"[AGENT] Analisando: {d['title']}", flush=True)
            confidence = d['confidence'].strip().lower()

            if confidence not in ('alta', 'high'):
                print(
                    f"[SKIP] Confiança insuficiente: {confidence}",
                    flush=True
                )
                continue

            if d['minutes'] <= 0:
                print("[SKIP] Estimativa SQALE inválida", flush=True)
                continue

            key=hashlib.sha256((d['category'].lower()+'|'+d['title'].lower()).encode()).hexdigest()[:12]
            if key in existing:
                print(f"[SKIP] Débito já identificado: {key}", flush=True)
                continue

            work=tmp/key
            run('git','worktree','add','--detach',str(work),'HEAD')
            try:
                codex((AGENT/'remediate.md').read_text()+'\nDébito: '+json.dumps(d,ensure_ascii=False),tmp/f'{key}.txt',work)
                run('git','add','-A',cwd=work)
                paths=run('git','diff','--cached','--name-only',cwd=work,capture=True).splitlines()

                if not paths:
                    print(
                        "[SKIP] O modelo não realizou alterações no código",
                        flush=True
                    )
                    continue

                if any(
                    not p.endswith(('.py', '.html', '.css', '.js', '.md', '.txt'))
                    or p.startswith(('.github/', 'technical-debt-agent/', '.git', 'AGENTS.md'))
                    for p in paths
                ):
                    print(f"[SKIP] Arquivos não permitidos: {paths}", flush=True)
                    continue
                print(f"[AGENT] Arquivos modificados: {paths}", flush=True)              
                patch=run('git','diff','--cached','--binary',cwd=work,capture=True)
                if len(patch)>100000: continue
                (out/f'{key}.patch').write_text(patch)
                (out/f'{key}.json').write_text(json.dumps(d,ensure_ascii=False))
                
                generated += 1
                print(
                    f"[AGENT] Correções geradas: "
                    f"{generated}/{max_prs}",
                    flush=True
                )
                
            finally: run('git','worktree','remove','--force',str(work))
if __name__=='__main__': main()
