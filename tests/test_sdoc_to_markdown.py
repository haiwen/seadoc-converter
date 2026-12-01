import unittest
from unittest.mock import patch

from markdown_it import MarkdownIt

from seadoc_converter.converter.markdown_converter import sdoc2md


class SdocMarkdownFileLinkTest(unittest.TestCase):
    def test_file_link_renders_in_paragraph_list_and_table(self):
        target_uuid = '91de128a-213c-4e32-a26b-d01b8f0f8560'
        title = '项目 [v1] *草稿* | A & B.pdf'
        file_link = {'type': 'file_link', 'doc_uuid': target_uuid, 'title': title, 'children': []}
        paragraph = {'type': 'paragraph', 'children': [
            {'text': 'See '}, file_link, {'text': ' for details.'},
            {'type': 'link', 'href': 'https://example.test/docs', 'children': [{'text': 'Docs'}]},
        ]}
        document = {'elements': [
            paragraph,
            {'type': 'unordered_list', 'children': [
                {'type': 'list_item', 'children': [{'type': 'paragraph', 'children': [file_link]}]},
            ]},
            {'type': 'table', 'children': [
                {'type': 'table_row', 'children': [{'type': 'table_cell', 'children': [file_link]}]},
            ]},
        ]}

        with patch('seadoc_converter.converter.markdown_converter.SEAHUB_SERVICE_URL',
                   'https://seafile.example.test/seafile/'):
            markdown = sdoc2md(document, doc_uuid='different-source-uuid')

        html = MarkdownIt().enable('table').render(markdown)
        url = f'https://seafile.example.test/seafile/api/v2.1/seadoc/file/{target_uuid}/'
        link = f'<a href="{url}">项目 [v1] *草稿* | A &amp; B.pdf</a>'
        self.assertIn(f'See {link} for details.', html)
        self.assertIn('<a href="https://example.test/docs">Docs</a>', html)
        self.assertIn(f'<li>{link}</li>', html)
        self.assertIn(f'<th>{link}</th>', html)

    def test_sdoc_link_without_title_uses_child_text(self):
        node = {'type': 'sdoc_link', 'doc_uuid': '91de128a-213c-4e32-a26b-d01b8f0f8560',
                'children': [{'text': 'Guide.sdoc'}]}
        markdown = sdoc2md({'elements': [{'type': 'blockquote', 'children': [
            {'type': 'paragraph', 'children': [node]},
        ]}]})
        self.assertIn('[Guide.sdoc](', markdown)
        self.assertIn(f'/api/v2.1/seadoc/file/{node["doc_uuid"]}/)', markdown)

    def test_file_link_without_uuid_keeps_title(self):
        node = {'type': 'file_link', 'title': 'Missing.pdf'}
        self.assertEqual(sdoc2md({'elements': [node]}), 'Missing.pdf')


class SdocMarkdownColumnsTest(unittest.TestCase):
    def test_columns_keep_block_order_images_and_file_links(self):
        doc_uuid = '1d9a888d-8254-4653-9f6c-489da2ab75ef'
        file_uuid = '91de128a-213c-4e32-a26b-d01b8f0f8560'
        document = {'elements': [{'type': 'multi_column', 'children': [
            {'type': 'column', 'children': [
                {'type': 'paragraph', 'children': [{'text': 'Left heading'}]},
                {'type': 'paragraph', 'children': [{'text': 'Left detail'}]},
            ]},
            {'type': 'column', 'children': []},
            {'type': 'column', 'children': [
                {'type': 'image_block', 'children': [
                    {'type': 'image', 'data': {'src': 'chart.png'}, 'children': [{'text': 'Chart'}]},
                ]},
                {'type': 'paragraph', 'children': [
                    {'type': 'file_link', 'doc_uuid': file_uuid, 'title': 'Report.pdf'},
                ]},
            ]},
        ]}]}

        html = MarkdownIt().render(sdoc2md(document, doc_uuid))

        self.assertIn('<p>Left heading</p>\n<p>Left detail</p>\n<p><img', html)
        self.assertIn(f'/api/v2.1/seadoc/download-image/{doc_uuid}/chart.png" alt="Chart"', html)
        self.assertIn(f'/api/v2.1/seadoc/file/{file_uuid}/">Report.pdf</a></p>', html)
