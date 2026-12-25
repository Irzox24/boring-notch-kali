"""Match Spotify's desktop track announcements against local MPRIS metadata."""
from collections import deque
import unicodedata

def key(value):
    if not isinstance(value,str):return ''
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

def hint(params,name):
    field=params.get_child_value(7).lookup_value(name,None)
    return field.get_string() if field and field.get_type_string()=='s' else ''

def source(params,event):
    ids=(event.app,event.icon,hint(params,'desktop-entry'),hint(params,'x-kde-appname'))
    names={key(i).removesuffix('.desktop') for i in ids}
    if names & {'spotify','spotify premium','spotify free','com.spotify.client','spotify-client'}:
        return 'spotify'
    if names & {'media player','media controller','pemutar media','plasmashell','org.kde.plasmashell','plasma workspace','mediacontroller'}:
        return 'plasma'
    return ''

def matches(text,track,origin):
    title,artist=track
    if not title:return False
    summary,body=text
    if origin=='spotify' and title in text:return True
    # Spotify can put the artist first, append an album, or use a single line.
    combined=summary+' '+body
    return title in combined and bool(artist) and artist in combined

class SongAlerts:
    def __init__(self):
        self.current=()
        self.recent=deque(maxlen=8)
        self.waiting=deque(maxlen=16)
        self.filtered=0

    def route(self,params,event,plain,now):
        origin=source(params,event)
        if not origin:return False
        category=key(hint(params,'category'))
        event_id=key(hint(params,'x-kde-eventid'))
        text=tuple(key(plain(params.get_child_value(i).get_string())) for i in (4,5))
        if (category in ('music','music.track','media.track')
                or event_id in ('trackchanged','trackchange','track-changed')
                or self.duplicate(text,origin,now)):
            self.filtered+=1
            return True
        # The KDE notification may arrive before the MPRIS metadata signal.
        # Hold only these candidates, never the rest of the inbox.
        self.waiting.append((now+1.6,text,origin,event))
        return True

    def duplicate(self,text,origin,now):
        return (any(matches(text,t,origin) for t in self.current) or
                any(until>now and matches(text,t,origin) for until,t in self.recent))

    def update(self,tracks,now,accept):
        if tracks!=self.current:
            for track in self.current:
                if track not in tracks:self.recent.append((now+4,track))
            self.current=tracks
        while self.recent and self.recent[0][0]<=now:self.recent.popleft()
        if not self.waiting:return
        for _ in range(len(self.waiting)):
            item=self.waiting.popleft()
            until,text,origin,event=item
            if self.duplicate(text,origin,now):
                self.filtered+=1
                continue
            if now>=until:accept(event)
            else:self.waiting.append(item)

    def forget(self,ident):
        self.waiting=deque((row for row in self.waiting if row[-1].ident!=ident),maxlen=16)

def spotify_tracks(media):
    return tuple((key(m['title']),key(m.get('artist'))) for m in media
                 if str(m.get('service','')).casefold().startswith('org.mpris.mediaplayer2.spotify')
                 and m.get('title') and m.get('status')!='Stopped')
