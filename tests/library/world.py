"""A small rekordbox library for the tests, with the tables and columns that rekordbox 7.2.19 has."""
import os
import wave

from sqlcipher3 import dbapi2 as sqlite

from library import rekordbox

ALL = '''rb_data_status INTEGER DEFAULT 0, rb_local_data_status INTEGER DEFAULT 0, rb_local_deleted TINYINT(1) DEFAULT 0,
    rb_local_synced TINYINT(1) DEFAULT 0, usn BIGINT, rb_local_usn BIGINT, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL'''
TEXTS = '''FolderPath FileNameL FileNameS Title ArtistID AlbumID GenreID Commnt RemixerID LabelID OrgArtistID KeyID StockDate ColorID
    ImagePath MasterDBID MasterSongID AnalysisDataPath SearchStr ComposerID Subtitle ReleaseDate DateCreated Tag ModifiedByRBM
    HotCueAutoLoad DeliveryControl DeliveryComment CueUpdated AnalysisUpdated TrackInfoUpdated Lyricist ISRC VideoAssociate OrgFolderPath
    Reserved1 Reserved2 Reserved3 Reserved4 ExtInfo rb_file_id DeviceID rb_LocalFolderPath SrcID SrcTitle SrcArtistName SrcAlbumName UUID'''
NUMBERS = '''BPM Length TrackNo BitRate BitDepth FileType Rating ReleaseYear DJPlayCount FileSize DiscNo SampleRate DisableQuantize Analysed
    ContentLink SamplerTrackInfo SamplerPlayOffset LyricStatus ServiceID SrcLength'''


def columns(texts, numbers=''):
    return ', '.join(['ID VARCHAR(255) PRIMARY KEY', *(f'{c} VARCHAR(255)' for c in texts.split()), *(f'{c} INTEGER' for c in numbers.split()), ALL])


TABLES = f'''
    CREATE TABLE djmdContent (SamplerGain FLOAT, {columns(TEXTS, NUMBERS)});
    CREATE TABLE djmdSongPlaylist ({columns('PlaylistID ContentID UUID', 'TrackNo')});
    CREATE TABLE djmdPlaylist ({columns('Name ImagePath ParentID SmartList UUID', 'Seq Attribute')});
    CREATE TABLE djmdArtist ({columns('Name SearchStr UUID')});
    CREATE TABLE djmdAlbum ({columns('Name AlbumArtistID ImagePath SearchStr UUID', 'Compilation')});
    CREATE TABLE djmdGenre ({columns('Name UUID')});
    CREATE TABLE djmdCue ({columns('ContentID Comment InPointSeekInfo OutPointSeekInfo ContentUUID UUID', """InMsec InFrame InMpegFrame InMpegAbs
        OutMsec OutFrame OutMpegFrame OutMpegAbs Kind Color ColorTableIndex ActiveLoop BeatLoopSize CueMicrosec""")});
    CREATE TABLE djmdSongHistory ({columns('HistoryID ContentID UUID', 'TrackNo')});
    CREATE TABLE agentRegistry (registry_id VARCHAR(255) PRIMARY KEY, id_1, id_2, int_1 BIGINT, int_2 BIGINT, str_1, str_2, date_1, date_2,
        text_1, text_2, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL);
    INSERT INTO agentRegistry (registry_id, int_1, created_at, updated_at) VALUES ('localUpdateCount', 100, 'then', 'then');'''


QUICK = f"x''{rekordbox.KEY}''"       # in place of KEY: SQLCipher takes this as it is, and doesn't spend a tenth of a second on it


_empty = {}         # key: a library without anything in it, so that it is only made once


def connect(path, key=None):
    db = sqlite.connect(path)
    db.execute(f"PRAGMA key='{key or rekordbox.KEY}'")
    return db


def make(path, key=None):
    key = key or rekordbox.KEY
    if key not in _empty:
        db = connect(path, key)
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(TABLES)
        db.close()
        with open(path, 'rb') as f:
            _empty[key] = f.read()
    with open(path, 'wb') as f:
        f.write(_empty[key])
    return connect(path, key)


def add(db, table, **row):
    row.update(created_at='then', updated_at='then')
    db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def track(db, i, path, *playlists, deleted=0, **more):
    """Goes to the end of these playlists."""
    add(db, 'djmdContent', ID=i, FolderPath=path, rb_local_deleted=deleted, **more)
    for p in playlists:
        n = db.execute('SELECT count(*) FROM djmdSongPlaylist WHERE PlaylistID = ?', (p,)).fetchone()[0] + 1
        add(db, 'djmdSongPlaylist', ID=f'{p}-{n}', PlaylistID=p, ContentID=i, TrackNo=n)


def sound(path, seconds=2, width=2, rate=44100):
    """A WAV with silence in it."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setparams((1, width, rate, 0, 'NONE', ''))
        w.writeframes(bytes(seconds * rate * width))
    return path
