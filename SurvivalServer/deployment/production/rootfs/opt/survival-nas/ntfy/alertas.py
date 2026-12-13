#!/usr/bin/env python3
import json, time, sqlite3, os, sys, urllib.request, urllib.error, base64, contextlib
from pathlib import Path
STATE=Path('/var/lib/survival-ntfy-alerts/state.json')
CREDS=Path('/etc/survival-ntfy/publisher.json')
OPS=Path('/run/survival-ruby4/ops.json'); TELE=Path('/run/survival-ruby/status.json')
DB=Path('@SERVER_DATA@') / 'ruby-family.sqlite3'
URL='http://127.0.0.1:2586/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Keep publisher credentials on the configured loopback listener.

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read(p):
    try: return json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError): return None
def fresh(p,now):
    d=read(p)
    return d if isinstance(d,dict) and isinstance(d.get('timestamp'),(int,float)) and abs(now-d['timestamp'])<240 else None
def publish(topic,title,body,priority=3):
    if CREDS.is_symlink() or not CREDS.is_file() or CREDS.stat().st_mode & 0o077:
        raise ValueError('Proteja o arquivo de credenciais com modo 0600')
    c=read(CREDS); auth=base64.b64encode((c.get('username', 'survival-bot')+':'+c['password']).encode()).decode()
    # JSON keeps accented titles out of HTTP header encoding.
    payload=json.dumps({'topic':topic,'title':title,'message':body,'priority':priority},ensure_ascii=False).encode()
    req=urllib.request.Request(URL,data=payload,headers={'Authorization':'Basic '+auth,'Content-Type':'application/json'},method='POST')
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(req,timeout=5) as r:
        if r.status!=200: raise RuntimeError('Falha ao publicar')
def snapshot(now):
    ops=fresh(OPS,now); tele=fresh(TELE,now); values={}
    # Stable IDs and bounded data. Never hash/scan the disk or read chat bodies.
    if ops is None: values['ops_stale']=True
    else:
        values['ops_stale']=False
        alerts={str(x)[:180] for x in ops.get('alerts',[]) if isinstance(x,str)}
        values['alerts']=sorted(alerts)
        smart=ops.get('smart') or {}; values['smart_unknown']=smart.get('passed') is None
        b=ops.get('backup') or {}
        if b.get('state')=='ok' and isinstance(b.get('timestamp'),int): values['backup']=b['timestamp']
        if ops.get('restore_test'): values['restore']=str(ops['restore_test'])[:80]
        if ops.get('disk_ok') is True and os.path.ismount('@NAS_ROOT@'):
            values['ibge']=sorted({x['name'] for x in ops.get('cartography',[]) if isinstance(x,dict) and not x.get('partial') and isinstance(x.get('name'),str) and x['name'].endswith('.zip')})
            # The file is opened read-only by SQLite; no message contents are selected.
            try:
                if not DB.exists(): values['chat']=[]
                elif DB.is_file() and DB.resolve()==DB:
                    with contextlib.closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=1)) as c:
                        row=c.execute('SELECT id,ts FROM messages ORDER BY id DESC LIMIT 1').fetchone()
                    values['chat']=list(row) if row else []
            except (OSError,sqlite3.Error): pass
    if tele is None: values['tele_stale']=True
    else:
        values['tele_stale']=False
        ports=tele.get('services') or {}
        if isinstance(ports,dict): values['closed']=sorted(str(k)[:60] for k,v in ports.items() if v=='closed')
        z=tele.get('zim') or {}
        if z.get('state')=='ok' and not z.get('truncated'):
            values['zim']=sorted({str(x.get('folder',''))+'/'+x['name'] for x in z.get('items',[]) if isinstance(x,dict) and isinstance(x.get('name'),str)})
        t=tele.get('temperature')
        if isinstance(t,(int,float)): values['hot']=t>=75
    return values

def changes(old,cur):
    """Return one event per changing field, preserving old state if publish fails."""
    out=[]
    for k in ('ops_stale','tele_stale','smart_unknown','hot'):
        if k not in cur: continue
        if cur[k] and not old.get(k,False):
            title,body={'ops_stale':('Monitoramento indisponível','Coleta operacional Ruby4 atrasada.'),'tele_stale':('Telemetria indisponível','Coleta Ruby3 atrasada.'),'smart_unknown':('SMART indisponível','Não foi possível confirmar a saúde SMART. Não indica por si só falha física.'),'hot':('Temperatura elevada','CPU atingiu 75 °C ou mais.')}[k]
            out.append((k,'survival-admin',title,body,4 if k=='hot' else 3))
        elif not cur[k] and old.get(k): out.append((k,'survival-admin','Monitoramento normalizado',{'ops_stale':'Coleta operacional restabelecida.','tele_stale':'Telemetria restabelecida.','smart_unknown':'Leitura SMART novamente disponível.','hot':'CPU abaixo de 75 °C.'}[k],3))
    for k,label in [('alerts','Alertas do Servidor'),('closed','Portas dos serviços')]:
        if k not in cur:continue
        a=set(old.get(k,[]));b=set(cur[k]); new=b-a; cleared=a-b
        # CPU high separately; suppress duplicate text from Ruby4.
        if k=='alerts': new={x for x in new if not x.startswith('CPU acima')}; cleared={x for x in cleared if not x.startswith('CPU acima')}
        if new or cleared:
            body=('Novos: '+', '.join(sorted(new)) if new else '')+(' | Normalizados: '+', '.join(sorted(cleared)) if cleared else '')
            out.append((k,'survival-admin',label,body[:1500],4 if new else 3))
    for k,label in [('zim','Enciclopédias ZIM'),('ibge','Cartografia IBGE')]:
        if k in cur and k in old:
            new=set(cur[k])-set(old[k]);
            if new: out.append((k,'survival-admin',label,f'{len(new)} novo(s) arquivo(s) detectado(s) no catálogo. Confirme a leitura/validação no portal.',3))
    for k,label in [('backup','Backup concluído'),('restore','Verificação de recuperação concluída')]:
        if k in cur and k in old and cur[k]!=old[k]:out.append((k,'survival-admin',label,'Nova execução bem-sucedida registrada pela Ruby 4.0.',3))
    if 'chat' in cur and 'chat' in old and cur['chat'] and cur['chat']!=old['chat']:
        out.append(('chat','survival-familia','Nova atividade familiar','Há nova mensagem no Survival Chat. Abra o portal para consultar.',3))
    return out

def main():
    now=time.time();cur=snapshot(now);old=read(STATE) or {};events=changes(old,cur)
    failed=set()
    for k,topic,title,body,priority in events:
        try:publish(topic,title,body,priority)
        except Exception as exc:
            failed.add(k);print('Envio pendente:',k,type(exc).__name__,file=sys.stderr)
    for k,v in cur.items():
        if k not in failed:old[k]=v
    temp=STATE.with_suffix('.tmp');temp.write_text(json.dumps(old,ensure_ascii=False),encoding='utf-8');temp.chmod(0o600);os.replace(temp,STATE)
    if failed:raise SystemExit(1)
if __name__=='__main__':
    if sys.argv[1:]==['--test']:
        for topic in ('survival-admin','survival-familia'):
            publish(topic,'Teste do Survival Server','Notificação de teste solicitada pelo administrador.',3)
        print('Teste publicado nos dois canais.')
    elif not sys.argv[1:]:main()
    else:raise SystemExit('Use sem argumentos ou --test')
