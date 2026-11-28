#!/usr/bin/env python3
"""Explicit, potentially slow, read-only hash check for a selected folder."""
import sys,os,hashlib,json,stat,tempfile,subprocess
from pathlib import Path
BASE = Path(os.environ.get("SURVIVAL_RUBY_NAS_ROOT", "/srv/survival"))
STORAGE_CHECK = os.environ.get("SURVIVAL_STORAGE_CHECK")
def guard():
 if not STORAGE_CHECK or not Path(STORAGE_CHECK).is_absolute():
  raise SystemExit("Informe o caminho absoluto de SURVIVAL_STORAGE_CHECK")
 subprocess.run([STORAGE_CHECK, "check"], check=True, stdout=subprocess.DEVNULL)
def scan(root):
 result={}
 for parent,dirs,files in os.walk(root,followlinks=False):
  dirs[:]=sorted(d for d in dirs if not (Path(parent)/d).is_symlink())
  for name in sorted(files):
   if name.endswith('.part') or name.startswith('.'):continue
   path=Path(parent)/name
   if path.is_symlink():continue
   with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
    a=os.fstat(f.fileno())
    if not stat.S_ISREG(a.st_mode):continue
    h=hashlib.sha256()
    for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    b=os.fstat(f.fileno())
    if (a.st_size,a.st_mtime_ns)!=(b.st_size,b.st_mtime_ns):raise RuntimeError('Arquivo alterado durante leitura: '+str(path))
   result[str(path.relative_to(root))]=h.hexdigest()
  guard()
 return result
if __name__=='__main__':
 if os.getuid()==0:raise SystemExit('Execute como admin, sem sudo')
 if len(sys.argv)!=4 or sys.argv[1] not in ('criar','verificar'):raise SystemExit('Uso: integrity.py criar|verificar PASTA MANIFESTO.json')
 guard();mode=sys.argv[1];root=Path(sys.argv[2]).absolute();out=Path(sys.argv[3]).absolute()
 if root.resolve()!=root or BASE not in root.parents or not root.is_dir() or root in out.parents:raise SystemExit('Escolha pasta do HD e manifesto fora da pasta examinada')
 if root.relative_to(BASE).parts[0].startswith('99'):raise SystemExit('Não use na pasta de sistema')
 if out.is_symlink():raise SystemExit('Manifesto inválido')
 if mode=='criar' and out.exists():raise SystemExit('Manifesto já existe; não sobrescrevendo')
 old=json.loads(out.read_text()) if mode=='verificar' else None
 if old is not None and old['root']!=str(root):raise SystemExit('Pasta diferente do manifesto')
 data=scan(root);guard()
 if old is None:
  with out.open('x',encoding='utf8') as f:json.dump({'root':str(root),'hashes':data},f,ensure_ascii=False,indent=2)
  print('Manifesto criado:',len(data),'arquivos')
 else:
  prev=old['hashes'];missing=sorted(prev.keys()-data.keys());new=sorted(data.keys()-prev.keys());changed=sorted(k for k in prev.keys()&data.keys() if prev[k]!=data[k]);print(json.dumps({'ausentes':missing,'novos':new,'alterados':changed},ensure_ascii=False,indent=2));sys.exit(bool(missing or changed or new))
