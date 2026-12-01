"""Private-path SQLite storage for the server-only vocabulary application.

The HTTP proxy deliberately permits unauthenticated use; deploy only when the
owner accepts that anyone who can reach the URL can read and change this data.
"""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 16 * 1024 * 1024


def connect(path):
    db = sqlite3.connect(path, timeout=20, isolation_level=None)
    db.execute('PRAGMA foreign_keys=ON')
    return db


def init(db):
    db.executescript('''
      CREATE TABLE IF NOT EXISTS version (id INTEGER PRIMARY KEY CHECK(id=1), n INTEGER NOT NULL);
      INSERT OR IGNORE INTO version VALUES (1, 0);
      CREATE TABLE IF NOT EXISTS words (id TEXT PRIMARY KEY, key TEXT NOT NULL UNIQUE, data TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS contents (id TEXT PRIMARY KEY, word_id TEXT NOT NULL REFERENCES words(id), data TEXT NOT NULL);
    ''')


def validate(state):
    if not isinstance(state, dict) or not isinstance(state.get('words'), list) or not isinstance(state.get('contents'), list):
        raise ValueError('Invalid vocabulary state')
    words, contents = state['words'], state['contents']
    if len(words) > 50000 or len(contents) > 150000:
        raise ValueError('Vocabulary exceeds limits')
    ids, keys, content_ids = set(), set(), set()
    for w in words:
        if not isinstance(w, dict) or not isinstance(w.get('id'), str) or not isinstance(w.get('key'), str) or not w['id'] or not w['key']:
            raise ValueError('Invalid word')
        if w['id'] in ids or w['key'] in keys:
            raise ValueError('Duplicate word')
        ids.add(w['id']); keys.add(w['key'])
    for c in contents:
        if not isinstance(c, dict) or not isinstance(c.get('id'), str) or not c['id'] or c.get('wordId') not in ids or c['id'] in content_ids:
            raise ValueError('Invalid content')
        content_ids.add(c['id'])


def read(db):
    db.execute('BEGIN')
    try:
        revision = db.execute('SELECT n FROM version WHERE id=1').fetchone()[0]
        words = [json.loads(r[0]) for r in db.execute('SELECT data FROM words ORDER BY rowid')]
        contents = [json.loads(r[0]) for r in db.execute('SELECT data FROM contents ORDER BY rowid')]
        db.commit()
        return {'revision': revision, 'state': {'words': words, 'contents': contents}}
    except BaseException:
        db.rollback(); raise


def replace(db, revision, state):
    validate(state)
    if type(revision) is not int or revision < 0:
        raise ValueError('Invalid revision')
    db.execute('BEGIN IMMEDIATE')
    try:
        current = db.execute('SELECT n FROM version WHERE id=1').fetchone()[0]
        if current != revision:
            db.rollback(); return None
        db.execute('DELETE FROM contents'); db.execute('DELETE FROM words')
        db.executemany('INSERT INTO words VALUES (?,?,?)', [(w['id'],w['key'],json.dumps(w,ensure_ascii=False)) for w in state['words']])
        db.executemany('INSERT INTO contents VALUES (?,?,?)', [(c['id'],c['wordId'],json.dumps(c,ensure_ascii=False)) for c in state['contents']])
        db.execute('UPDATE version SET n=n+1 WHERE id=1'); db.commit()
        return current + 1
    except BaseException:
        db.rollback(); raise


def from_backup(backup):
    if backup.get('format') != 'ielts-vocabulary' or backup.get('version') != 1 or not isinstance(backup.get('words'), list):
        raise ValueError('Invalid backup')
    words, contents = [], []
    for item in backup['words']:
        word = dict(item)
        contents.extend(word.pop('contents'))
        words.append(word)
    result = {'words': words, 'contents': contents}
    validate(result)
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Do not write personal vocabulary into service logs.

    def reply(self, code, data):
        data = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        with closing(connect(self.server.db_path)) as db:
            if self.path == '/revision':
                self.reply(200, {'revision': db.execute('SELECT n FROM version WHERE id=1').fetchone()[0]})
            elif self.path == '/state':
                self.reply(200, read(db))
            else:
                self.reply(404, {'error': 'Not found'})

    def do_POST(self):
        if self.path != '/state':
            return self.reply(404, {'error': 'Not found'})
        if self.headers.get('Origin') != self.server.origin or not self.headers.get('Content-Type','').lower().startswith('application/json'):
            return self.reply(403, {'error': 'Invalid origin'})
        try:
            length = int(self.headers.get('Content-Length', '-1'))
            if length < 0 or length > MAX_BODY:
                return self.reply(413, {'error': 'Request too large'})
            payload = json.loads(self.rfile.read(length))
            with closing(connect(self.server.db_path)) as db:
                revision = replace(db, payload.get('revision'), payload.get('state'))
            if revision is None:
                return self.reply(409, {'error': 'Revision conflict'})
            self.reply(200, {'revision': revision})
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            self.reply(400, {'error': 'Invalid request'})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', required=True)
    parser.add_argument('--seed')
    parser.add_argument('--origin')
    parser.add_argument('--port', type=int, default=18084)
    args = parser.parse_args()
    os.umask(0o077)
    with closing(connect(args.db)) as db:
        init(db)
        if args.seed:
            if read(db)['revision'] != 0:
                raise SystemExit('Database is not empty')
            with open(args.seed, encoding='utf-8') as source:
                state = from_backup(json.load(source))
            if replace(db, 0, state) is None:
                raise SystemExit('Database changed')
            print('Imported',len(state['words']),'words and',len(state['contents']),'contents')
            return
    if not args.origin:
        parser.error('--origin is required when serving')
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.db_path = args.db; server.origin = args.origin
    server.serve_forever()


if __name__ == '__main__':
    main()
