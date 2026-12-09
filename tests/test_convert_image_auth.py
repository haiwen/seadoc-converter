import os
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import jwt

os.environ.setdefault('SDOC_SERVER_DIR', str(Path(__file__).resolve().parents[1]))

from seadoc_converter import config, seahub_api
from seadoc_converter.converter import utils
from seadoc_converter.converter.sdoc_converter import md2sdoc
from seadoc_converter.server import apis


class ConvertImageAuthTest(unittest.TestCase):
    key = 'test-signing-key-for-image-conversion'
    doc_uuid = '11111111-1111-4111-8111-111111111111'
    username = 'member@example.test'

    def setUp(self):
        self.client = apis.flask_app.test_client()
        self.enterContext(patch.object(config, 'SEADOC_PRIVATE_KEY', self.key))
        self.enterContext(patch.object(utils, 'SEADOC_PRIVATE_KEY', self.key))
        self.get = self.enterContext(patch.object(seahub_api, 'get_file_content'))
        self.upload = self.enterContext(patch.object(seahub_api, 'upload_file', return_value=Mock(ok=True)))
        self.post = self.enterContext(patch.object(md2sdoc.requests, 'post', return_value=Mock(ok=True)))

    def convert(self, **overrides):
        exp = int(time.time()) + 60
        token = jwt.encode({'exp': exp}, self.key, algorithm='HS256')
        claims = dict(aud='seadoc-converter-file', exp=exp, doc_uuid=self.doc_uuid,
                      username=self.username, repo_id='repo', file_id='file',
                      filename='input.md', output_path='/input.sdoc')
        claims.update(overrides)
        self.file_token = jwt.encode(claims, self.key, algorithm='HS256')
        return self.client.post('/api/v1/file-convert/', headers={'Authorization': f'Token {token}'},
                                json=dict(path='/input.md', username='untrusted@example.test',
                                          doc_uuid=self.doc_uuid, file_token=self.file_token,
                                          src_type='markdown', dst_type='sdoc'))

    def test_unsigned_identity_or_mismatched_document_is_rejected(self):
        self.assertEqual(self.convert(username=None).status_code, 403)
        self.assertEqual(self.convert(doc_uuid='other-document').status_code, 403)
        self.get.assert_not_called()
        self.upload.assert_not_called()
        self.post.assert_not_called()

    def test_signed_identity_reaches_image_callback(self):
        image_url = 'https://images.example.test/image.png'
        self.get.return_value = f'![image]({image_url})'.encode()
        self.assertEqual(self.convert().status_code, 200)
        self.get.assert_called_once_with(self.file_token)
        self.assertEqual(self.upload.call_args.args[:2], (self.file_token, 'input.sdoc'))
        callback = self.post.call_args
        token = callback.kwargs['headers']['authorization'].split()[1]
        claims = jwt.decode(token, self.key, algorithms=['HS256'])
        self.assertEqual(claims['username'], self.username)
        self.assertEqual(claims['file_uuid'], self.doc_uuid)
        self.assertEqual(claims['purpose'], 'convert-seadoc-image')
        self.assertEqual(list(callback.kwargs['json']['image_name_url_map'].values()), [image_url])
