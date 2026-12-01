import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

scripts = Path(__file__).parents[1] / 'scripts'
sys.path.insert(0, str(scripts))
from source_dependency import validate

spec = importlib.util.spec_from_file_location('dependency_check', scripts / 'check.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class SourceDependencyTests(unittest.TestCase):
    def test_all_source_types_and_legacy_alias_are_accepted(self):
        sources = [
            {},
            {'type': 'store', 'id': 'com.example.demo', 'version': '1.2.3', 'path': 'demo'},
            {'type': 'store', 'id': 'com.example.demo', 'version': '1.2.3-rc.1', 'path': 'demo', 'store-url': 'https://store.example'},
            {'type': 'git', 'url': 'https://gitlab.com/team/demo.git', 'ref': 'a' * 40, 'path': 'demo'},
            {'repository': 'MASS4ORG/demo', 'ref': 'v1.2.3', 'path': 'demo'},
            {'type': 'archive', 'url': 'https://example.com/demo.tar.gz', 'sha256': 'a' * 64, 'path': 'demo'},
        ]
        for source in sources:
            with self.subTest(source=source):
                validate(json.dumps(source))

    def test_missing_pins_unsafe_sources_and_mixed_types_are_rejected(self):
        sources = [
            {'type': 'store', 'id': 'com.example.demo', 'version': '^1.2.3', 'path': 'demo'},
            {'type': 'store', 'id': 'com.example.demo', 'version': 'latest', 'path': 'demo'},
            {'id': 'com.example.demo', 'version': '1.2.3', 'path': 'demo'},
            {'type': 'git', 'url': 'https://gitlab.com/team/demo.git', 'ref': 'v1.2.3', 'path': 'demo'},
            {'repository': 'MASS4ORG/demo', 'ref': 'main', 'path': 'demo'},
            {'repository': 'thirdparty/demo', 'ref': 'v1.2.3', 'path': 'demo'},
            {'type': 'git', 'url': 'ssh://gitlab.com/team/demo.git', 'ref': 'a' * 40, 'path': 'demo'},
            {'type': 'git', 'url': 'https://user:token@gitlab.com/team/demo.git', 'ref': 'a' * 40, 'path': 'demo'},
            {'type': 'archive', 'url': 'https://example.com/demo.zip', 'path': 'demo'},
            {'type': 'archive', 'url': 'https://example.com/demo.zip', 'sha256': 'short', 'path': 'demo'},
            {'type': 'store', 'id': 'com.example.demo', 'version': '1.2.3', 'path': 'demo', 'ref': 'main'},
            {'type': 'other', 'path': 'demo'},
            {'type': 'archive', 'url': 17, 'sha256': 'a' * 64, 'path': 'demo'},
        ]
        for source in sources:
            with self.subTest(source=source), self.assertRaises(ValueError):
                validate(json.dumps(source))
        for path in ['', '../demo', '/demo', 'a/../../demo', 'a\\demo', 'C:demo', 'a//demo', 'brick', 'brick/subdir']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate(json.dumps({'type': 'store', 'id': 'com.example.demo', 'version': '1.2.3', 'path': path}))

    def test_check_enforces_inline_and_folded_dependency_pins(self):
        for value in [
            "'{\"type\":\"store\",\"id\":\"com.example.demo\",\"version\":\"latest\",\"path\":\"demo\"}'",
            '>-\n        {"repository":"thirdparty/demo","ref":"main","path":"demo"}',
            '|\n        {"type":"archive","url":"https://example.com/demo.zip","path":"demo"}',
        ]:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / 'caller.yml').write_text('jobs:\n  test:\n    with:\n      source-test-dependency: ' + value + '\n')
                self.assertTrue(any('invalid source-test dependency' in error for error in check.check(root)))

    def test_workflows_only_forward_read_token_to_cli_fetch_action(self):
        root = Path(__file__).parents[1]
        for name in ('verify', 'release'):
            workflow = (root / '.github/workflows' / (name + '.yml')).read_text()
            self.assertEqual(1, workflow.count('${{ secrets.SOURCE_DEP_TOKEN }}'))
            self.assertIn('uses: MASS4ORG/brick-workflows/materialize@v1', workflow)
            self.assertNotIn('fromJSON(inputs.source-test-dependency)', workflow)
        action = (root / 'materialize/action.yml').read_text()
        self.assertIn('brick materialize "$SOURCE"', action)
        self.assertNotIn('BRICKS_STORE_ACCESS_TOKEN', action)
