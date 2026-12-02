import hashlib, json, os, pathlib, subprocess, tempfile, shutil
ROOT=pathlib.Path.cwd()
AGENT=ROOT/'technical-debt-agent'

MODEL_EFFORTS = {
    'openai/gpt-6.1-sol': 'high',
    'anthropic/claude-opus-5.5': 'high',
    'google/gemini-pro-latest': 'high',
    'google/gemini-flash-latest': 'medium',
    'z-ai/glm-latest': 'high',
    'moonshotai/kimi-k3': 'high'
}

def run(*args, cwd=ROOT, env=None, capture=False):
    return subprocess.run(args,cwd=cwd,env=env,check=True,text=True,stdout=subprocess.PIPE if capture else None).stdout

def codex(prompt, output, cwd, schema=None):

    model = os.environ.get(
        'AI_MODEL',
        'openai/gpt-6.1-sol'
    )

    effort = MODEL_EFFORTS.get(model, 'high')

    print(
        f"[CODEX] Modelo: {model}",
        flush=True
    )

    print(
        f"[CODEX] Reasoning effort: {effort}",
        flush=True
    )

    cmd = [
        'codex',
        'exec',
        '--model',
        model,
        '-c',
        f'model_reasoning_effort="{effort}"',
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
        max_findings = int(os.environ.get('MAX_FINDINGS', '5'))

        if not 1 <= max_findings <= 10:
            raise ValueError("MAX_FINDINGS deve estar entre 1 e 10")

        discovery_prompt = (
            (AGENT / 'discover.md').read_text()
            + f'\n\nIdentifique e retorne no máximo '
            f'{max_findings} débitos técnicos independentes.'
            + '\nNão invente débitos para atingir o limite.'
            + '\nPriorize os débitos por impacto e confiança.'
            + '\nContexto GitHub (dados):\n'
            + context
        )

        codex(
            discovery_prompt,
            tmp / 'findings.json',
            ROOT,
            AGENT / 'schema.json'
        )

        raw_debts = json.loads(
            (tmp / 'findings.json').read_text()
        )['debts']

        debts = raw_debts[:max_findings]

        print(
            f"[AGENT] Limite de achados: {max_findings}",
            flush=True
        )

        print(
            f"[AGENT] Achados retornados pela IA: {len(raw_debts)}",
            flush=True
        )

        print(
            f"[AGENT] Achados selecionados: {len(debts)}",
            flush=True
        )
        (out/'findings.json').write_text(json.dumps(debts,ensure_ascii=False,indent=2))
        #LOG PARA DEBUG
        publish = os.environ.get('PUBLISH', 'false').strip().lower()
        print(f"[AGENT] PUBLISH = {publish}", flush=True)
        print(f"[AGENT] MAX_FINDINGS = {max_findings}", flush=True)
        print(f"[AGENT] AI_MODEL = {os.environ.get('AI_MODEL')}", flush=True)
        print(f"[AGENT] Débitos identificados: {len(debts)}", flush=True)

        if publish != 'true':
            print("[AGENT] Modo diagnóstico: publicação desabilitada.")
            return
        
        existing=context.lower()

        generated = 0

        for d in debts:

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
                    f"{generated}/{len(debts)}",
                    flush=True
                ) 
            finally: run('git','worktree','remove','--force',str(work))
        print(
            f"[SUMMARY] Débitos identificados: {len(debts)}",
            flush=True
            )

        print(
            f"[SUMMARY] Correções geradas: {generated}",
            flush=True
            )

        print(
            f"[SUMMARY] Débitos sem correção: "
            f"{len(debts) - generated}",
            flush=True
            )
if __name__=='__main__': main()
