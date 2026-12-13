#!/usr/bin/env python3
"""Read-only server telemetry. No network calls except loopback TCP probes."""
import json, os, shutil, socket, subprocess, time, stat
from pathlib import Path
BASE = Path(os.environ.get("SURVIVAL_RUBY_NAS_ROOT", "/srv/survival"))
LIB = BASE / "04 - Biblioteca Offline"
MAPS = LIB / "Mapas Offline"
RUN = Path(os.environ.get("SURVIVAL_RUBY_RUN", "/run/survival-ruby"))
EXPECTED_UUID = os.environ.get("SURVIVAL_RUBY_DISK_UUID", "").lower()
NETWORK_INTERFACE = os.environ.get("SURVIVAL_RUBY_INTERFACE")
TERRAIN = os.environ.get("SURVIVAL_RUBY_TERRAIN_DIR")
TERRAIN_TOTAL = os.environ.get("SURVIVAL_RUBY_TERRAIN_TOTAL", "")
PORTS={'jellyfin':8445,'navidrome':8452,'kiwix':8450,'syncthing':8451,'maps':8453,'files':8447,'photos':8449,'books':8448,'cockpit':9090,'netdata':8443,'portainer':8444}
def command(*args):
    try:return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL,timeout=3).strip()
    except (OSError,subprocess.SubprocessError):return ''
def mounted():
    return bool(EXPECTED_UUID and command(
        "findmnt", "-n", "-o", "UUID", "--mountpoint", str(BASE)
    ).lower() == EXPECTED_UUID)
def files(root, suffix, limit=30000):
    if root.is_symlink() or not root.is_dir() or root.resolve() != root.absolute():return
    seen=0
    for parent, dirs, names in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if not (Path(parent)/d).is_symlink()]
        for name in names:
            seen+=1
            if seen>limit:return
            if not name.endswith(suffix):continue
            p=Path(parent)/name
            try:
                s=p.stat(follow_symlinks=False)
                if stat.S_ISREG(s.st_mode):yield p,s
            except OSError:pass
def collect():
    d={'timestamp':int(time.time()),'services':{},'downloads':None}
    for name,port in PORTS.items():
        try:
            with socket.create_connection(('127.0.0.1',port),timeout=.3):d['services'][name]='listening'
        except OSError:d['services'][name]='closed'
    try:
        mem={x.split(':')[0]:int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines() if ':' in x and len(x.split())>1}
        total,avail=mem['MemTotal'],mem['MemAvailable'];d['ram']={'total':total,'available':avail,'used':total-avail}
    except (OSError,ValueError,KeyError):pass
    try:d['temperature']=round(int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000,1)
    except (OSError,ValueError):pass
    if NETWORK_INTERFACE:
        try:
            net = json.loads(command("ip", "-j", "-4", "addr", "show", "dev", NETWORK_INTERFACE))[0]
            ips = [entry["local"] for entry in net.get("addr_info", []) if entry.get("scope") == "global"]
            d["network"] = {"interface": NETWORK_INTERFACE, "ip": ips[0] if ips else "Sem IPv4"}
        except (ValueError, IndexError, KeyError):
            pass
    if mounted():
        try:
            st=os.statvfs(BASE);d['disk']={'total':st.f_blocks*st.f_frsize,'free':st.f_bavail*st.f_frsize,'used':(st.f_blocks-st.f_bfree)*st.f_frsize}
            rows=[]
            for directory in (LIB/'Enciclopédias', MAPS/'Mapas Interativos (PMTiles)'):
                for p,s in files(directory,'.part'):
                    rows.append({'name':p.name[:180],'bytes':s.st_blocks*512})
                    if len(rows)>=18:break
                if len(rows)>=18:break
            if TERRAIN and TERRAIN_TOTAL.isdecimal() and int(TERRAIN_TOTAL) > 0:
                terrain = MAPS / TERRAIN
                if terrain.resolve().is_relative_to(MAPS.resolve()) and terrain.is_dir():
                    done = size = 0
                    for _, entry in files(terrain, '.png'):
                        done += 1
                        size += entry.st_blocks * 512
                    rows.append({'name': terrain.name, 'bytes': size, 'done': done, 'total': int(TERRAIN_TOTAL)})
            if mounted():d['downloads']=rows
            else:d.pop('disk',None)
        except OSError:pass
    return d
if __name__=='__main__':
    data=collect();tmp=RUN/'status.tmp'; tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');os.chmod(tmp,0o644);os.replace(tmp,RUN/'status.json')
