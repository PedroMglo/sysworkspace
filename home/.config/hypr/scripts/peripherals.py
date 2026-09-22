#!/usr/bin/python3
"""Battery status from UPower and the existing OpenLogi IPC cache, never HID I/O."""
import json
import re
import subprocess as sp
from gi.repository import Gio,GLib

def batteries():
    devices=[]
    bus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
    paths=bus.call_sync('org.freedesktop.UPower','/org/freedesktop/UPower','org.freedesktop.UPower','EnumerateDevices',None,None,Gio.DBusCallFlags.NONE,2000,None).unpack()[0]
    for path in paths:
        props=bus.call_sync('org.freedesktop.UPower',path,'org.freedesktop.DBus.Properties','GetAll',GLib.Variant('(s)',('org.freedesktop.UPower.Device',)),None,Gio.DBusCallFlags.NONE,2000,None).unpack()[0]
        if props.get('PowerSupply') or props.get('Type') in (1,0) or not props.get('IsPresent'):continue
        model=props.get('Model') or 'Periférico'
        percent=round(props.get('Percentage',0))
        # A sleeping stylus reports state Unknown and 0%, not a proven flat battery.
        if props.get('State')==0 and percent==0:percent=None
        devices.append({'name':model,'percent':percent,'source':'UPower','charging':props.get('State')==1})
    try:
        result=sp.run(['openlogi','list'],capture_output=True,text=True,timeout=3)
        for line in result.stdout.splitlines():
            match=re.search(r'● (.+?) \(mouse,.*?battery=(\d+)%',line)
            if match and not any(d['name'].casefold()==match[1].casefold() for d in devices):
                devices.append({'name':match[1],'percent':int(match[2]),'source':'OpenLogi IPC','charging':'charging)' in line and 'discharging)' not in line})
    except (OSError,sp.SubprocessError):pass
    return devices

def summary(devices):
    return '\n'.join(d['name']+' · '+('bateria desconhecida' if d['percent'] is None else str(d['percent'])+'%')+(' · a carregar' if d['charging'] else '') for d in devices)

if __name__=='__main__':
    try:
        data=batteries()
        print(json.dumps({'text':'󰍽','tooltip':'Periféricos · clique para gerir\n'+summary(data),'class':'warning' if any(d['percent'] is not None and d['percent']<=15 for d in data) else 'normal'},ensure_ascii=False))
    except (GLib.Error,OSError):
        print(json.dumps({'text':'󰍽','tooltip':'Periféricos · estado indisponível','class':'warning'}))
