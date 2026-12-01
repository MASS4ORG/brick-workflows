"""Validate source-test dependency pins without fetching or running producer code."""

import json
import re
from urllib.parse import urlsplit

SEMVER = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?'


def validate(text):
    source = json.loads(text)
    if source == {}:
        return
    if not isinstance(source, dict):
        raise ValueError('dependency must be a JSON object')
    if source.keys() - {'type', 'id', 'version', 'url', 'ref', 'sha256', 'path', 'repository', 'store-url'}:
        raise ValueError('unknown dependency field')
    path = source.get('path')
    if not isinstance(path, str) or any(p in ('', '.', '..') for p in path.split('/')) or '\\' in path or ':' in path:
        raise ValueError('dependency needs a relative path under Bricks/')
    if path.split('/')[0].lower() == 'brick':
        raise ValueError('dependency cannot overwrite the caller at Bricks/brick')
    kind = source.get('type', 'git' if 'repository' in source else None)
    if kind == 'store':
        if not isinstance(source.get('id'), str) or len(source['id']) > 214 or not re.fullmatch(r'[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)+', source['id']):
            raise ValueError('store dependency needs a brick id')
        if not re.fullmatch(SEMVER, source.get('version', '')):
            raise ValueError('store dependency needs an exact semantic version')
        if any(key in source for key in ('url', 'ref', 'sha256', 'repository')):
            raise ValueError('store dependency contains fields of another source type')
        return
    if kind not in ('git', 'archive'):
        raise ValueError('dependency type must be store, git or archive')
    if 'repository' in source:
        repository = source['repository']
        if kind != 'git' or 'url' in source or not isinstance(repository, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) or any(p in ('.', '..') for p in repository.split('/')):
            raise ValueError('repository must be a GitHub owner/repo alias without url')
        url = 'https://github.com/' + repository + '.git'
    else:
        url = source.get('url', '')
    if not isinstance(url, str):
        raise ValueError('dependency URL must be HTTPS')
    uri = urlsplit(url)
    if uri.scheme != 'https' or not uri.hostname or uri.username is not None or uri.password is not None:
        raise ValueError('dependency URL must be HTTPS without embedded credentials')
    if any(key in source for key in ('id', 'version', 'store-url')):
        raise ValueError('dependency contains store-only fields')
    if kind == 'archive':
        if not isinstance(source.get('sha256'), str) or not re.fullmatch(r'[0-9a-fA-F]{64}', source['sha256']) or 'ref' in source:
            raise ValueError('archive dependency needs a mandatory SHA256')
        return
    revision = source.get('ref', '')
    first_party = uri.hostname.lower() == 'github.com' and len(uri.path.strip('/').split('/')) == 2 and uri.path.lower().startswith('/mass4org/')
    if not isinstance(revision, str) or uri.query or uri.fragment or 'sha256' in source or not (
        re.fullmatch(r'(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})', revision)
        or first_party and re.fullmatch('v' + SEMVER, revision)
    ):
        raise ValueError('git dependency needs a full commit SHA or a protected MASS4ORG release tag')
