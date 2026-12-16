"""Local handoff from Python or Rust to Rust. Credentials stay in memory/stdin."""
import argparse
import importlib.util
import json
import pathlib
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request


def get(base,path,token=None):
    headers={'X-Axios-Token':token} if token else {}
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers),timeout=4) as response:
        return json.load(response)


def legacy_fallback(path,lan,port,imports,remaining):
    spec=importlib.util.spec_from_file_location('axios_rollback',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.LAN_IP=lan
    module.SESSIONS={session['id']:{'id':session['id'],'name':session['name'],'aux':session['aux'],'ownChannel':session['ownChannel'],'token':session['token'],'expires':time.monotonic()+min(remaining,session['remaining_seconds']),'revoked':False} for session in imports}
    servers=[module.ThreadingHTTPServer(('127.0.0.1',port),module.Handler)]
    if lan:servers.append(module.ThreadingHTTPServer((lan,port),module.Handler))
    threading.Thread(target=module.poll,daemon=True).start()
    for server in servers[1:]:threading.Thread(target=server.serve_forever,daemon=True).start()
    print('Fallback Python ativo com os mesmos acessos. Verifique a ponte Rust.',flush=True)
    servers[0].serve_forever()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--binary',required=True)
    parser.add_argument('--legacy',required=True)
    parser.add_argument('--old-started-unix',required=True,type=float)
    parser.add_argument('--lan')
    parser.add_argument('--source-backend',choices=['python','rust'],default='python')
    parser.add_argument('--fallback-binary')
    parser.add_argument('--port',type=int,default=8768)
    parser.add_argument('--mixer',default='192.168.0.19:8086')
    args=parser.parse_args()
    if args.port!=8768:parser.error('A ponte Python anterior utiliza a porta 8768')
    base='http://127.0.0.1:'+str(args.port)
    remaining=lambda:int(28800-(time.time()-args.old_started_unix)-5)
    state=get(base,'/api/admin')
    actual_backend='rust' if state.get('backend')=='rust' else 'python'
    if actual_backend!=args.source_backend:raise RuntimeError('A implementação ativa não corresponde à origem informada')
    imports=[];deadlines={}
    for item in state['sessions']:
        if item['revoked']:continue
        try:invite=get(base,'/api/admin/invite?id='+item['id'],state['token'])
        except urllib.error.HTTPError as error:
            if error.code==404:continue
            raise
        token=invite['link'].split('#session=',1)[1]
        ttl=invite.get('expiresInSeconds',remaining())
        if not isinstance(ttl,int) or not 0<ttl<=28800:raise RuntimeError('Não há prazo seguro para preservar estes acessos; a ponte anterior continua ativa')
        deadlines[item['id']]=time.monotonic()+ttl
        imports.append({'id':item['id'],'name':item['name'],'aux':item['aux'],'ownChannel':item['ownChannel'],'token':token,'remaining_seconds':ttl})
    print('Acessos capturados em memoria:',len(imports),'- aguardando encerrar a ponte anterior.',flush=True)
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        try:
            with socket.create_connection(('127.0.0.1',args.port),timeout=.2):pass
        except OSError:break
        time.sleep(.1)
    else:raise RuntimeError('Ponte anterior permanece ativa; nenhuma migração realizada')
    for session in imports:session['remaining_seconds']=max(0,int(deadlines[session['id']]-time.monotonic())-1)
    imports=[session for session in imports if session['remaining_seconds']>0]
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    command=[str(pathlib.Path(args.binary).resolve()),'--port',str(args.port),'--mixer',args.mixer,'--import-sessions-stdin']
    if args.lan:command+=['--lan',args.lan]
    child=None
    try:
        child=subprocess.Popen(command,stdin=subprocess.PIPE,creationflags=flags)
        child.stdin.write(json.dumps(imports).encode());child.stdin.close()
        ready=False
        for _ in range(100):
            if child.poll() is not None:break
            try:
                current=get(base,'/api/admin')
                if current.get('backend')=='rust':
                    for session in imports:
                        invite=get(base,'/api/admin/invite?id='+session['id'],current['token'])
                        assert invite['link'].endswith('#session='+session['token'])
                    ready=True;break
            except (OSError,ValueError):pass
            time.sleep(.1)
        if not ready:raise RuntimeError('Rust não iniciou com os acessos esperados')
        print('Ponte Rust ativa. Links preservados:',len(imports),'- validade conservadora restante:',min((s['remaining_seconds'] for s in imports),default=0),'segundos.',flush=True)
    except Exception:
        if child is not None and child.poll() is None:child.terminate();child.wait(timeout=5)
        for session in imports:session['remaining_seconds']=max(0,int(deadlines[session['id']]-time.monotonic())-1)
        imports=[session for session in imports if session['remaining_seconds']>0]
        if args.fallback_binary:
            rollback=[str(pathlib.Path(args.fallback_binary).resolve())]+command[1:]
            child=subprocess.Popen(rollback,stdin=subprocess.PIPE,creationflags=flags)
            child.stdin.write(json.dumps(imports).encode());child.stdin.close()
            print('Versao Rust anterior reativada com os mesmos acessos.',flush=True)
            try:child.wait()
            except KeyboardInterrupt:child.terminate();child.wait(timeout=5)
        else:legacy_fallback(pathlib.Path(args.legacy).resolve(),args.lan,args.port,imports,max((s['remaining_seconds'] for s in imports),default=0))
        return
    try:child.wait()
    except KeyboardInterrupt:child.terminate();child.wait(timeout=5)

if __name__=='__main__':main()
