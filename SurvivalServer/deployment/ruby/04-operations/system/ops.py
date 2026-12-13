#!/usr/bin/env python3
import json, os, shutil, stat, subprocess, tempfile, time
from pathlib import Path
BASE = Path(os.environ.get("SURVIVAL_RUBY_NAS_ROOT", "/srv/survival"))
RUN = Path(os.environ.get("SURVIVAL_RUBY_OPS_RUN", "/run/survival-ruby4"))
STATE = Path(os.environ.get("SURVIVAL_RUBY_OPS_STATE", "/var/lib/survival-ruby4"))
STORAGE_CHECK = os.environ.get("SURVIVAL_STORAGE_CHECK")
ENERGY_CONFIG = Path(os.environ.get("SURVIVAL_RUBY_ENERGY_CONFIG", "/etc/survival-nas/energy.conf"))
MONITORED_UNITS = tuple(os.environ.get(
    "SURVIVAL_RUBY_MONITORED_UNITS",
    "survival-server survival-kiwix survival-ruby4-backup survival-ruby4-check survival-ruby4-ibge",
).split())
def cmd(*args,timeout=5):
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=timeout);return p.returncode,p.stdout.strip()
 except (OSError,subprocess.SubprocessError):return 255,''
def read(p):
 try:
  value = json.loads(p.read_text(encoding='utf-8'))
  return value if isinstance(value, dict) else None
 except (OSError,ValueError):return None
def write(p,obj):
 with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=p.parent, delete=False) as file:
  temporary = Path(file.name)
  try:
   json.dump(obj, file, ensure_ascii=False)
   file.close()
   temporary.chmod(0o644)
   temporary.replace(p)
  finally:
   temporary.unlink(missing_ok=True)
def mounted():
 return bool(STORAGE_CHECK and Path(STORAGE_CHECK).is_absolute()
             and cmd(STORAGE_CHECK, 'check')[0] == 0)
def inventory():
 if not mounted():raise SystemExit('HD inválido')
 rows=[];count=0;limit=150000;complete=True
 for root in sorted(BASE.iterdir()):
  if root.is_symlink() or not root.is_dir() or root.name.startswith('99'):continue
  n=b=0
  for parent,dirs,files in os.walk(root,followlinks=False):
   dirs[:]=[d for d in dirs if not (Path(parent)/d).is_symlink()]
   for f in files:
    count+=1
    if count>limit:complete=False;break
    try:
     s=(Path(parent)/f).stat(follow_symlinks=False)
     if stat.S_ISREG(s.st_mode):n+=1;b+=s.st_size
    except OSError:pass
   if not complete:break
  rows.append({'name':root.name,'files':n,'bytes':b})
  if not complete:break
 if not mounted():raise SystemExit('HD indisponível')
 write(STATE/'inventory.json',{'timestamp':int(time.time()),'rows':rows,'complete':complete})
def collect():
 d={'timestamp':int(time.time()),'disk_ok':mounted(),'alerts':[],'smart':read(STATE/'smart.json'),'backup':read(STATE/'backup.json'),'inventory':read(STATE/'inventory.json'),'energy':None,'units':{}}
 try:d['restore_test']= (STATE/'last-check.txt').read_text().strip()
 except OSError:d['restore_test']=None
 if not d['disk_ok']:d['alerts'].append('HD não validado')
 else:
  try:
   if shutil.disk_usage(BASE).free < 100 * 1024**3:
    d['alerts'].append('HD com menos de 100 GiB livres')
  except OSError:
   d['disk_ok'] = False
   d['alerts'].append('HD indisponível durante a coleta')
 for unit in MONITORED_UNITS:
  _,v=cmd('systemctl','show','-p','ActiveState','-p','Result','-p','LoadState','--',unit+'.service');d['units'][unit]=dict(x.split('=',1) for x in v.splitlines() if '=' in x)
  if d['units'][unit].get('ActiveState')=='failed':d['alerts'].append(unit+' falhou')
 try:
  d['energy']=next((x.split('=',1)[1].strip('"\' ') for x in ENERGY_CONFIG.read_text(encoding='utf-8').splitlines() if x.startswith('PROFILE=')),None)
 except OSError:pass
 _,v=cmd('vcgencmd','get_throttled');d['throttled']=v or None
 try:
  t=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
  if t>=75:d['alerts'].append('CPU acima de 75 °C')
 except (OSError,ValueError):pass
 if (d['smart'] or {}).get('passed') is False:d['alerts'].append('SMART reportou falha')
 if not d['backup'] or d['backup'].get('state')!='ok':d['alerts'].append('Backup ainda não confirmado')
 elif isinstance(d['backup'].get('timestamp'), (int, float)) and time.time()-d['backup']['timestamp']>3*86400:d['alerts'].append('Backup com mais de três dias')
 if d['disk_ok']:
  folder=BASE/'04 - Biblioteca Offline'/'Mapas Offline'/'Cartas Topográficas'/'IBGE BC25 RJ'
  d['cartography']=[]
  if folder.is_dir() and folder.resolve()==folder:
   for f in folder.glob('*.zip*'):
    if f.name.endswith('.sha256') or f.is_symlink():continue
    try:d['cartography'].append({'name':f.name,'bytes':f.stat().st_blocks*512,'partial':f.name.endswith('.part')})
    except OSError:pass
 if d['disk_ok'] and not mounted():
  d['disk_ok'] = False
  d.pop('cartography', None)
  d['alerts'].append('HD indisponível durante a coleta')
 write(RUN/'ops.json',d)
def smart():
 if not mounted():raise SystemExit('HD inválido')
 _, dev = cmd('findmnt', '-n', '-o', 'SOURCE', '--mountpoint', str(BASE))
 if not dev.startswith('/dev/'):
  raise SystemExit('Dispositivo do HD não identificado')
 _, parent = cmd('lsblk', '-ndo', 'PKNAME', '--', dev)
 disk = '/dev/' + parent if parent else dev
 rc,out=cmd('smartctl','-n','standby','-j','-H','-A',disk,timeout=20)
 try:j=json.loads(out)
 except ValueError:j={}
 if not isinstance(j, dict):j={}
 attrs={x.get('id'):x.get('raw',{}).get('value') for x in j.get('ata_smart_attributes',{}).get('table',[])}
 d={'timestamp':int(time.time()),'device':disk,'exit':rc,'passed':j.get('smart_status',{}).get('passed'),'temperature':j.get('temperature',{}).get('current'),'reallocated':attrs.get(5),'pending':attrs.get(197),'uncorrectable':attrs.get(198)}
 if not mounted():raise SystemExit('HD indisponível')
 write(STATE/'smart.json',d)
if __name__=='__main__':
 import sys
 {'collect':collect,'inventory':inventory,'smart':smart}[sys.argv[1]]()
