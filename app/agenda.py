"""Bounded local iCalendar reader. Unsupported event forms are surfaced, not guessed."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import os, re

MAX_BYTES=2*1024*1024

@dataclass(frozen=True)
class Event:
    title: str
    start: datetime  # local wall clock
    end: datetime
    all_day: bool=False
    def on(self,day):
        a=datetime.combine(day,time.min); b=a+timedelta(days=1)
        return self.start<b and (self.end>a or (self.start==self.end and self.start>=a))
    def label(self,day):
        return 'All day' if self.all_day else ('Ongoing' if self.start.date()<day else self.start.strftime('%H:%M'))

@dataclass(frozen=True)
class Agenda:
    status: str='missing'
    events: tuple=()
    skipped: int=0
    def on(self,day): return tuple(e for e in self.events if e.on(day))

def local_time(value,params):
    if re.fullmatch(r'\d{8}',value): return datetime.strptime(value,'%Y%m%d'),True
    fmt='%Y%m%dT%H%M%S'; utc=value.endswith('Z')
    d=datetime.strptime(value[:-1] if utc else value,fmt)
    if utc: d=d.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    elif 'TZID' in params: d=d.replace(tzinfo=ZoneInfo(params['TZID'].strip('"'))).astimezone().replace(tzinfo=None)
    return d,False

def text(value):
    return re.sub(r'\s+',' ',re.sub(r'\\([nN,;\\])',lambda m:' ' if m[1] in 'nN' else m[1],value)).strip()[:200]

def parse(raw):
    lines=re.sub(r'\r?\n[ \t]','',raw).splitlines()
    if not any(l.strip().upper()=='BEGIN:VCALENDAR' for l in lines) or not any(l.strip().upper()=='END:VCALENDAR' for l in lines): return Agenda('invalid')
    stack=[]; props={}; events=[]; skipped=0
    for line in lines:
        head,sep,val=line.partition(':')
        if not sep: continue
        parts=head.split(';'); key=parts[0].upper()
        if key=='BEGIN':
            stack.append(val.upper())
            if val.upper()=='VEVENT': props={}
            continue
        if key=='END':
            if not stack or stack[-1]!=val.upper(): return Agenda('invalid')
            if stack[-1]=='VEVENT':
                try:
                    if props.get('STATUS',('',{}))[0].upper()!='CANCELLED':
                        if any(k in props for k in ('RRULE','RDATE','EXDATE','RECURRENCE-ID','DURATION')): raise ValueError('unsupported event')
                        start,all_day=local_time(*props['DTSTART'])
                        end=start+timedelta(days=1) if all_day else start
                        if 'DTEND' in props:
                            end,end_all_day=local_time(*props['DTEND'])
                            if end_all_day!=all_day or end<start or (all_day and end==start): raise ValueError('invalid end')
                        title=text(props.get('SUMMARY',('Untitled event',{}))[0]) or 'Untitled event'
                        events.append(Event(title,start,end,all_day))
                except (ValueError,KeyError,OverflowError,OSError): skipped+=1
            stack.pop(); continue
        if stack and stack[-1]=='VEVENT':
            params={k.upper():v for part in parts[1:] for k,sep,v in [part.partition('=')] if sep}
            props[key]=(val,params)
    if stack: return Agenda('invalid')
    return Agenda('partial' if skipped else 'ready',tuple(sorted(set(events),key=lambda e:(e.start,e.title))),skipped)

def path(): return Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'boring-notch'/'calendar.ics'

def read_agenda(source=None):
    p=Path(source) if source is not None else path()
    try:
        if not p.is_file(): return Agenda('missing')
        with p.open('rb') as f: raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: return Agenda('invalid')
        return parse(raw.decode('utf-8-sig'))
    except (OSError,UnicodeError): return Agenda('invalid')
